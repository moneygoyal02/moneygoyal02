"""Render the rooftop hero from templates/rooftop.svg with the living-world layers, driven by a
`state` dict (time of day, weather, moon phase, caption). Standard library only.

state keys (all optional, defaults = plain evening, clear):
  phase      : "evening" | "night" | "dawn" | "day" | "dusk"
  weather    : "clear" | "clouds" | "overcast" | "fog" | "drizzle" | "rain" | "heavy_rain" | "thunder" | "snow"
  moon_phase : 0.0 new .. 0.5 full .. 1.0 new (fraction of the synodic cycle)
  caption    : text shown under the name strip, e.g. "BATHINDA · 23:40 · 14°C · LIGHT RAIN"
  seed       : int, for the random choices
"""

import datetime as dt
import json
import math
import random
import re
from pathlib import Path

from svgkit import rect, caps_text, animate_discrete, fmt, bitmap_paths
import sky

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "templates" / "rooftop.svg"
WINDOWS = HERE / "windows.json"

TEAL, PURPLE, GOLD, ICE = "#74f7cc", "#c8acff", "#ffd37d", "#e9f3ff"
NAME_SHIFT = -60

RING_CENTRE = (1427.9, 182.2)
RING_RX, RING_RY = 275.9, 24.0
RING_TILT = math.radians(-20.47)
PLANET_CENTRE, PLANET_R = (1428.0, 172.0), 150.0

STYLE = """
.glow{animation:glow 3.2s ease-in-out infinite}
@keyframes glow{0%,100%{opacity:.12}50%{opacity:.26}}
.float{animation:floatUp 5.2s linear infinite;opacity:0}
@keyframes floatUp{0%{transform:translate(0,0);opacity:0}12%{opacity:.8}70%{opacity:.5}100%{transform:translate(-10px,-96px);opacity:0}}
.plane{animation:fly 44s linear infinite}
@keyframes fly{0%{transform:translate(0,0);opacity:1}72%{transform:translate(2300px,-46px);opacity:1}72.1%,100%{opacity:0;transform:translate(0,0)}}
.strobe{animation:strobe 1.3s steps(1) infinite}
@keyframes strobe{0%,8%{opacity:1}9%,100%{opacity:0}}
.nav{animation:nav 1.3s steps(1) infinite}
@keyframes nav{0%,45%{opacity:.95}46%,100%{opacity:.15}}
.shower2{animation:trail2 17s linear infinite;opacity:0}
@keyframes trail2{0%,70%{transform:translate(0,0);opacity:0}71%{opacity:1}75%{transform:translate(-230px,112px);opacity:0}100%{opacity:0}}
.tcursor{animation:cursor 1.1s steps(1) infinite}
.rain{animation:rain linear infinite}
@keyframes rain{0%{transform:translate(0,-120px)}100%{transform:translate(-70px,760px)}}
.snow{animation:snow linear infinite}
@keyframes snow{0%{transform:translate(0,-40px)}50%{transform:translate(14px,360px)}100%{transform:translate(-6px,760px)}}
.flash{animation:flash 9s steps(1) infinite}
@keyframes flash{0%,93%,100%{opacity:0}93.5%{opacity:.5}94%{opacity:0}94.5%,95.2%{opacity:.32}}
.cloud{animation:drift linear infinite}
@keyframes drift{0%{transform:translate(0,0)}100%{transform:translate(2600px,0)}}
.live{animation:live 1.6s steps(1) infinite}
@keyframes live{0%,55%{opacity:1}56%,100%{opacity:.25}}
.rs{animation:rs 4s steps(3) infinite}
@keyframes rs{0%,100%{opacity:.5}45%,60%{opacity:1}}
.spark{animation:twinkle 4s steps(3) infinite}
"""


def ring_point(t):
    ct, st = math.cos(RING_TILT), math.sin(RING_TILT)
    ex, ey = RING_RX * math.cos(t), RING_RY * math.sin(t)
    return RING_CENTRE[0] + ex * ct - ey * st, RING_CENTRE[1] + ex * st + ey * ct


