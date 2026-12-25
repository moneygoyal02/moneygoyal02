"""Render the night skyline (templates/night.svg) as a city of commits.

Every window of the skyline is one day of the last year (oldest on the left, newest on the right); its
brightness is that day's contribution level. The seven windows of Byte's own building are the last seven days.
Also applies the same time-of-day / weather state as the hero. Standard library only.

state keys: phase, weather, seed (as in hero.py) + days: list of {"date": "YYYY-MM-DD", "count": int, "level": 0..4}
"""

import random
import re
from pathlib import Path

from svgkit import rect, animate_discrete, fmt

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
"""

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
    # Byte breathes
    snake_open = '<g transform="translate(287 21) scale(1)" >'
    start = svg.index(snake_open) + len(snake_open)
    end = svg.index("</g>", start)
    svg = svg[:start] + '<g class="breathe">' + svg[start:end] + "</g>" + svg[end:]
    plane = ('<g transform="translate(-8 7)"><g class="plane">' + rect(0, 0, 2, 0.8, "#aeb8ea")
             + '<rect x="-0.9" y="0" width="0.8" height="0.8" fill="#ff7272" class="nav"/></g></g>')
    star = '<g transform="translate(150 3)"><g class="shower">'
    for i in range(10):
        star += rect(-i * 1.2, i * 0.5, 1.2, 0.7, "#cfd6ff", f'opacity="{fmt(1 - i / 10)}"')
    star += rect(-0.3, -0.3, 1.4, 1.4, "#ffffff") + "</g></g>"
    tail = phase_layer(phase) + (plane if weather not in ("thunder", "heavy_rain", "fog") else "") + star + weather_layer(weather, rng)
    return svg[: -len("</svg>")] + tail + "</svg>"
