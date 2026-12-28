"""Render the live rooftop, calendar and archive into dist/ for the live workflow.

  python tools/live.py            -> dist/rooftop.svg, dist/night.svg, dist/state.json

Sources (in CI, a missing history or calendar stops publication to preserve the last good snapshot):
  * Open-Meteo (no key): current weather for Bathinda.
  * GitHub GraphQL (GITHUB_TOKEN) or, without a token, the public contributions page: the last year of days.
Standard library only.
"""

import datetime as dt
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hero  # noqa: E402
import footer  # noqa: E402
import cards  # noqa: E402
import sky  # noqa: E402

CITY = "BATHINDA"
LAT, LON = 30.211, 74.9455
TZ = "Asia/Kolkata"
TZ_OFFSET = dt.timedelta(hours=5, minutes=30)
LOGIN = "moneygoyal02"
DIST = Path(__file__).resolve().parent.parent / "dist"

WMO = {
    0: ("CLEAR SKY", "clear"), 1: ("MAINLY CLEAR", "clear"), 2: ("PARTLY CLOUDY", "clouds"), 3: ("OVERCAST", "overcast"),
    45: ("FOG", "fog"), 48: ("FOG", "fog"),
    51: ("DRIZZLE", "drizzle"), 53: ("DRIZZLE", "drizzle"), 55: ("DRIZZLE", "drizzle"), 56: ("FREEZING DRIZZLE", "drizzle"), 57: ("FREEZING DRIZZLE", "drizzle"),
    61: ("LIGHT RAIN", "rain"), 63: ("RAIN", "rain"), 65: ("HEAVY RAIN", "heavy_rain"), 66: ("FREEZING RAIN", "rain"), 67: ("FREEZING RAIN", "heavy_rain"),
    71: ("LIGHT SNOW", "snow"), 73: ("SNOW", "snow"), 75: ("HEAVY SNOW", "snow"), 77: ("SNOW GRAINS", "snow"),
    80: ("LIGHT SHOWERS", "rain"), 81: ("SHOWERS", "rain"), 82: ("HEAVY SHOWERS", "heavy_rain"),
    85: ("SNOW SHOWERS", "snow"), 86: ("SNOW SHOWERS", "snow"),
    95: ("THUNDERSTORM", "thunder"), 96: ("THUNDERSTORM", "thunder"), 99: ("THUNDERSTORM", "thunder"),
}


def get(url, headers=None, data=None, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "moneygoyal02-readme", **(headers or {})}, data=data)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8")


def now_local():
    return dt.datetime.now(dt.timezone.utc).astimezone(dt.timezone(TZ_OFFSET))


def fetch_weather():
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}"
           f"&current=temperature_2m,weather_code,is_day&daily=sunrise,sunset&timezone={TZ}&forecast_days=1")
    data = json.loads(get(url))
    cur = data["current"]
    sunrise = dt.datetime.fromisoformat(data["daily"]["sunrise"][0])
    sunset = dt.datetime.fromisoformat(data["daily"]["sunset"][0])
    label, kind = WMO.get(int(cur["weather_code"]), ("CLOUDY", "clouds"))
    return {"temp": round(float(cur["temperature_2m"])), "label": label, "kind": kind,
            "sunrise": sunrise, "sunset": sunset, "code": int(cur["weather_code"])}


def phase_for(local, sunrise, sunset):
    t = local.replace(tzinfo=None)
    m = dt.timedelta(minutes=1)
    if sunrise - 50 * m <= t < sunrise + 35 * m:
        return "dawn"
    if sunrise + 35 * m <= t < sunset - 50 * m:
        return "day"
    if sunset - 50 * m <= t < sunset + 35 * m:
        return "dusk"
    if sunset + 35 * m <= t or t.hour < 1:
        return "evening" if t.hour >= 17 or t.hour < 1 else "night"
    return "night"