# ------------------------------------------------------------------ layers
def layer_moon(moon_phase=0.5, dur=26.0):
    n = 96
    ts = [math.pi - 2 * math.pi * i / n for i in range(n + 1)]
    pts = [ring_point(t) for t in ts]
    vis = []
    for t, (x, y) in zip(ts, pts):
        behind = math.sin(t) < 0
        inside = (x - PLANET_CENTRE[0]) ** 2 + (y - PLANET_CENTRE[1]) ** 2 < PLANET_R ** 2
        vis.append(0 if (behind and inside) else 1)
    frames = [(i / n, v) for i, v in enumerate(vis) if i == 0 or v != vis[i - 1]]
    path = "M" + " L".join(f"{fmt(x)} {fmt(y)}" for x, y in pts)
    dists = [0.0]
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        dists.append(dists[-1] + math.hypot(x1 - x0, y1 - y0))
    key_points = ";".join(fmt(round(d / dists[-1], 4)) for d in dists)
    key_times = ";".join(fmt(round(i / n, 4)) for i in range(n + 1))
    # moon disc 12 px + a dark disc sliding across it for the phase (0 = new, .5 = full)
    r = 6
    illum = (1 - math.cos(2 * math.pi * moon_phase)) / 2        # 0 new .. 1 full
    offset = 2 * r * illum                                       # how far the shadow has moved off the disc
    direction = -1 if moon_phase <= 0.5 else 1                   # waxing: lit on the right, shadow slides left
    shadow_x = direction * offset
    moon = (f'<circle r="{r}" fill="{ICE}"/>'
            f'<circle cx="2" cy="-2" r="1.6" fill="#ffffff"/><circle cx="-2" cy="2" r="1.3" fill="#c9d4f5"/>'
            f'<circle cx="{fmt(shadow_x)}" r="{r + 0.4}" fill="#0b1238" fill-opacity=".96"/>')
    motion = (f'<animateMotion dur="{fmt(dur)}s" repeatCount="indefinite" calcMode="linear" '
              f'keyPoints="{key_points}" keyTimes="{key_times}" path="{path}"/>')
    return f'<g>{moon}{animate_discrete("opacity", frames, dur)}{motion}</g>'


def layer_laptop():
    period = 6.4
    lines = [(351, 0, 34, TEAL), (360, 6, 52, PURPLE), (369, 12, 24, GOLD), (378, 6, 46, TEAL), (387, 0, 30, PURPLE)]
    out = []
    for i, (y, indent, w, colour) in enumerate(lines):
        x = 1468 + (y - 350) * 0.42 + indent
        start = 0.4 + i * 0.75
        frames = [(0, 0)] + [((start + s * 0.09) / period, round(w * s / 5, 1)) for s in range(1, 6)] + [(5.7 / period, 0)]
        out.append(f'<rect x="{fmt(x)}" y="{y}" width="0" height="4" fill="{colour}" opacity=".8">'
                   f'{animate_discrete("width", frames, period)}</rect>')
    out.append(f'<rect x="1486" y="387" width="4" height="4" fill="{TEAL}" class="tcursor"/>')
    glow = f'<ellipse cx="1500" cy="372" rx="78" ry="54" fill="{TEAL}" class="glow" filter="url(#soft)"/>'
    floats = []
    for i, gl in enumerate(["{ }", "</>", "01", "::", "fn"]):
        x = 1440 + (i * 23) % 56
        colour = [TEAL, PURPLE, GOLD][i % 3]
        floats.append(f'<g transform="translate({x} 336)"><g class="float" style="animation-delay:{fmt(-(i * 1.07))}s">'
                      f'{caps_text(gl, 0, 0, 1.3, colour)}</g></g>')
    return glow + "".join(out) + "".join(floats)


def layer_byte():
    head = "#aefbb3"
    blink = (rect(1791, 372, 3, 9, head) + rect(1801, 372, 3, 9, head)
             + rect(1791, 376, 3, 1, "#0a0b24") + rect(1801, 376, 3, 1, "#0a0b24"))
    blink_anim = animate_discrete("opacity", [(0, 0), (0.62, 1), (0.655, 0), (0.70, 1), (0.735, 0)], 4.3, begin="-1.3s")
    tongue = rect(1763, 383, 13, 2, "#ff7aa0") + rect(1760, 381, 3, 2, "#ff7aa0") + rect(1760, 385, 3, 2, "#ff7aa0")
    tongue_anim = animate_discrete("opacity", [(0, 0), (0.80, 1), (0.84, 0), (0.86, 1), (0.90, 0)], 5.9, begin="-2.2s")
    return f'<g>{blink}{blink_anim}</g><g>{tongue}{tongue_anim}</g>'


