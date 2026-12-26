"""Render the night skyline (templates/night.svg) as a city of commits.

Every window of the skyline is one day of the last year (oldest on the left, newest on the right); its
brightness is that day's contribution level. The seven windows of Byte's own building are the last seven days.
Also applies the same time-of-day / weather state as the hero. Standard library only.

state keys: phase, weather, seed (as in hero.py) + days: list of {"date": "YYYY-MM-DD", "count": int, "level": 0..4}
"""

import random
import re
from pathlib import Path

from svgkit import rect, animate_discrete, fmt, caps_text, bitmap_paths
from pixelfont import caps_width

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "templates" / "night.svg"

LEVEL_FILL = {0: ("#5a56a8", 0.5), 1: ("#9a8ee6", 0.8), 2: ("#c6b5ff", 0.95), 3: ("#ffd37d", 0.95), 4: ("#fff2bf", 1.0)}

STYLE = """
 .breathe{transform-box:fill-box;transform-origin:50% 100%;animation:breathe 3s steps(1) infinite}
 @keyframes breathe{0%,100%{transform:translate(0,0) scaleY(1)}50%{transform:translate(0,0.6px) scaleY(.9)}}
 .plane{animation:fly 38s linear infinite}
 @keyframes fly{0%{transform:translate(0,0);opacity:1}70%{transform:translate(380px,-5px);opacity:1}70.1%,100%{opacity:0;transform:translate(0,0)}}
 .nav{animation:nav 1.2s steps(1) infinite}
 @keyframes nav{0%,40%{opacity:1}41%,100%{opacity:.15}}
 .shower{animation:trail 14s linear infinite;opacity:0}
 @keyframes trail{0%,64%{transform:translate(0,0);opacity:0}65%{opacity:1}69%{transform:translate(-34px,14px);opacity:0}100%{opacity:0}}
 .hot{animation:hot 2.4s steps(1) infinite}
 @keyframes hot{0%,70%{opacity:1}71%,100%{opacity:.55}}
 .today{animation:today 1.4s steps(1) infinite}
 @keyframes today{0%,50%{opacity:1}51%,100%{opacity:.35}}
 .rain{animation:rain linear infinite}
 @keyframes rain{0%{transform:translate(0,-8px)}100%{transform:translate(-4px,46px)}}
 .snow{animation:snow linear infinite}
 @keyframes snow{0%{transform:translate(0,-3px)}100%{transform:translate(2px,44px)}}
 .munch{animation:munch 2.4s steps(1) infinite}
 @keyframes munch{0%,20%,45%,70%,100%{transform:translate(0,0)}22%,47%,72%{transform:translate(0.5px,0.5px)}}
 .tongue{animation:tongue 3.1s steps(1) infinite}
 @keyframes tongue{0%,88%,100%{opacity:0}89%,93%{opacity:1}}
"""

AWAKE = [
    "..HHHHH....................",
    ".HMMMMMH...................",
    ".HMMEMMEH..................",
    ".HMMMMMMH..................",
    "..DMMMMMD..................",
    "...DMMD..........HHHH......",
    "...DMMD........HHMMMMH.....",
    "...DMMD.......HMMMMMMMH....",
    "...DMMDHHHHHHHMMMMDDMMMD...",
    "...DMMMMMMMMMMMMMD..DMMD...",
    "...DBBBBBBBBBBBBD....DD....",
    "....DDDDDDDDDDDD...........",
]
AWAKE_PAL = {"H": "#a4ffce", "M": "#56f0ae", "D": "#189274", "B": "#ddffa6", "E": "#0c1531"}


def awake_byte(fed_count):
    """Byte awake at translate(287 17), munching a contribution square that keeps respawning."""
    sprite = bitmap_paths(AWAKE, AWAKE_PAL, 0, 0, 1)
    tongue = '<rect x="8" y="4" width="2" height="1" fill="#ff7aa0" class="tongue"/>'
    # the square: full -> bitten -> nearly gone -> gone -> full again (bites from the side facing Byte)
    sq_frames_x = [(0, 10), (0.22, 11), (0.47, 12), (0.72, 10), (0.9, 10)]
    sq_frames_w = [(0, 4), (0.22, 3), (0.47, 2), (0.72, 0), (0.9, 4)]
    square = (f'<rect x="10" y="1" width="4" height="4" fill="#45d6a0" stroke="#1f8a6d" stroke-width=".5">'
              f'{animate_discrete("x", sq_frames_x, 2.4)}{animate_discrete("width", sq_frames_w, 2.4)}</rect>')
    return f'<g transform="translate(287 17)"><g class="munch">{sprite}{tongue}</g>{square}</g>'