def sun_altitude(when_utc):
    """Low-precision solar altitude in degrees for Bathinda (Meeus)."""
    jd = sky.julian_date(when_utc)
    t = (jd - 2451545.0) / 36525
    l0 = (280.46646 + 36000.76983 * t) % 360
    m = math.radians((357.52911 + 35999.05029 * t) % 360)
    c = (1.914602 - 0.004817 * t) * math.sin(m) + 0.019993 * math.sin(2 * m) + 0.000289 * math.sin(3 * m)
    lon = math.radians(l0 + c - 0.00569)
    eps = math.radians(23.439291 - 0.0130042 * t)
    ra = math.degrees(math.atan2(math.cos(eps) * math.sin(lon), math.cos(lon))) % 360
    dec = math.degrees(math.asin(math.sin(eps) * math.sin(lon)))
    alt, _ = sky.alt_az(ra, dec, jd, LAT, LON)
    return alt


def phase_from_sun(local):
    alt = sun_altitude(local.astimezone(dt.timezone.utc))
    if alt > 3:
        return "day"
    if alt > -8:
        return "dawn" if local.hour < 12 else "dusk"
    return "evening" if (local.hour >= 17 or local.hour < 1) else "night"


def moon_phase(when):
    """Fraction of the synodic month, 0 = new moon, 0.5 = full (reference: 2000-01-06 18:14 UTC)."""
    ref = dt.datetime(2000, 1, 6, 18, 14, tzinfo=dt.timezone.utc)
    days = (when.astimezone(dt.timezone.utc) - ref).total_seconds() / 86400
    return (days / 29.530588853) % 1.0


def fetch_contributions():
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        query = ("query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{"
                 "weeks{contributionDays{date contributionCount contributionLevel}}}}}}")
        body = json.dumps({"query": query, "variables": {"login": LOGIN}}).encode("utf-8")
        data = json.loads(get("https://api.github.com/graphql", {"Authorization": f"bearer {token}", "Content-Type": "application/json"}, body))
        weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
        levels = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
        days = [{"date": d["date"], "count": d["contributionCount"], "level": levels.get(d["contributionLevel"], 0)}
                for w in weeks for d in w["contributionDays"]]
    else:
        html = get(f"https://github.com/users/{LOGIN}/contributions")
        cells = re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"', html)
        days = [{"date": d, "count": 0, "level": int(l)} for d, l in cells]
    days.sort(key=lambda d: d["date"])
    return days


# ------------------------------------------------------------------ GitHub stats
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def graphql(token, query, variables):
    body = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    data = json.loads(get("https://api.github.com/graphql", {"Authorization": f"bearer {token}", "Content-Type": "application/json"}, body))
    if "errors" in data:
        raise RuntimeError(data["errors"])
    return data["data"]


def _date_label(d, with_year=False):
    s = f"{MONTHS[d.month - 1]} {d.day}"
    return f"{s} {d.year}" if with_year else s


def _streaks(days, today):
    """days: sorted [{date, count}] -> (current, longest) as (n, start, end)."""
    by_date = {dt.date.fromisoformat(d["date"]): d["count"] for d in days}
    if not by_date:
        return (0, None, None), (0, None, None)
    # longest
    longest, run_start, best = 0, None, (0, None, None)
    prev_active = False
    for day in sorted(by_date):
        if by_date[day] > 0:
            if not prev_active:
                run_start = day
            run_len = (day - run_start).days + 1
            if run_len > best[0]:
                best = (run_len, run_start, day)
            prev_active = True
        else:
            prev_active = False
    # current: count back from today (today may still be empty)
    end = today if by_date.get(today, 0) > 0 else today - dt.timedelta(days=1)
    n, day = 0, end
    while by_date.get(day, 0) > 0:
        n += 1
        day -= dt.timedelta(days=1)
    current = (n, day + dt.timedelta(days=1), end) if n else (0, None, None)
    return current, best