def layer_windows(windows, off_share, rng):
    """City windows. off_share = fraction that stays dark (late night / daytime); the rest flicker a little."""
    out = []
    for (x, y, w, h) in windows:
        if rng.random() < off_share:
            out.append(rect(x, y, w, h, "#171c3f", 'opacity=".94"'))
            continue
        if rng.random() < 0.45:
            dur = rng.uniform(11, 29)
            off_len = rng.uniform(0.18, 0.42)
            off_start = rng.uniform(0.05, 0.95 - off_len)
            frames = [(0, 0), (round(off_start, 3), 1), (round(off_start + off_len, 3), 0)]
            out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#171c3f" opacity="0">'
                       f'{animate_discrete("opacity", frames, round(dur, 1), begin=f"-{rng.uniform(0, dur):.1f}s")}</rect>')
    return "".join(out)


def layer_sky_objects(show_plane=True):
    out = []
    if show_plane:
        out.append('<g transform="translate(-40 158)"><g class="plane">' + rect(0, 0, 7, 2, "#9aa6d8") + rect(2, -1, 3, 1, "#c3ccf3")
                   + '<rect x="-2" y="0" width="2" height="2" fill="#ff6b6b" class="nav"/>'
                   + '<rect x="7" y="0" width="2" height="2" fill="#ffffff" class="strobe"/></g></g>')
    star = ['<g transform="translate(760 118)"><g class="shower2">']
    for i in range(18):
        star.append(rect(-i * 5, i * 2.4, 5, 3, "#d6c3ff", f'opacity="{fmt(1 - i / 18)}"'))
    star.append(rect(-2, -2, 8, 7, "white") + '</g></g>')
    return "".join(out) + "".join(star)


def layer_squares(x0=127, y0=352, size=16, pitch=24, count=42, period=3.6):
    ramp = ["#1b2144", "#24405a", "#1f8a6d", "#45d6a0", "#74f7cc", "#45d6a0", "#1f8a6d", "#24405a"]
    frames = [(i / len(ramp), c) for i, c in enumerate(ramp)]
    out = []
    for i in range(count):
        out.append(f'<rect x="{x0 + i * pitch}" y="{y0}" width="{size}" height="{size}" fill="{ramp[0]}" rx="1">'
                   f'{animate_discrete("fill", frames, period, begin=f"-{(count - i) * 0.085:.3f}s")}</rect>')
    star = '<path d="M3 0h1v2h1v1h2v1H5v1H4v2H3V5H2V4H0V3h2V2h1Z" fill="#f5f7ff"/>'
    for dx, delay in ((count * pitch + 14, -1.1), (-30, -2.3)):
        out.append(f'<g transform="translate({x0 + dx} {y0 + 1}) scale(2)" class="spark" style="animation-delay:{delay}s;animation-duration:3.1s">{star}</g>')
    return "".join(out)


def layer_caption(caption, caption2="", x0=127, y0=388, scale=3.2):
    if not caption:
        return ""
    dot = f'<rect x="{x0}" y="{y0 + 2 * scale}" width="{fmt(3 * scale)}" height="{fmt(3 * scale)}" fill="#ff6b8a" class="live"/>'
    out = dot + caps_text(caption, x0 + 5 * scale, y0, scale, "#d6def7", 'opacity=".9"')
    if caption2:
        y1 = y0 + 9 * scale
        out += caps_text(">", x0, y1, scale, PURPLE) + caps_text(caption2, x0 + 2 * 7 * scale, y1, scale, TEAL, 'opacity=".88"')
    return out


# ---------------------------------------------------------------- weather / time
CLOUD = [
    "......####......",
    "...##########...",
    ".##############.",
    "################",
    "################",
    ".##############.",
]


