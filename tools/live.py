"""Render the live rooftop + skyline into dist/ (run hourly by .github/workflows/live.yml).

  python tools/live.py            -> dist/rooftop.svg, dist/night.svg, dist/state.json

Sources (all failures degrade gracefully to the plain evening scene):
  * Open-Meteo (no key): current weather + today's sunrise/sunset for Bathinda.
  * GitHub GraphQL (GITHUB_TOKEN) or, without a token, the public contributions page: the last year of days.
Standard library only.
"""

import datetime as dt
import json
import math
import os
import re
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hero  # noqa: E402
import footer  # noqa: E402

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


def main():
    local = now_local()
    state = {"phase": "evening", "weather": "clear", "moon_phase": round(moon_phase(local), 4),
             "seed": local.hour + local.day * 24, "generated": local.isoformat(timespec="minutes")}
    try:
        w = fetch_weather()
        state["phase"] = phase_for(local, w["sunrise"], w["sunset"])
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
    DIST.mkdir(parents=True, exist_ok=True)
    (DIST / "rooftop.svg").write_text(hero.build(state), encoding="utf-8")
    (DIST / "night.svg").write_text(footer.build({**state, "days": days}), encoding="utf-8")
    (DIST / "state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
    print(json.dumps(state, indent=2))


if __name__ == "__main__":
    main()