def streak_hud(fed, today_count, streak):
    if fed:
        line1, line2 = "BYTE HAS BEEN FED", f"{streak} DAY{'S' if streak != 1 else ''} IN A ROW"
    else:
        line1 = "BYTE IS HUNGRY"
        line2 = f"{streak} DAY STREAK AT RISK" if streak > 0 else "NO COMMITS YET TODAY"
    scale = 0.9
    w = max(caps_width(line1), caps_width(line2)) * scale
    backing = rect(23, 2, w + 6, 19, "#10132c", 'opacity=".55" rx="1"')
    return (backing + caps_text(line1, 26, 4, scale, "#74f7cc", 'opacity=".9"')
            + caps_text(line2, 26, 13, scale, "#dfe6ff" if fed else "#ffb3a7", 'opacity=".9"'))

WINDOW_RE = re.compile(r'<rect x="(\d+)" y="(\d+)" width="(\d+)" height="(\d+)" fill="#(?:ad97ff|978def|fac675)"(?: opacity="0\.63")?/>')
BUILDING_RE = re.compile(r'<rect x="(\d+)" y="(\d+)" width="(\d+)" height="(\d+)" fill="#(33336e|11152f)"/>')
HOME_RE = re.compile(r'<rect x="(3[2-5]\d)" y="34" width="3" height="5" fill="#(?:ffcc76|292656)"/>')


def window_slots(b, pitch_x=3, pitch_y=3):
    x, y, w, h = b
    slots = []
    cx = x + 1
    while cx + 1 <= x + w - 1:
        cy = y + 2
        while cy + 1 <= y + h - 1:
            slots.append((cx, cy))
            cy += pitch_y
        cx += pitch_x
    return slots


