"""Rooftop Chronoscope. Compile a small, link-navigable instrument for GitHub Markdown.

Rewind: the final paired weather/temperature reading in each completed local-hour bucket.
Forward: six future even-hour sky maps with the Sun at least 12 degrees below the horizon.
No browser JS, live requests, new tokens or third-party packages. Run AFTER tools/live.py.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import math
import re
from pathlib import Path

import live
import sky
from cards import card_frame
from pixelfont import CAPS, CAPS_ADVANCE, DISPLAY, caps_width, cells_to_path

HERE = Path(__file__).resolve().parent
IST = dt.timezone(live.TZ_OFFSET)
UTC = dt.timezone.utc
HOUR = dt.timedelta(hours=1)
PROFILE = 'https://github.com/moneygoyal02'
MINT = '#81f4ce'
LILAC = '#c0aeff'
GOLD = '#ffd39b'
WHITE = '#f5f4fe'
SOFT = '#b6c0d5'
MUTED = '#97a6bf'
GRID = '#35425b'
WEATHER_LABELS = {label for label, _ in live.WMO.values()} | {'CLOUDY'}


def weather_tape(diary, now):
    """Ordered hourly buckets, oldest first. Never invent minutes or bridge gaps in the diary."""
    end = now.astimezone(IST).replace(minute=0, second=0, microsecond=0)
    slots = []
    for age in range(24, 0, -1):
        start = end - age * HOUR
        entry = diary.get(start.date().isoformat(), {})
        pairs = []
        weather = entry.get('weather', [])
        temps = entry.get('temps', [])
        # If the parallel arrays disagree, the hour of a temperature cannot safely be inferred.
        if len(weather) == len(temps):
            for observation, temp in zip(weather, temps):
                if not isinstance(observation, list) or len(observation) != 2:
                    continue
                hour, label = observation
                if hour != start.hour or not isinstance(label, str) or label not in WEATHER_LABELS:
                    continue
                if type(temp) not in (int, float) or not math.isfinite(temp) or not -90 <= temp <= 65:
                    continue
                pairs.append((label, temp))
        slot = {'at': start, 'n': len(pairs), 'age': age, 'weather': None,
                'temp': None, 'low': None, 'high': None}
        if pairs:
            slot['weather'], slot['temp'] = pairs[-1]
            slot['low'] = min(temp for _, temp in pairs)
            slot['high'] = max(temp for _, temp in pairs)
        slots.append(slot)
    return slots


def dark_stops(now):
    """Future local whole hours only. This screen is a sky projection, NOT a weather forecast."""
    base = now.astimezone(IST).replace(minute=0, second=0, microsecond=0)
    stops = []
    for offset in range(1, 73):
        at = base + offset * HOUR
        if at.hour % 2 != 0:
            continue
        altitude = live.sun_altitude(at.astimezone(UTC))
        if altitude <= -12:
            stops.append(sky_frame(at, altitude))
            if len(stops) == 6:
                break
    if not stops:
        raise ValueError('No dark-sky stop for the configured station in the search window')
    return stops


def sky_frame(at, sun_alt):
    jd = sky.julian_date(at.astimezone(UTC))
    stars = {}
    for item in sky.STARS:
        ra, dec = sky.star_radec(item, jd)
        alt, az = sky.alt_az(ra, dec, jd, live.LAT, live.LON)
        if alt > 0:
            stars[item[0]] = {'alt': alt, 'az': az, 'mag': item[3], 'color': item[4], 'radec': (ra, dec)}
    bright = sorted((name for name in stars if stars[name]['alt'] >= 10), key=lambda n: stars[n]['mag'])
    target = bright[0] if bright else None
    trail = []
    if target:
        for minutes in range(0, 61, 5):
            sample = at + dt.timedelta(minutes=minutes)
            alt, az = sky.alt_az(*stars[target]['radec'], sky.julian_date(sample.astimezone(UTC)), live.LAT, live.LON)
            if alt < 0:
                break
            trail.append((alt, az))
    planets = {}
    for name in sky.PLANETS:
        alt, az = sky.alt_az(*sky.planet_radec(name, jd), jd, live.LAT, live.LON)
        if alt > 0:
            planets[name] = (alt, az)
    moon_alt, moon_az = sky.alt_az(*sky.moon_radec(jd), jd, live.LAT, live.LON)
    return {'at': at, 'sun_alt': sun_alt, 'stars': stars, 'target': target, 'trail': trail,
            'moon_alt': moon_alt, 'moon_az': moon_az, 'planets': planets}


def stamp(t, fmt='%d %b · %H:%M'):
    return t.strftime(fmt).upper()


def direction(az):
    points = ('N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW')
    return points[int((az + 22.5) // 45) % 8]


def num(value):
    return f'{value:g}' if value is not None else '—'


def esc(value):
    return html.escape(str(value), quote=True)


GLYPHS = {
    '●': ('.....', '.....', '.###.', '.###.', '.###.', '.....', '.....'),
    '◇': ('.....', '..#..', '.#.#.', '#...#', '.#.#.', '..#..', '.....'),
}
ALIAS = {'–': '-', '—': '-'}


def pixel_scale(size):
    """Cell size that gives the pixel font about the same line length as ordinary type of this size."""
    return max(1.12, size * .088)


def text(x, y, value, size=14, fill=SOFT, *, anchor='start'):
    """Pixel lettering with its baseline at y. plate() defines the glyphs that end up being used."""
    value = ''.join(ALIAS.get(ch, ch) for ch in ' '.join(str(value).split())).upper()
    scale = pixel_scale(size)
    width = caps_width(value) * scale
    left = x - {'start': 0, 'middle': width / 2, 'end': width}[anchor]
    uses = ''.join(f'<use href="#g{ord(ch):x}" x="{i * CAPS_ADVANCE}"/>' for i, ch in enumerate(value) if ch != ' ')
    return f'<g transform="translate({left:.2f} {y - 7 * scale:.2f}) scale({scale:.3f})" fill="{fill}">{uses}</g>'


def glyph_defs(markup):
    out = []
    for code in sorted(set(re.findall(r'href="#g([0-9a-f]+)"', markup))):
        rows = GLYPHS.get(chr(int(code, 16))) or CAPS[chr(int(code, 16))]
        cells = {(x, y) for y, row in enumerate(rows) for x, bit in enumerate(row) if bit == '#'}
        out.append(f'<path id="g{code}" d="{cells_to_path(cells)}"/>')
    return '<defs>' + ''.join(out) + '</defs>'


def path(d, stroke, width=1, *, fill='none', attrs=''):
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{width:g}" {attrs}/>'


def dot(x, y, radius, fill, extra=''):
    return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{radius:.2f}" fill="{fill}" {extra}/>'


def rect(x, y, w, h, fill, rx=0, extra=''):
    return f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{rx:g}" fill="{fill}" {extra}/>'


def poly(points):
    return 'M' + ' L'.join(f'{x:.2f} {y:.2f}' for x, y in points)


DEFS = '''<defs>
  <linearGradient id="panel" x1="0" y1="0" x2="1" y2=".75"><stop stop-color="#11192d"/><stop offset=".55" stop-color="#101426"/><stop offset="1" stop-color="#19182f"/></linearGradient>
  <linearGradient id="sink" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#81f4ce" stop-opacity=".23"/><stop offset="1" stop-color="#81f4ce" stop-opacity="0"/></linearGradient>
  <radialGradient id="glass"><stop stop-color="#282641"/><stop offset="1" stop-color="#131a2c"/></radialGradient>
  <pattern id="mesh" width="12" height="12" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r=".7" fill="#b0c6ea" opacity=".21"/></pattern>
</defs><style>
@keyframes spindle{to{transform:rotate(360deg)}}
@keyframes running{to{stroke-dashoffset:-20}}
@media(prefers-reduced-motion:no-preference){.spindle{animation:spindle 42s linear infinite}.trail{animation:running 3s linear infinite}}
</style>'''


def plate(h, title, desc, body, *, width=800, accent='#5f6b92'):
    markup = ''.join(body)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{h}" viewBox="0 0 {width} {h}" '
            f'role="img" aria-labelledby="title description"><title id="title">{esc(title)}</title>'
            f'<desc id="description">{esc(desc)}</desc>{DEFS}{glyph_defs(markup)}'
            + card_frame(width, h, accent) + markup + '</svg>\n')


def project(alt, az, cx, cy, radius):
    r = radius * (90 - alt) / 90
    a = math.radians(az)
    # Looking up: N at the top, E on the left. Equal distances for equal altitude changes.
    return cx - r * math.sin(a), cy - r * math.cos(a)


def star_map(frame, cx, cy, radius, *, miniature=False, layer="all"):
    result = []
    if layer != 'targets':
        result = [dot(cx, cy, radius, 'url(#glass)', 'stroke="#586181" stroke-width="1.2"')]
        for fraction in (1/3, 2/3):
            result.append(dot(cx, cy, radius*fraction, 'none', 'stroke="#394660" stroke-width=".85" stroke-dasharray="2 4"'))
        for compass in (0, 90, 180, 270):
            x, y = project(0, compass, cx, cy, radius)
            result.append(path(poly([(cx, cy), (x, y)]), '#343b56', .85))
        for tick in range(0, 360, 5):
            a = math.radians(tick)
            length = 4 if tick % 30 == 0 else 1.8
            p1 = (cx + (radius+1)*math.sin(a), cy + (radius+1)*math.cos(a))
            p2 = (cx + (radius+1+length)*math.sin(a), cy + (radius+1+length)*math.cos(a))
            result.append(path(poly([p1, p2]), '#6e7593', 1))
    if layer == 'base':
        return result
    for _, chain in sky.LINES:
        for name1, name2 in zip(chain, chain[1:]):
            if name1 not in frame['stars'] or name2 not in frame['stars']:
                continue
            ends = [frame['stars'][n] for n in (name1, name2)]
            points = [project(s['alt'], s['az'], cx, cy, radius) for s in ends]
            result.append(path(poly(points), '#8278b5', 1, attrs='opacity=".74"'))
    for name, s in frame['stars'].items():
        x, y = project(s['alt'], s['az'], cx, cy, radius)
        r = max(1, min(3, 2.4 - .44*s['mag'])) * (.72 if miniature else 1)
        result.append(dot(x, y, r, s['color']))
    for alt, az in frame['planets'].values():
        x, y = project(alt, az, cx, cy, radius)
        d = 1.8 if miniature else 3
        result.append(rect(x-d, y-d, d*2, d*2, '#181a30', .5, f'stroke="{LILAC}" stroke-width="1.5"'))
    if frame['trail']:
        trace = [project(alt, az, cx, cy, radius) for alt, az in frame['trail']]
        result.append(path(poly(trace), MINT, 1.8, attrs='stroke-dasharray="3 2" class="trail"'))
        x, y = trace[0]
        result.append(dot(x, y, 5 if miniature else 7.5, 'none', f'stroke="{MINT}" stroke-width="1.5"'))
        result.append(dot(x, y, 2.2, MINT))
    if frame['moon_alt'] > 0:
        x, y = project(frame['moon_alt'], frame['moon_az'], cx, cy, radius)
        d = 2.8 if miniature else 4.4
        result.append(path(poly([(x,y-d),(x+d,y),(x,y+d),(x-d,y)]) + ' Z', GOLD, 1, fill=GOLD))
    if not miniature:
        for az, label in ((0, 'N'), (90, 'E'), (180, 'S'), (270, 'W')):
            x, y = project(0, az, cx, cy, radius+16)
            result.append(text(x, y+4, label, 12, SOFT, anchor='middle'))
    return result


def traces(slots, x, y, w, h):
    """Separate polylines for contiguous samples, plus honest daily scale and coordinates."""
    valid = [s for s in slots if s['n']]
    lo = math.floor(min((s['low'] for s in valid), default=0)/2)*2 - 1
    hi = math.ceil(max((s['high'] for s in valid), default=2)/2)*2 + 1
    def position(i, value):
        return (x + w*i/(len(slots)-1), y + h - h*(value-lo)/(hi-lo))
    tracks = []
    run = []
    for i, slot in enumerate(slots):
        if slot['n']:
            run.append(position(i, slot['temp']))
        elif run:
            tracks.append(run)
            run = []
    if run:
        tracks.append(run)
    return lo, hi, position, tracks


# Two independent links in the README. The art plays entirely inside each SVG;
# with animation disabled the first complete exposure is always visible.
_CAPS = {
    'R': ('#####.', '##..##', '##..##', '##..##', '#####.', '##.##.', '##..##', '##..##', '##..##'),
    'N': ('##...##', '###..##', '###..##', '####.##', '##.#.##', '##.####', '##..###', '##..###', '##...##'),
}


def pixel_title(label, x, y, width, accent):
    cells = set()
    left = 0
    for letter in label:
        rows = _CAPS[letter] if letter in _CAPS else DISPLAY[letter]
        for dy, row in enumerate(rows):
            for dx, bit in enumerate(row):
                if bit == '#':
                    cells.add((left + dx, dy))
        left += len(rows[0]) + 1
    scale = min(width / (left-1), 3.5)
    d = cells_to_path(cells)
    return (f'<g transform="translate({x} {y}) scale({scale:.4f})">'
            f'<path d="{d}" transform="translate(.16 .44)" fill="{accent}" opacity=".42"/>'
            f'<path d="{d}" fill="{WHITE}"/></g>')


def exposure_styles(count, seconds):
    # Exactly one layer at a time, even at the loop boundary. No motion is the default.
    rules = ['.sample{opacity:0}.first{opacity:1}',
             f'@keyframes stepFrame{{0%{{opacity:1}}{100/count:.7f}%,100%{{opacity:0}}}}',
             '@media(prefers-reduced-motion:no-preference){',
             f'.sample{{animation:stepFrame {count*seconds:g}s steps(1,end) infinite}}']
    for i in range(count):
        rules.append(f'.f{i}{{animation-delay:{(i-count)*seconds:g}s}}')
    return '<style>' + ''.join(rules) + '}</style>'


def sample(i, content):
    first = ' first' if i == 0 else ''
    return f'<g class="sample f{i}{first}">' + ''.join(content) + '</g>'


def console_face(label, mode, accent, *, compact=False):
    w, h = (300, 152) if compact else (400, 124)
    direction = -1 if label == 'Rewind' else 1
    arrow = 'M0 0V10L8 5Z M9 0V10L17 5Z'
    arrow_x = 36 if direction < 0 else 19
    parts = [rect(10, 9, w-20, h-18, 'url(#mesh)'),
             path(f'M14 1H{w-14}', accent, 1.5, attrs='opacity=".4"'),
             path('M13 1H66', accent, 2.6),
             f'<g transform="translate({arrow_x} 20) scale({direction} 1)">{path(arrow, "none", fill=accent)}</g>',
             text(45, 31, mode, 16 if compact else 13, accent),
             pixel_title(label, 18, 53 if compact else 46, 159 if compact else 174, accent)]
    # Pixel arrow for a real, linked destination, not a control drawn inside the SVG.
    arrow_path = 'M3 0H14V11H11V5H9V7H7V9H5V11H3V13H0V10H2V8H4V6H6V4H8V3H3Z'
    parts.append(f'<g transform="translate({w-28} 13)">{path(arrow_path, "none", fill=accent)}</g>')
    return parts, w, h


def rewind_control(slots, *, compact=False):
    parts, width, height = console_face('Rewind', '24H WEATHER', MINT, compact=compact)
    x, y, w, h = (189, 66, 91, 36) if compact else (219, 43, 160, 38)
    _, _, position, runs = traces(slots, x, y, w, h)
    parts.extend([path(f'M{x} {y-6}h{w} M{x} {y+h/2}h{w}', GRID, attrs='stroke-dasharray="2 4"'),
                  path(f'M{x} {y+h+5}h{w}', GRID)])
    for run in runs:
        if len(run) > 1:
            fill_path = poly(run) + f' V{y+h+5} H{run[0][0]:.2f} Z'
            parts.extend([path(fill_path, 'none', fill='url(#sink)'), path(poly(run), MINT, 2.3)])
        else:
            parts.append(dot(*run[0], 2, MINT))
    for i, slot in enumerate(slots):
        x_tick, _ = position(i, 0)
        parts.append(rect(x_tick-1, y+h+13, 2, 5, MINT if slot['n'] else GRID, .8, 'opacity=".55"'))
    parts.append(exposure_styles(len(slots), 1.8))
    for i, slot in enumerate(reversed(slots)):
        at = slot['at']
        px, py = position(len(slots)-1-i, slot['temp'] if slot['n'] else 0)
        reading = f'{at:%H}h IST   /   ' + (f'{num(slot["temp"])}°C' if slot['n'] else 'gap')
        art = [text(18, height-18, reading, 19 if compact else 16, WHITE),
               path(f'M{px:.2f} {y-7}v{h+20}', MINT, 1.3, attrs='opacity=".8"'),
               rect(px-2, y+h+11, 4, 8, WHITE, .5)]
        if slot['n']:
            art.extend([dot(px, py, 7.5, MINT, 'opacity=".16"'),
                        dot(px, py, 4.1, '#101928', f'stroke="{MINT}" stroke-width="2"'),
                        dot(px, py, 1.6, WHITE)])
        parts.append(sample(i, art))
    return plate(height, 'Rewind · 24 hours of Bathinda weather',
                 'Last saved reading in each completed hour, newest to oldest. Gaps mean no reading.',
                 parts, width=width)


def night_control(stops, *, compact=False):
    parts, width, height = console_face('Night dial', 'SKY MODEL', LILAC, compact=compact)
    cx, cy, r = (234, 74, 41) if compact else (311, 61, 45)
    parts.extend(star_map(stops[0], cx, cy, r, miniature=True, layer='base'))
    parts.append(exposure_styles(len(stops), 4.2))
    for i, frame in enumerate(stops):
        art = star_map(frame, cx, cy, r, miniature=True, layer='targets')
        label = frame['at'].strftime('%d %b · %H:%M IST').upper()
        art.append(text(18, height-18, label, 18 if compact else 16, WHITE))
        parts.append(sample(i, art))
    arc = path(f'M{-r-7} 0 A{r+7} {r+7} 0 0 1 0 {-r-7}', LILAC, 2.2)
    pin = dot(0, -r-7, 2.7, LILAC)
    parts.append(f'<g transform="translate({cx} {cy})"><g class="spindle">{arc}{pin}</g></g>')
    return plate(height, 'Night dial · calculated sky over Bathinda',
                 'Six upcoming dark-sky maps. A mint ring follows the selected star. Not a weather forecast.',
                 parts, width=width)


def weather_icon(x, y, label, when):
    cloud = 'M5 29 C2 29 0 26 0 23 C0 19 3 16 7 16 C8 10 12 7 18 7 C23 7 27 10 29 15 C34 15 38 18 38 23 C38 27 35 29 31 29 Z'
    parts = []
    if label is None:
        parts.append(path('M2 21H33', MUTED, 2, attrs='stroke-dasharray="4 5"'))
    elif 'CLEAR' in label and live.sun_altitude(when.astimezone(UTC)) < -4:
        parts.append(path('M19 2l3 12 12 4-12 3-3 13-3-13-12-3 12-4Z', LILAC, 1.8))
        parts.append(dot(34, 6, 1.8, LILAC))
    elif 'CLEAR' in label:
        parts.append(dot(18, 18, 8, 'none', f'stroke="{GOLD}" stroke-width="2"'))
        for a in range(0, 360, 45):
            parts.append(f'<g transform="rotate({a} 18 18)">{path("M18 2V6", GOLD, 2)}</g>')
    elif 'FOG' in label:
        parts.append(path('M4 11H32 M0 18H26 M9 25H36 M4 32H25', SOFT, 2))
    else:
        parts.append(path(cloud, LILAC, 1.9, fill='#272744'))
        if any(word in label for word in ('RAIN','DRIZZLE','SHOWER','THUNDER','SNOW')):
            parts.append(path('M9 32l-2 5 M18 32l-2 5 M27 32l-2 5', MINT, 2))
    return f'<g transform="translate({x} {y})">' + ''.join(parts) + '</g>'


def replay_card(slots, i, *, compact=False):
    slot = slots[i]
    when = slot['at']
    temp = f'{num(slot["temp"])}°C' if slot['n'] else 'No sample'
    label = slot['weather'] or 'UNRECORDED HOUR'
    parts = [text(24, 32, '01 / REWIND', 13, MINT),
             text(776, 32, 'BATHINDA    /    ARCHIVE', 12, SOFT, anchor='end'), path('M24 48H776', GRID),
             weather_icon(27, 66, slot['weather'], when),
             text(24, 167, temp, 47 if slot['n'] else 32, WHITE),
             text(26, 196, label, 15, MINT),
             text(26, 222, stamp(when, '%d %b %Y'), 13, SOFT),
             text(26, 245, f'{when:%H}:00–{when:%H}:59 IST', 13, SOFT),
             path('M258 65V248', GRID), text(285, 80, 'TEMPERATURE TAPE', 12, SOFT),
             text(770, 80, '°C', 12, MUTED, anchor='end')]
    x, y, w, h = 297, 102, 441, 102
    if compact:
        parts = [text(18, 26, '01 / REWIND', 12, MINT),
                 text(382, 26, stamp(when, '%d %b') + '   /   IST', 12, SOFT, anchor='end'),
                 path('M18 39H382', GRID), weather_icon(19, 51, slot['weather'], when),
                 text(68, 90, temp, 34 if slot['n'] else 26, WHITE),
                 text(68, 114, label, 14, MINT),
                 text(379, 85, f'{when:%H}:00–{when:%H}:59', 14, SOFT, anchor='end')]
        x, y, w, h = 27, 142, 318, 67
    lo, hi, pos, runs = traces(slots, x, y, w, h)
    for grade in (lo, (hi+lo)/2, hi):
        _, gy = pos(0, grade)
        parts += [path(f'M{x} {gy:.2f}h{w}', GRID, .9, attrs='stroke-dasharray="2 5"'),
                  text(x+w+13, gy+4, num(grade), 11, MUTED)]
    sx, _ = pos(i, lo)
    parts.append(rect(sx-5, y, 10, h, '#81f4ce', 4, 'opacity=".085"'))
    for run in runs:
        if len(run) > 1:
            parts.append(path(poly(run) + f' V{y+h} H{run[0][0]:.2f} Z', 'none', fill='url(#sink)'))
            parts.append(path(poly(run), MINT, 2.2))
        for px, py in run:
            parts.append(dot(px, py, 2, MINT))
    parts.append(path(f'M{sx:.2f} {y}v{h+8}', LILAC, 1.3, attrs='stroke-dasharray="3 4"'))
    if slot['n']:
        px, py = pos(i, slot['temp'])
        parts += [dot(px, py, 6, '#1a2035', f'stroke="{LILAC}" stroke-width="2"'), dot(px, py, 2, WHITE)]
    for j in (0, 6, 12, 18, 23):
        tick, _ = pos(j, lo)
        parts.append(text(tick, y+h+23, slots[j]['at'].strftime('%Hh'), 11, MUTED, anchor='middle'))
    if compact:
        parts.extend([path('M18 248H382', GRID), text(18, 269, '●  RECORDED   ·   GAPS = NO DATA', 11, MINT)])
        return plate(284, f'Weather tape · {stamp(when)} IST', f'{label}; {temp}.', parts, width=400)
    parts += [path('M24 263H776', GRID), text(26, 286, '●  RECORDED', 11, MINT),
              text(770, 286, 'LAST SAVED READING PER HOUR   ·   GAPS = NO DATA', 11, SOFT, anchor='end')]
    return plate(300, f'Weather tape · {stamp(when)} IST', f'{label}. {temp}. Last saved reading in the selected hour.', parts)


def sky_card(frame, *, compact=False):
    at = frame['at']
    name = frame['target']
    target = frame['stars'].get(name, {})
    moon = ('below horizon' if frame['moon_alt'] < 0 else f'{frame["moon_alt"]:.0f}° {direction(frame["moon_az"])}')
    if compact:
        parts = [text(17, 25, '02 / NIGHT DIAL', 12, LILAC),
                 text(384, 25, stamp(at, '%d %b') + '   /   IST', 12, SOFT, anchor='end'),
                 path('M17 39H383', GRID), rect(212, 48, 164, 142, 'url(#mesh)'),
                 text(17, 89, at.strftime('%H:%M'), 40, WHITE),
                 text(18, 115, 'TRACKED STAR', 11, MINT),
                 text(17, 145, (name or 'None').title(), 26, WHITE),
                 text(18, 170, f'{target["alt"]:.0f}° up   /   {direction(target["az"])}' if name else 'No target', 14, SOFT),
                 text(18, 195, f'Moon: {moon}', 13, GOLD)]
        parts.extend(star_map(frame, 294, 126, 61))
        parts.extend([path('M17 215H383', GRID), text(18, 237, '◇  CALCULATED   ·   CLEAR-SKY MODEL', 11, LILAC)])
        return plate(252, f'Night dial · {stamp(at)} IST', f'Calculated sky, tracking {name}.', parts, width=400)
    parts = [rect(395, 52, 377, 226, 'url(#mesh)'),
             text(24, 32, '02 / NIGHT DIAL', 13, LILAC),
             text(776, 32, 'BATHINDA    /    SKY MODEL', 12, SOFT, anchor='end'), path('M24 48H776', GRID),
             text(26, 81, stamp(at, '%d %b %Y') + '   /   IST', 14, SOFT),
             text(22, 140, at.strftime('%H:%M'), 58, WHITE),
             text(26, 168, 'BRIGHTEST CATALOG STAR ABOVE 10°', 11.5, MINT),
             text(24, 207, (name or 'None').title(), 34, WHITE),
             text(26, 234, f'{target["alt"]:.0f}° altitude   /   {direction(target["az"])} · {target["az"]:.0f}°' if name else 'No target at this time', 15, SOFT),
             text(26, 262, f'Moon: {moon}', 14, GOLD), path('M393 65V270', GRID)]
    parts.extend(star_map(frame, 585, 164, 92))
    parts += [path('M24 286H776', GRID), text(26, 311, '◇  CALCULATED', 11, LILAC),
              text(770, 311, 'MINT TRACE = NEXT HOUR ABOVE HORIZON   ·   CLEAR-SKY GEOMETRY', 11, SOFT, anchor='end')]
    return plate(326, f'Night dial · {stamp(at)} IST', f'Calculated all-sky view, not a forecast. Target: {name}. Moon: {moon}.', parts)


def replay_name(slot):
    return 'replay' if slot['age'] == 1 else f'replay-{slot["age"]:02d}'


def future_name(i):
    return 'sky' if i == 0 else f'sky-{i+1:02d}'


def image_link(alt, file, key):
    return (f'<picture>\n  <source media="(max-width: 620px)" srcset="./{file}-small.svg?v={key}">\n'
            f'  <img src="./{file}.svg?v={key}" width="800" alt="{esc(alt)}">\n</picture>')


def replay_page(slots, i, key):
    slot = slots[i]
    at = slot['at']
    caption = (f"**{num(slot['temp'])} °C · {slot['weather'].lower()}.** "
               f"Last saved reading from {at:%H}:00–{at:%H}:59 IST."
               if slot['n'] else '**No reading was saved during this hour.** The tape leaves a gap.')
    header = [f'[← Rooftop]({PROFILE})　/　**Rewind**　/　[Night dial →](./sky.md)',
              f'# Rewind · {at:%d %b, %H}:00 IST', caption,
              image_link(f'24-hour temperature tape with {at:%d %b %H}:00 selected', replay_name(slot), key)]
    nav = []
    if i > 0:
        nav.append(f'[◀ Previous hour · {slots[i-1]["at"]:%H:%M}](./{replay_name(slots[i-1])}.md)')
    if i < len(slots)-1:
        nav.append(f'[Next hour · {slots[i+1]["at"]:%H:%M} ▶](./{replay_name(slots[i+1])}.md)')
    header += ['　·　'.join(nav), '<details><summary>Choose an hour on the tape</summary>']
    for day in sorted({s['at'].date() for s in slots}):
        links = []
        for j, other in enumerate(slots):
            if other['at'].date() != day:
                continue
            label = other['at'].strftime('%H:%M')
            links.append(f'**{label}**' if j == i else f'[{label}](./{replay_name(other)}.md)')
        header.append(f'**{day:%d %b}** · ' + ' · '.join(links))
    header += ['</details>', 'The tape covers the last 24 **completed** hours in Bathinda. '
               'Readings come from the Open-Meteo values saved by the rooftop renderer. '
               'The archive records the hour, not the exact minute.']
    return "\n\n".join(header) + "\n"


def future_page(stops, i, key):
    frame = stops[i]
    at = frame['at']
    target = frame['target']
    if target:
        star = frame['stars'][target]
        finding = (f"**Look {direction(star['az'])} for {target.title()}**, about {star['alt']:.0f}° above the horizon. "
                   'The mint ring marks it; the dotted trace shows where it moves over the next hour while above the horizon.')
    else:
        finding = 'No star in the rooftop catalog clears the 10° target cutoff at this time.'
    labels = []
    for j, other in enumerate(stops):
        time_label = other['at'].strftime('%d %b %H:%M')
        labels.append(f'**{time_label}**' if j == i else f'[{time_label}](./{future_name(j)}.md)')
    visible_planets = ', '.join(f'{name.title()} ({direction(az)}, {alt:.0f}° up)'
                                for name, (alt, az) in frame['planets'].items())
    planet_note = ('Violet squares mark ' + visible_planets + '.' if visible_planets else
                   'None of the four tracked planets are above the horizon at this stop.')
    lines = [f'[← Rooftop]({PROFILE})　/　[◀ Rewind](./replay.md)　/　**Night dial**',
             f'# Night dial · {at:%d %b, %H:%M} IST', finding,
             image_link(f'Calculated overhead sky map for {at:%d %b %H:%M} IST', future_name(i), key),
             '**Turn the dial:** ' + ' · '.join(labels),
             'This is an approximate sky map, **not a weather forecast**. North is up and east is left, as when looking overhead. '
             'The rim is the horizon; the center is directly overhead. A gold diamond marks the Moon if it is above the horizon.',
             planet_note,
             'These are the next six even local hours with the Sun at least 12° below the horizon. '
             'Star and Moon positions come from the same local sky model as the rooftop.']
    return "\n\n".join(lines) + "\n"


def compile_views(diary, now):
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError('The render needs an explicit timezone')
    if not isinstance(diary, dict):
        raise ValueError('Expected the saved diary by date')
    slots = weather_tape(diary, now)
    stops = dark_stops(now)
    key = now.astimezone(IST).strftime('%Y%m%d%H')
    outputs = {
        'rewind-control.svg': rewind_control(slots),
        'rewind-control-small.svg': rewind_control(slots, compact=True),
        'night-control.svg': night_control(stops),
        'night-control-small.svg': night_control(stops, compact=True),
    }
    for i, slot in enumerate(slots):
        name = replay_name(slot)
        outputs[name + '.md'] = replay_page(slots, i, key)
        outputs[name + '.svg'] = replay_card(slots, i)
        outputs[name + '-small.svg'] = replay_card(slots, i, compact=True)
    for i, frame in enumerate(stops):
        name = future_name(i)
        outputs[name + '.md'] = future_page(stops, i, key)
        outputs[name + '.svg'] = sky_card(frame)
        outputs[name + '-small.svg'] = sky_card(frame, compact=True)
    return outputs


def main():
    dist = live.DIST
    with (dist / 'state.json').open(encoding='utf-8') as file:
        state = json.load(file)
    if not state.get('diary_days'):
        raise RuntimeError('Diary unavailable; keep the previous published Chronoscope and diary.')
    with (dist / 'diary.json').open(encoding='utf-8') as file:
        diary = json.load(file)
    outputs = compile_views(diary, dt.datetime.fromisoformat(state['generated']))
    dest = dist / 'chronoscope'
    dest.mkdir(exist_ok=True)
    for name, contents in outputs.items():
        (dest / name).write_text(contents, encoding='utf-8')
    print('Chronoscope: 24 archive hours and six calculated sky views, no external requests.')


if __name__ == '__main__':
    main()
