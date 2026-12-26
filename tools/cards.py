"""Pixel-style GitHub stat cards rendered from data the hourly Action collects (no third-party servers).

build_stats(stats)     -> stats.svg      contributions, current / longest streak, stars · PRs · issues · repos
build_languages(stats) -> languages.svg  most used languages with a segmented bar

stats = {
  "total": 1510, "since": "JUN 2023",
  "current": {"n": 15, "range": "DEC 11 - DEC 25"}, "longest": {"n": 18, "range": "FEB 18 - MAR 7, 2025"},
  "stars": 3, "prs": 12, "issues": 4, "repos": 20, "followers": 5,
  "languages": [{"name": "Python", "pct": 62.7, "color": "#3572A5"}, ...],
  "updated": "26 DEC 03:11",
}
"""

from svgkit import rect, caps_text, animate_discrete, fmt, REDUCED_MOTION
from pixelfont import caps_width

BG, EDGE, TEAL, PURPLE, GOLD, ICE, DIM = "#10162d", "#323f62", "#74f7cc", "#c8acff", "#ffd37d", "#eef2ff", "#8f9bc4"

STYLE = (".t{fill:#eef2ff}.d{fill:#8f9bc4}"
         ".flame{animation:flame .9s steps(1) infinite}@keyframes flame{0%,49%{transform:translate(0,0)}50%,100%{transform:translate(0,-1px)}}"
         ".ring{animation:ring 4s linear infinite}@keyframes ring{0%{stroke-dashoffset:0}100%{stroke-dashoffset:-220}}"
         ".blink{animation:blink 1.4s steps(1) infinite}@keyframes blink{0%,60%{opacity:1}61%,100%{opacity:.3}}"
         + REDUCED_MOTION)

FLAME = [
    "....#.....",
    "...##.....",
    "...###....",
    "..####.#..",
    "..#####...",
    ".###oo##..",
    ".##oooo#..",
    ".##oWoo##.",
    "..#ooWo#..",
    "...#oo#...",
    "....##....",
]
FLAME_PAL = {"#": "#ff8a3d", "o": "#ffd37d", "W": "#fff6d5"}
STAR = ["..#..", ".###.", "#####", ".###.", "#.#.#"]
PR = ["##...", "#....", "###..", "..#..", "..###"]
ISSUE = [".###.", "#...#", "#.#.#", "#...#", ".###."]
PERSON = ["..#..", ".###.", "..#..", ".###.", "#####"]
REPO = ["#####", "#...#", "#####", "#...#", "#####"]


def card_frame(w, h, accent):
    c = 6
    d = (f"M{c} 1H{w - c}V{c}H{w - 1}V{h - c}H{w - c}V{h - 1}H{c}V{h - c}H1V{c}H{c}Z")
    return f'<path d="{d}" fill="{BG}" stroke="{accent}" stroke-opacity=".5" stroke-width="1.5"/>'


def _bitmap(bitmap, palette, x, y, scale, extra=""):
    from svgkit import bitmap_paths
    return bitmap_paths(bitmap, palette, x, y, scale, extra)


def _fmt_int(n):
    return f"{int(n):,}"


def _centered(text_, cx, y, scale, fill, extra=""):
    return caps_text(text_, cx - caps_width(text_) * scale / 2, y, scale, fill, extra)