def fetch_stats(token, local):
    user = graphql(token, "query($login:String!){user(login:$login){createdAt followers{totalCount} "
                          "repositories(first:100, ownerAffiliations:OWNER, privacy:PUBLIC){totalCount nodes{name isFork stargazerCount "
                          "languages(first:10, orderBy:{field:SIZE, direction:DESC}){edges{size node{name color}}}}}}}",
                   {"login": LOGIN})["user"]
    created = dt.datetime.fromisoformat(user["createdAt"].replace("Z", "+00:00"))
    # all-time daily contributions, one calendar per year
    days, prs, issues = [], 0, 0
    year_start = created
    now_utc = dt.datetime.now(dt.timezone.utc)
    while year_start < now_utc:
        year_end = min(year_start + dt.timedelta(days=365), now_utc)
        col = graphql(token, "query($login:String!,$from:DateTime!,$to:DateTime!){user(login:$login){contributionsCollection(from:$from,to:$to){"
                             "totalPullRequestContributions totalIssueContributions contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}",
                      {"login": LOGIN, "from": year_start.isoformat(), "to": year_end.isoformat()})["user"]["contributionsCollection"]
        prs += col["totalPullRequestContributions"]
        issues += col["totalIssueContributions"]
        for w in col["contributionCalendar"]["weeks"]:
            for d in w["contributionDays"]:
                days.append({"date": d["date"], "count": d["contributionCount"]})
        year_start = year_end
    seen, uniq = set(), []
    for d in sorted(days, key=lambda d: d["date"]):
        if d["date"] not in seen:
            seen.add(d["date"])
            uniq.append(d)
    days = uniq
    today = local.date()
    current, longest = _streaks(days, today)
    # languages by bytes across public, non-fork repos (HTML excluded like the old card)
    sizes, colours = {}, {}
    for repo in user["repositories"]["nodes"]:
        if repo["isFork"]:
            continue
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            if name in ("HTML",):
                continue
            sizes[name] = sizes.get(name, 0) + edge["size"]
            colours[name] = edge["node"]["color"] or "#8f9bc4"
    total_bytes = sum(sizes.values()) or 1
    langs = [{"name": n, "pct": round(100 * s / total_bytes, 1), "color": colours[n]}
             for n, s in sorted(sizes.items(), key=lambda kv: -kv[1])[:6]]
    rng_label = lambda s: ("" if s[1] is None else
                           f"{_date_label(s[1])} - {_date_label(s[2], with_year=s[2].year != today.year)}")
    return {
        "total": sum(d["count"] for d in days),
        "since": f"{MONTHS[created.month - 1]} {created.year}",
        "current": {"n": current[0], "range": rng_label(current)},
        "longest": {"n": longest[0], "range": rng_label(longest)},
        "stars": sum(r["stargazerCount"] for r in user["repositories"]["nodes"]),
        "prs": prs, "issues": issues,
        "repos": user["repositories"]["totalCount"], "followers": user["followers"]["totalCount"],
        "languages": langs,
        "updated": f"{today.day} {MONTHS[today.month - 1]} {local.strftime('%H:%M')}",
    }


def fetch_recent_repos(token):
    """Public repos ordered by their last push (pushed_at is immediate; the events feed lags by hours)."""
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    repos = json.loads(get(f"https://api.github.com/users/{LOGIN}/repos?sort=pushed&per_page=20", headers))
    out = []
    for r in repos:
        if r["name"].lower() == LOGIN.lower() or not r.get("pushed_at"):
            continue  # pushes to the profile repo itself are not interesting
        out.append((r["name"], dt.datetime.fromisoformat(r["pushed_at"].replace("Z", "+00:00"))))
    out.sort(key=lambda t: t[1], reverse=True)
    return out