def commit_windows(svg, days, rng):
    """Replace the decorative windows with one window per day."""
    svg = WINDOW_RE.sub("", svg)
    buildings = [(int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)))
                 for m in BUILDING_RE.finditer(svg)]
    buildings = sorted(b for b in buildings if b[2] >= 4 and b[3] >= 6)
    slots = []
    for b in buildings:
        slots.extend(window_slots(b))
    slots.sort(key=lambda s: (s[0], s[1]))
    days = list(days)
    home_days = days[-7:] if len(days) >= 7 else []
    grid_days = days[:-7] if len(days) >= 7 else days
    out = []
    if grid_days and slots:
        n_slots = len(slots)
        for i, (x, y) in enumerate(slots):
            day = grid_days[min(len(grid_days) - 1, i * len(grid_days) // n_slots)]
            fill, opacity = LEVEL_FILL[max(0, min(4, int(day.get("level", 0))))]
            extra = f'opacity="{fmt(opacity)}"'
            if day.get("level", 0) >= 4:
                extra += f' class="hot" style="animation-delay:-{rng.uniform(0, 2.4):.2f}s"'
            out.append(rect(x, y, 1, 1, fill, extra))
    # Byte's building: seven big windows = the last seven days, today pulses
    homes = sorted({int(m.group(1)) for m in HOME_RE.finditer(svg)})
    svg = HOME_RE.sub("", svg)
    for i, x in enumerate(homes[:7]):
        if i < len(home_days):
            day = home_days[-7:][i] if len(home_days) == 7 else home_days[i]
            fill, opacity = LEVEL_FILL[max(0, min(4, int(day.get("level", 0))))]
        else:
            fill, opacity = LEVEL_FILL[0]
        extra = f'opacity="{fmt(opacity)}"'
        if i == len(homes[:7]) - 1:
            extra += ' class="today"'
        out.append(rect(x, 34, 3, 5, fill, extra))
    # insert the windows just before the rooftop building so it keeps drawing on top
    marker = '<path d="M0 29h42v4h13v8H0Z"'
    idx = svg.index(marker)
    return svg[:idx] + "".join(out) + svg[idx:]


def weather_layer(weather, rng):
    out = []
    if weather in ("drizzle", "rain", "heavy_rain", "thunder"):
        count = {"drizzle": 25, "rain": 55, "heavy_rain": 90, "thunder": 80}[weather]
        for _ in range(count):
            x, y = rng.randint(0, 360), rng.randint(-8, 40)
            dur = rng.uniform(0.9, 1.5)
            out.append(f'<rect x="{x}" y="{y}" width="0.5" height="{rng.choice((2, 3))}" fill="#b9c8ff" opacity=".6" class="rain" '
                       f'style="animation-duration:{fmt(dur)}s;animation-delay:-{fmt(rng.uniform(0, dur))}s"/>')
        out.append(rect(0, 0, 360, 41, "#0b1030", 'opacity=".16"'))
    if weather == "snow":
        for _ in range(60):
            x, y = rng.randint(0, 360), rng.randint(-3, 40)
            dur = rng.uniform(6, 11)
            out.append(f'<rect x="{x}" y="{y}" width="0.7" height="0.7" fill="#ffffff" opacity=".85" class="snow" '
                       f'style="animation-duration:{fmt(dur)}s;animation-delay:-{fmt(rng.uniform(0, dur))}s"/>')
    if weather == "fog":
        out.append(rect(0, 14, 360, 27, "#aab4dc", 'opacity=".28"'))
    if weather == "overcast":
        out.append(rect(0, 0, 360, 41, "#0d1033", 'opacity=".25"'))
    return "".join(out)


def phase_layer(phase):
    if phase == "day":
        return rect(0, 0, 360, 41, "#9fd0ff", 'opacity=".30"')
    if phase == "dawn":
        return rect(0, 0, 360, 41, "#ffb37a", 'opacity=".14"')
    if phase == "dusk":
        return rect(0, 0, 360, 41, "#ff8a6a", 'opacity=".16"')
    return ""


def build(state=None):
    state = dict(state or {})
    phase = state.get("phase", "evening")
    weather = state.get("weather", "clear")
    rng = random.Random(state.get("seed", 3))
    svg = TEMPLATE.read_text(encoding="utf-8").rstrip()
    svg = svg.replace("</style>", STYLE + "</style>", 1)
    if phase == "day" or weather in ("overcast", "fog", "rain", "heavy_rain", "thunder"):
        svg = svg.replace("</style>", ".tw{opacity:.3}</style>", 1)
    if state.get("days"):
        svg = commit_windows(svg, state["days"], rng)
    fed = state.get("fed_today")
    snake_open = '<g transform="translate(287 21) scale(1)" >'
    start = svg.index(snake_open) + len(snake_open)
    end = svg.index("</g>", start)
    if fed:
        # awake and eating: drop the sleeping sprite and the Z's
        svg = svg[:start - len(snake_open)] + svg[end + len("</g>"):]
        svg = re.sub(r'<g transform="translate\(\d+ \d+\) scale\([\d.]+\)" ><g class="zzz".*?</g></g>', "", svg, flags=re.S)
        svg = svg[: -len("</svg>")] + awake_byte(state.get("today_count", 0)) + "</svg>"
    else:
        # asleep and hungry: Byte breathes, the Z's grow
        svg = svg[:start] + '<g class="breathe">' + svg[start:end] + "</g>" + svg[end:]
        if fed is False:
            svg = (svg.replace('translate(295 16) scale(0.62)', 'translate(295 14) scale(0.85)')
                      .replace('translate(300 11) scale(0.77)', 'translate(301 8) scale(1.05)')
                      .replace('translate(305 6) scale(0.9199999999999999)', 'translate(307 1) scale(1.25)'))
    if fed is not None:
        svg = svg[: -len("</svg>")] + streak_hud(fed, state.get("today_count", 0), state.get("streak", 0)) + "</svg>"
    plane = ('<g transform="translate(-8 7)"><g class="plane">' + rect(0, 0, 2, 0.8, "#aeb8ea")
             + '<rect x="-0.9" y="0" width="0.8" height="0.8" fill="#ff7272" class="nav"/></g></g>')
    star = '<g transform="translate(150 3)"><g class="shower">'
    for i in range(10):
        star += rect(-i * 1.2, i * 0.5, 1.2, 0.7, "#cfd6ff", f'opacity="{fmt(1 - i / 10)}"')
    star += rect(-0.3, -0.3, 1.4, 1.4, "#ffffff") + "</g></g>"
    tail = phase_layer(phase) + (plane if weather not in ("thunder", "heavy_rain", "fog") else "") + star + weather_layer(weather, rng)
    return svg[: -len("</svg>")] + tail + "</svg>"