def layer_weather(weather, rng):
    out = []
    if weather in ("clouds", "overcast"):
        n = 3 if weather == "clouds" else 6
        for i in range(n):
            x = rng.randint(-600, 1900)
            y = rng.randint(30, 300)
            scale = rng.uniform(4, 9)
            dur = rng.uniform(140, 260)
            colour = "#2a2457" if weather == "clouds" else "#232047"
            cloud = bitmap_paths(CLOUD, {"#": colour}, 0, 0, scale, 'opacity=".85"')
            out.append(f'<g transform="translate({x} {y})"><g class="cloud" style="animation-duration:{fmt(dur)}s;animation-delay:-{fmt(rng.uniform(0, dur))}s">'
                       f'{cloud}</g></g>')
        if weather == "overcast":
            out.append(rect(0, 0, 2172, 724, "#0d1033", 'opacity=".28"'))
    if weather == "fog":
        out.append('<rect x="0" y="430" width="2172" height="300" fill="url(#fog)"/>')
        out.append(rect(0, 0, 2172, 724, "#9aa7d8", 'opacity=".12"'))
    if weather in ("drizzle", "rain", "heavy_rain", "thunder"):
        count = {"drizzle": 90, "rain": 200, "heavy_rain": 320, "thunder": 280}[weather]
        length = {"drizzle": 12, "rain": 18, "heavy_rain": 24, "thunder": 22}[weather]
        for _ in range(count):
            x = rng.randint(0, 2172)
            y = rng.randint(-120, 700)
            dur = rng.uniform(0.9, 1.5)
            out.append(f'<rect x="{x}" y="{y}" width="3" height="{length}" fill="#b9c8ff" opacity=".66" class="rain" '
                       f'style="animation-duration:{fmt(dur)}s;animation-delay:-{fmt(rng.uniform(0, dur))}s"/>')
        out.append(rect(0, 0, 2172, 724, "#0b1030", 'opacity=".18"'))
        if weather == "thunder":
            out.append(rect(0, 0, 2172, 724, "#ffffff", 'class="flash"'))
    if weather == "snow":
        for _ in range(140):
            x = rng.randint(0, 2172)
            y = rng.randint(-40, 700)
            dur = rng.uniform(6, 11)
            s = rng.choice((2, 3, 3, 4))
            out.append(f'<rect x="{x}" y="{y}" width="{s}" height="{s}" fill="#ffffff" opacity=".8" class="snow" '
                       f'style="animation-duration:{fmt(dur)}s;animation-delay:-{fmt(rng.uniform(0, dur))}s"/>')
    return "".join(out)


def layer_phase(phase):
    """Sky tint for the time of day (the painting itself is an evening scene)."""
    if phase == "dawn":
        return '<rect x="0" y="0" width="2172" height="724" fill="url(#dawn)"/>'
    if phase == "dusk":
        return '<rect x="0" y="0" width="2172" height="724" fill="url(#dusk)"/>'
    if phase == "day":
        return '<rect x="0" y="0" width="2172" height="724" fill="url(#day)"/>'
    return ""


def phase_defs():
    return ('<linearGradient id="dawn" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0" stop-color="#2a1d5c" stop-opacity="0"/><stop offset=".55" stop-color="#ff9a6a" stop-opacity=".18"/>'
            '<stop offset=".72" stop-color="#ffb37a" stop-opacity=".34"/><stop offset=".8" stop-color="#ff7a5c" stop-opacity=".12"/>'
            '<stop offset="1" stop-color="#000" stop-opacity="0"/></linearGradient>'
            '<linearGradient id="dusk" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0" stop-color="#3b1a66" stop-opacity=".08"/><stop offset=".5" stop-color="#ff7eb3" stop-opacity=".16"/>'
            '<stop offset=".72" stop-color="#ff9d5c" stop-opacity=".34"/><stop offset=".82" stop-color="#ff6a4d" stop-opacity=".1"/>'
            '<stop offset="1" stop-color="#000" stop-opacity="0"/></linearGradient>'
            '<linearGradient id="day" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0" stop-color="#8fc3ff" stop-opacity=".42"/><stop offset=".6" stop-color="#9fd0ff" stop-opacity=".30"/>'
            '<stop offset=".78" stop-color="#ffe9b0" stop-opacity=".26"/><stop offset="1" stop-color="#9fd0ff" stop-opacity=".12"/></linearGradient>'
            '<linearGradient id="fog" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0" stop-color="#aab4dc" stop-opacity="0"/><stop offset=".35" stop-color="#aab4dc" stop-opacity=".5"/>'
            '<stop offset="1" stop-color="#aab4dc" stop-opacity=".2"/></linearGradient>')