def age_label(when):
    minutes = int((dt.datetime.now(dt.timezone.utc) - when).total_seconds() // 60)
    if minutes < 60:
        return f"{max(minutes, 1)}M AGO", minutes
    if minutes < 48 * 60:
        return f"{minutes // 60}H AGO", minutes
    return f"{minutes // (60 * 24)}D AGO", minutes


# ------------------------------------------------------------------ Byte's diary
class LiveFileUnavailable(RuntimeError):
    """The live branch could not be read. Not the same as the file not existing yet."""


def load_live_file(token, name, attempts=4):
    """Previous version of a file on the live branch, or None only if GitHub says it does not exist (404).

    Any other failure is retried and then raised: treating it as "no file" would publish an empty
    history over the real one.
    """
    if token:
        url = f"https://api.github.com/repos/{LOGIN}/{LOGIN}/contents/{name}?ref=live"
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github.raw+json"}
    else:
        url = f"https://raw.githubusercontent.com/{LOGIN}/{LOGIN}/live/{name}"
        headers = {}
    error = None
    for attempt in range(attempts):
        try:
            return get(url, headers)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            error = exc
        except OSError as exc:  # URLError, timeouts, dropped connections
            error = exc
        if attempt < attempts - 1:
            time.sleep(2 ** attempt)
    raise LiveFileUnavailable(f"{name}: {error}")


def _time_of_day(hour):
    return "morning" if hour < 12 else "afternoon" if hour < 17 else "evening" if hour < 21 else "night"


def describe_weather(entry):
    seq = []
    for hour, label in entry.get("weather", []):
        if not seq or seq[-1][1] != label.lower():
            seq.append((hour, label.lower()))
    if not seq:
        return ""
    if len(seq) == 1:
        text_ = f"{seq[0][1]} all {_time_of_day(seq[0][0]) if len(entry.get('weather', [])) < 4 else 'day'}"
    else:
        parts = [f"{seq[0][1]} in the {_time_of_day(seq[0][0])}"]
        parts += [f"{l} by the {_time_of_day(h)}" for h, l in seq[1:3]]
        text_ = ", ".join(parts)
    temps = entry.get("temps", [])
    if temps:
        lo, hi = min(temps), max(temps)
        text_ += f", {lo} °C" if lo == hi else f", {lo}–{hi} °C"
    return text_


def diary_line(date_iso, entry, is_today):
    day = dt.date.fromisoformat(date_iso)
    count = int(entry.get("count", 0))
    repos = sorted(set(entry.get("repos", [])))
    repo_text = ""
    if repos:
        repo_text = " in " + (", ".join(repos[:-1]) + " and " + repos[-1] if len(repos) > 1 else repos[0])
    if count == 0:
        meal = "nothing to eat yet, still waiting" if is_today else "went to bed hungry, no commits"
    else:
        meal = f"{'has eaten' if is_today else 'ate'} {count} commit{'s' if count != 1 else ''}{repo_text}"
        if is_today:
            meal += " so far"
    bits = [meal]
    weather = describe_weather(entry)
    if weather:
        bits.append(weather)
    streak = int(entry.get("streak", 0))
    if count > 0 and streak > 1:
        bits.append(f"fed {streak} days in a row" + (" 🎉" if streak in (7, 30, 100, 365) else ""))
    return f"- **{day.strftime('%d %b %Y')}** — " + "; ".join(bits) + "."


def update_diary(token, state, local, today_count, today_repos):
    previous = load_live_file(token, "diary.json")
    diary = {} if previous is None else json.loads(previous)
    # This profile already has a diary. Even a 404 can be transient during a branch update.
    if token and (not isinstance(diary, dict) or not diary):
        raise LiveFileUnavailable("No saved diary; refusing to replace the live archive.")
    today = local.date().isoformat()
    entry = diary.get(today, {"weather": [], "temps": [], "repos": [], "count": 0, "streak": 0})
    if state.get("weather_label"):
        entry["weather"].append([local.hour, state["weather_label"]])
    if "temp" in state:
        entry["temps"].append(state["temp"])
    entry["repos"] = sorted(set(entry.get("repos", [])) | set(today_repos))
    entry["count"] = today_count
    entry["streak"] = state.get("streak", 0)
    diary[today] = entry
    lines = [diary_line(d, diary[d], d == today) for d in sorted(diary, reverse=True)]
    md = ("# Byte's diary\n\n"
          "*One line a day, written by a small snake on a rooftop in Bathinda. He eats commits. Newest first.*\n\n"
          + "\n".join(lines) + "\n")
    DIST.mkdir(parents=True, exist_ok=True)
    (DIST / "diary.json").write_text(json.dumps(diary, indent=1), encoding="utf-8")
    (DIST / "BYTE.md").write_text(md, encoding="utf-8")
    return len(diary)


def byte_state(days, stats, local):
    """fed_today / today_count / streak from the calendar (and the stats streak when available)."""
    today = local.date().isoformat()
    by_date = {d["date"]: d for d in days}
    today_count = int(by_date.get(today, {}).get("count", 0) or by_date.get(today, {}).get("level", 0))
    if stats:
        streak = int(stats["current"]["n"])
    else:  # fallback: count active days back from today / yesterday using levels
        active = {d["date"] for d in days if (d.get("count") or d.get("level"))}
        day = local.date() if today in active else local.date() - dt.timedelta(days=1)
        streak = 0
        while day.isoformat() in active:
            streak += 1
            day -= dt.timedelta(days=1)
    return {"fed_today": today_count > 0, "today_count": today_count, "streak": streak}


def main():
    local = now_local()
    state = {"phase": phase_from_sun(local), "weather": "clear", "moon_phase": round(moon_phase(local), 4),
             "seed": local.hour + local.day * 24, "generated": local.isoformat(timespec="minutes")}
    try:
        w = fetch_weather()
        state["sun_altitude"] = round(sun_altitude(local.astimezone(dt.timezone.utc)), 1)
        state["weather"] = w["kind"]
        state["temp"] = w["temp"]
        state["weather_label"] = w["label"]
        state["caption"] = f"{CITY} · {local.strftime('%H:%M')} · {w['temp']}°C · {w['label']}"
    except Exception as exc:  # weather is optional
        print("weather unavailable:", exc)
        state["caption"] = f"{CITY} · {local.strftime('%H:%M')}"
    try:
        days = fetch_contributions()
        state["days_count"] = len(days)
        state["commits_last_year"] = sum(d["count"] for d in days)
    except Exception as exc:
        print("contributions unavailable:", exc)
        days = []
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token and not days:
        raise LiveFileUnavailable("No contribution calendar; keep the last valid Byte state.")
    stats = None
    if token:
        try:
            stats = fetch_stats(token, local)
            state["stats"] = {k: v for k, v in stats.items() if k != "languages"}
        except Exception as exc:
            print("stats unavailable:", exc)
    today_repos = []
    try:
        recent = fetch_recent_repos(token)
        if recent:
            repo, when = recent[0]
            age, minutes = age_label(when)
            state["latest_push"] = {"repo": repo, "age": age, "at": when.isoformat(timespec="minutes")}
            state["caption2"] = (f"PUSHING TO {repo.upper()} · {age}" if minutes < 6 * 60 else f"LAST PUSH: {repo.upper()} · {age}")
        today_repos = [name for name, when in recent if when.astimezone(dt.timezone(TZ_OFFSET)).date() == local.date()]
    except Exception as exc:
        print("repos unavailable:", exc)
    state.update(byte_state(days, stats, local))
    # Deliberately not caught: failing here leaves the last published branch, and its diary, untouched.
    state["diary_days"] = update_diary(token, state, local, state["today_count"], today_repos)
    DIST.mkdir(parents=True, exist_ok=True)
    if stats:
        (DIST / "stats.svg").write_text(cards.build_stats(stats), encoding="utf-8")
        (DIST / "languages.svg").write_text(cards.build_languages(stats), encoding="utf-8")
    else:
        for name in ("stats.svg", "languages.svg"):
            previous = load_live_file(token, name)
            if token and not previous:
                raise LiveFileUnavailable(f"Could not restore {name}; keep the last full render.")
            if previous:
                (DIST / name).write_text(previous, encoding="utf-8")
                print("carried forward", name)
    state["utc"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")
    state["lat"], state["lon"] = LAT, LON
    (DIST / "rooftop.svg").write_text(hero.build(state), encoding="utf-8")
    state["sky"] = getattr(hero.build, "last_sky_info", None)
    (DIST / "night.svg").write_text(footer.build({**state, "days": days}), encoding="utf-8")
    (DIST / "state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
    print(json.dumps(state, indent=2))


if __name__ == "__main__":
    main()