def build_stats(stats):
    w, h = 340, 170
    out = [card_frame(w, h, PURPLE)]
    # column rules
    out.append(rect(113, 22, 1, 118, EDGE))
    out.append(rect(226, 22, 1, 118, EDGE))
    # --- total contributions
    cx = 57
    out.append(_centered(_fmt_int(stats.get("total", 0)), cx, 44, 2.8, "#eef2ff", 'class="t"'))
    out.append(_centered("CONTRIBUTIONS", cx, 74, 1.0, TEAL))
    out.append(_centered(f"SINCE {stats.get('since', '')}", cx, 90, 0.8, DIM, 'class="d"'))
    # --- current streak with ring + flame
    cx = 170
    cur = stats.get("current", {"n": 0, "range": ""})
    out.append(f'<circle cx="{cx}" cy="56" r="33" fill="none" stroke="{PURPLE}" stroke-opacity=".35" stroke-width="3"/>')
    out.append(f'<circle cx="{cx}" cy="56" r="33" fill="none" stroke="{PURPLE}" stroke-width="3" stroke-dasharray="26 18" '
               f'stroke-linecap="butt" class="ring" transform="rotate(-90 {cx} 56)"/>')
    out.append(f'<g class="flame">{_bitmap(FLAME, FLAME_PAL, cx - 8, 12, 1.6)}</g>')
    out.append(_centered(str(cur.get("n", 0)), cx, 47, 2.8, "#eef2ff", 'class="t"'))
    out.append(_centered("CURRENT STREAK", cx, 100, 1.0, TEAL))
    out.append(_centered(cur.get("range", ""), cx, 116, 0.8, DIM, 'class="d"'))
    # --- longest streak
    cx = 283
    lng = stats.get("longest", {"n": 0, "range": ""})
    out.append(_centered(str(lng.get("n", 0)), cx, 44, 2.8, "#eef2ff", 'class="t"'))
    out.append(_centered("LONGEST STREAK", cx, 74, 1.0, TEAL))
    out.append(_centered(lng.get("range", ""), cx, 90, 0.8, DIM, 'class="d"'))
    # --- bottom row: stars · prs · issues · repos
    row_y = 148
    items = [(STAR, GOLD, f"{stats.get('stars', 0)} STARS"), (PR, PURPLE, f"{stats.get('prs', 0)} PRS"),
             (PERSON, TEAL, f"{stats.get('followers', 0)} FOLLOWERS"), (REPO, ICE, f"{stats.get('repos', 0)} REPOS")]
    total_w = sum(5 * 1.4 + 6 + caps_width(t) * 1.1 for _, _, t in items) + 16 * (len(items) - 1)
    x = (w - total_w) / 2
    for icon, colour, label in items:
        out.append(_bitmap(icon, {"#": colour}, x, row_y, 1.4))
        x += 5 * 1.4 + 6
        out.append(caps_text(label, x, row_y, 1.1, "#eef2ff", 'class="t"'))
        x += caps_width(label) * 1.1 + 16
    # updated stamp
    out.append(rect(14, 12, 3, 3, "#ff6b8a", 'class="blink"'))
    out.append(caps_text(f"LIVE · {stats.get('updated', '')}", 21, 10, 0.9, DIM, 'class="d"'))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">'
            f'<title>GitHub stats: contributions, streaks, stars, pull requests, issues, repositories</title>'
            f'<style>{STYLE}</style>' + "".join(out) + '</svg>')


def build_languages(stats):
    w, h = 340, 170
    langs = list(stats.get("languages", []))[:6]
    out = [card_frame(w, h, TEAL)]
    out.append(caps_text("MOST USED LANGUAGES", 18, 16, 1.4, TEAL))
    # segmented bar
    bar_x, bar_y, bar_w, bar_h = 18, 38, w - 36, 10
    out.append(rect(bar_x - 1, bar_y - 1, bar_w + 2, bar_h + 2, "#1b2144"))
    x = bar_x
    total_pct = sum(l["pct"] for l in langs) or 1
    for i, lang in enumerate(langs):
        seg = bar_w * lang["pct"] / total_pct
        frames = [(0, 0), (0.08 + i * 0.07, round(seg, 2))]
        grow = animate_discrete("width", frames, 12, extra='fill="freeze"')
        out.append(f'<rect x="{fmt(x)}" y="{bar_y}" width="0" height="{bar_h}" fill="{lang["color"]}">{grow}</rect>')
        x += seg + 1
    # two columns of names
    col_x = (18, 178)
    for i, lang in enumerate(langs):
        cx = col_x[i % 2]
        cy = 64 + (i // 2) * 30
        out.append(rect(cx, cy + 1, 7, 7, lang["color"]))
        out.append(caps_text(lang["name"].upper(), cx + 13, cy, 1.2, "#eef2ff", 'class="t"'))
        out.append(caps_text(f"{lang['pct']:.1f}%", cx + 13, cy + 13, 1.0, DIM, 'class="d"'))
    out.append(caps_text("BY BYTES OF CODE IN MY PUBLIC REPOS", 18, h - 18, 0.9, DIM, 'class="d"'))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">'
            f'<title>Most used languages</title><style>{STYLE}</style>' + "".join(out) + '</svg>')