# ------------------------------------------------------------------ template edits
def relayout_title(svg):
    svg = re.sub(r'<g transform="translate\(125 155\) scale\(4\.7\)" >.*?</g>', "", svg, count=1, flags=re.S)
    for x in (453, 506, 559):
        svg = re.sub(r'<g transform="translate\(%d 155\) scale\(4\.1\)" >.*?</g>' % x, "", svg, count=1, flags=re.S)
    svg = re.sub(r'<g transform="translate\(127 411\) scale\(3\.7\)" >.*?</g>', "", svg, count=1, flags=re.S)
    svg = re.sub(r'<g transform="translate\(181 415\) scale\(4\.3\)" >.*?</g>', "", svg, count=1, flags=re.S)
    svg = svg.replace("<title>Money Goyal · Player 02 · Jalandhar, India</title>", "<title>Money Goyal</title>")
    s = NAME_SHIFT
    svg = svg.replace('translate(120 222) scale(13.3)', f'translate(120 {222 + s}) scale(13.3)')
    svg = re.sub(r'(<g class="cursor"><rect x="[\d.]+" y=")324(")', r'\g<1>%d\2' % (324 + s), svg)
    return svg


def build(state=None):
    state = dict(state or {})
    phase = state.get("phase", "evening")
    weather = state.get("weather", "clear")
    rng = random.Random(state.get("seed", 7))
    windows = json.loads(WINDOWS.read_text(encoding="utf-8"))
    svg = relayout_title(TEMPLATE.read_text(encoding="utf-8").rstrip())

    off_share = {"evening": 0.0, "dusk": 0.0, "night": 0.55, "dawn": 0.7, "day": 0.9}[phase]
    star_opacity = {"evening": 1, "night": 1, "dusk": 0.45, "dawn": 0.35, "day": 0.0}[phase]
    if weather in ("overcast", "fog", "rain", "heavy_rain", "thunder", "snow"):
        star_opacity = min(star_opacity, 0.35)

    extra_style = STYLE
    if star_opacity < 1:
        extra_style += ".shower,.shower2{display:%s}" % ("none" if star_opacity < 0.5 else "inline")
    # the real sky replaces the decorative overlay stars
    when_utc = state.get("utc") or dt.datetime.now(dt.timezone.utc)
    if isinstance(when_utc, str):
        when_utc = dt.datetime.fromisoformat(when_utc)
    sky_layer, sky_info = sky.layer_sky(when_utc, state.get("lat", 30.211), state.get("lon", 74.9455), phase, weather,
                                        state.get("moon_phase", 0.5), rng)
    extra_style += ".tw{display:none}"
    defs = ('<filter id="soft" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="16"/></filter>' + phase_defs())

    layers = (
        '<g id="living">'
        + layer_phase(phase)
        + layer_windows(windows, off_share, rng)
        + layer_moon(state.get("moon_phase", 0.5))
        + layer_laptop()
        + layer_byte()
        + layer_sky_objects(show_plane=weather not in ("thunder", "heavy_rain", "fog"))
        + layer_squares(y0=415 + NAME_SHIFT)
        + layer_caption(state.get("caption", ""), state.get("caption2", ""))
        + layer_weather(weather, rng)
        + '</g>'
    )
    svg = svg.replace("</style>", extra_style + "</style>", 1)
    svg = svg.replace("</defs>", defs + "</defs>", 1)
    image_end = svg.index("/>", svg.index("<image ")) + 2
    svg = svg[:image_end] + sky_layer + svg[image_end:]
    assert svg.endswith("</g></svg>")
    build.last_sky_info = sky_info
    return svg[: -len("</g></svg>")] + layers + "</g></svg>"


if __name__ == "__main__":
    import sys
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "dist" / "rooftop.svg"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build({"caption": "PREVIEW"}), encoding="utf-8")
    print("wrote", out)
