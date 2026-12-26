"""The real night sky over the rooftop: bright stars, constellation lines and the Moon at their true
positions for a given UTC time and place, projected onto the hero. Standard library only.

Projection: the rooftop looks south, east on the left, west on the right. Azimuth AZ_MIN..AZ_MAX maps to x = 0..2172, altitude 0..ALT_MAX
maps to y = HORIZON_Y..0 (a plain cylindrical panorama, good enough for pixel art).
"""

import math
import datetime as dt

from svgkit import rect, caps_text, fmt
from pixelfont import caps_width

AZ_MIN, AZ_MAX = 90.0, 270.0            # degrees: a panorama from east to west, looking south
ALT_MAX = 72.0
HORIZON_Y = 505.0
WIDTH = 2172.0

# name, RA (h, m, s), Dec (deg, min; sign in deg), magnitude, colour, constellation
STARS = [
    ("SIRIUS", (6, 45, 9), (-16, 43), -1.46, "#ffffff", "CMA"),
    ("CANOPUS", (6, 23, 57), (-52, 42), -0.74, "#fff6dd", "CAR"),
    ("ARCTURUS", (14, 15, 40), (19, 11), -0.05, "#ffc48a", "BOO"),
    ("VEGA", (18, 36, 56), (38, 47), 0.03, "#d6e6ff", "LYR"),
    ("CAPELLA", (5, 16, 41), (46, 0), 0.08, "#fff0b8", "AUR"),
    ("RIGEL", (5, 14, 32), (-8, 12), 0.13, "#cfe3ff", "ORI"),
    ("PROCYON", (7, 39, 18), (5, 14), 0.34, "#fff8e8", "CMI"),
    ("BETELGEUSE", (5, 55, 10), (7, 24), 0.42, "#ffb48a", "ORI"),
    ("ALTAIR", (19, 50, 47), (8, 52), 0.77, "#ffffff", "AQL"),
    ("ALDEBARAN", (4, 35, 55), (16, 31), 0.86, "#ffc08a", "TAU"),
    ("ANTARES", (16, 29, 24), (-26, 26), 1.06, "#ff9f7a", "SCO"),
    ("SPICA", (13, 25, 12), (-11, 10), 0.97, "#cfe3ff", "VIR"),
    ("POLLUX", (7, 45, 19), (28, 2), 1.14, "#ffe9b8", "GEM"),
    ("FOMALHAUT", (22, 57, 39), (-29, 37), 1.16, "#ffffff", "PSA"),
    ("DENEB", (20, 41, 26), (45, 17), 1.25, "#eef4ff", "CYG"),
    ("REGULUS", (10, 8, 22), (11, 58), 1.36, "#dfe9ff", "LEO"),
    ("ADHARA", (6, 58, 38), (-28, 58), 1.50, "#dfe9ff", "CMA"),
    ("CASTOR", (7, 34, 36), (31, 53), 1.58, "#ffffff", "GEM"),
    ("SHAULA", (17, 33, 37), (-37, 6), 1.62, "#dfe9ff", "SCO"),
    ("BELLATRIX", (5, 25, 8), (6, 21), 1.64, "#dfe9ff", "ORI"),
    ("ELNATH", (5, 26, 18), (28, 36), 1.65, "#dfe9ff", "TAU"),
    ("ALNILAM", (5, 36, 13), (-1, 12), 1.69, "#dfe9ff", "ORI"),
    ("ALNITAK", (5, 40, 46), (-1, 57), 1.74, "#dfe9ff", "ORI"),
    ("ALIOTH", (12, 54, 2), (55, 58), 1.76, "#ffffff", "UMA"),
    ("DUBHE", (11, 3, 44), (61, 45), 1.79, "#ffe9b8", "UMA"),
    ("MIRFAK", (3, 24, 19), (49, 52), 1.79, "#fff6dd", "PER"),
    ("WEZEN", (7, 8, 23), (-26, 24), 1.83, "#fff6dd", "CMA"),
    ("KAUS AUSTRALIS", (18, 24, 10), (-34, 23), 1.85, "#dfe9ff", "SGR"),
    ("ALKAID", (13, 47, 32), (49, 19), 1.86, "#dfe9ff", "UMA"),
    ("SARGAS", (17, 37, 19), (-43, 0), 1.87, "#fff6dd", "SCO"),
    ("MENKALINAN", (5, 59, 32), (44, 57), 1.90, "#ffffff", "AUR"),
    ("ALHENA", (6, 37, 43), (16, 24), 1.93, "#ffffff", "GEM"),
    ("POLARIS", (2, 31, 49), (89, 16), 1.98, "#fff6dd", "UMI"),
    ("MIRZAM", (6, 22, 42), (-17, 57), 1.98, "#dfe9ff", "CMA"),
    ("ALPHARD", (9, 27, 35), (-8, 40), 1.98, "#ffc48a", "HYA"),
    ("HAMAL", (2, 7, 10), (23, 28), 2.00, "#ffc48a", "ARI"),
    ("DIPHDA", (0, 43, 35), (-18, 0), 2.04, "#ffc48a", "CET"),
    ("NUNKI", (18, 55, 16), (-26, 18), 2.05, "#dfe9ff", "SGR"),
    ("MIRACH", (1, 9, 44), (35, 37), 2.05, "#ffb48a", "AND"),
    ("ALPHERATZ", (0, 8, 23), (29, 5), 2.06, "#dfe9ff", "PEG"),
    ("SAIPH", (5, 47, 45), (-9, 40), 2.07, "#dfe9ff", "ORI"),
    ("RASALHAGUE", (17, 34, 56), (12, 34), 2.07, "#ffffff", "OPH"),
    ("KOCHAB", (14, 50, 42), (74, 9), 2.08, "#ffc48a", "UMI"),
    ("ALGIEBA", (10, 19, 58), (19, 50), 2.08, "#ffe9b8", "LEO"),
    ("ALMACH", (2, 3, 54), (42, 20), 2.10, "#ffe9b8", "AND"),
    ("ALGOL", (3, 8, 10), (40, 57), 2.10, "#dfe9ff", "PER"),
    ("DENEBOLA", (11, 49, 4), (14, 34), 2.14, "#ffffff", "LEO"),
    ("MIZAR", (13, 23, 56), (54, 56), 2.23, "#ffffff", "UMA"),
    ("SADR", (20, 22, 14), (40, 15), 2.23, "#fff6dd", "CYG"),
    ("ALPHECCA", (15, 34, 41), (26, 43), 2.23, "#ffffff", "CRB"),
    ("ELTANIN", (17, 56, 36), (51, 29), 2.23, "#ffc48a", "DRA"),
    ("SCHEDAR", (0, 40, 30), (56, 32), 2.24, "#ffc48a", "CAS"),
    ("MINTAKA", (5, 32, 0), (0, -18), 2.25, "#dfe9ff", "ORI"),
    ("CAPH", (0, 9, 11), (59, 9), 2.28, "#fff6dd", "CAS"),
    ("DSCHUBBA", (16, 0, 20), (-22, 37), 2.29, "#dfe9ff", "SCO"),
    ("MERAK", (11, 1, 50), (56, 23), 2.37, "#ffffff", "UMA"),
    ("ENIF", (21, 44, 11), (9, 53), 2.39, "#ffc48a", "PEG"),
    ("SCHEAT", (23, 3, 46), (28, 5), 2.42, "#ffb48a", "PEG"),
    ("SABIK", (17, 10, 23), (-15, 44), 2.43, "#ffffff", "OPH"),
    ("PHECDA", (11, 53, 50), (53, 42), 2.44, "#ffffff", "UMA"),
    ("ALDERAMIN", (21, 18, 35), (62, 35), 2.45, "#ffffff", "CEP"),
    ("NAVI", (0, 56, 43), (60, 43), 2.47, "#dfe9ff", "CAS"),
    ("GIENAH", (20, 46, 13), (33, 58), 2.48, "#ffe9b8", "CYG"),
    ("MARKAB", (23, 4, 46), (15, 12), 2.49, "#dfe9ff", "PEG"),
    ("MENKAR", (3, 2, 17), (4, 5), 2.53, "#ffb48a", "CET"),
    ("ZOSMA", (11, 14, 6), (20, 31), 2.56, "#ffffff", "LEO"),
    ("ARNEB", (5, 32, 44), (-17, 49), 2.58, "#fff6dd", "LEP"),
    ("ZUBENESCHAMALI", (15, 17, 0), (-9, 23), 2.61, "#dfe9ff", "LIB"),
    ("UNUKALHAI", (15, 44, 16), (6, 26), 2.63, "#ffc48a", "SER"),
    ("SHERATAN", (1, 54, 38), (20, 48), 2.64, "#ffffff", "ARI"),
    ("RUCHBAH", (1, 25, 49), (60, 14), 2.68, "#ffffff", "CAS"),
    ("ZUBENELGENUBI", (14, 50, 53), (-16, 3), 2.75, "#ffffff", "LIB"),
    ("RASTABAN", (17, 30, 26), (52, 18), 2.79, "#ffe9b8", "DRA"),
    ("ALGENIB", (0, 13, 14), (15, 11), 2.83, "#dfe9ff", "PEG"),
    ("DELTA CYG", (19, 44, 58), (45, 8), 2.87, "#dfe9ff", "CYG"),
    ("ALCYONE", (3, 47, 29), (24, 6), 2.87, "#dfe9ff", "TAU"),
    ("GOMEISA", (7, 27, 9), (8, 17), 2.89, "#dfe9ff", "CMI"),
    ("ALBIREO", (19, 30, 43), (27, 58), 3.18, "#ffe9b8", "CYG"),
    ("MEGREZ", (12, 15, 26), (57, 2), 3.31, "#ffffff", "UMA"),
    ("MEISSA", (5, 35, 8), (9, 56), 3.33, "#dfe9ff", "ORI"),
    ("SEGIN", (1, 54, 24), (63, 40), 3.38, "#dfe9ff", "CAS"),
]

LINES = [
    ("ORI", ["BETELGEUSE", "BELLATRIX"]), ("ORI", ["BETELGEUSE", "ALNITAK"]), ("ORI", ["BELLATRIX", "MINTAKA"]),
    ("ORI", ["MINTAKA", "ALNILAM", "ALNITAK"]), ("ORI", ["ALNITAK", "SAIPH"]), ("ORI", ["MINTAKA", "RIGEL"]),
    ("ORI", ["SAIPH", "RIGEL"]), ("ORI", ["BELLATRIX", "MEISSA", "BETELGEUSE"]),
    ("UMA", ["DUBHE", "MERAK", "PHECDA", "MEGREZ", "DUBHE"]), ("UMA", ["MEGREZ", "ALIOTH", "MIZAR", "ALKAID"]),
    ("CAS", ["CAPH", "SCHEDAR", "NAVI", "RUCHBAH", "SEGIN"]),
    ("CYG", ["DENEB", "SADR", "ALBIREO"]), ("CYG", ["GIENAH", "SADR", "DELTA CYG"]),
    ("SCO", ["DSCHUBBA", "ANTARES", "SARGAS", "SHAULA"]),
    ("LEO", ["REGULUS", "ALGIEBA", "ZOSMA", "DENEBOLA", "REGULUS"]),
    ("GEM", ["CASTOR", "POLLUX"]), ("GEM", ["POLLUX", "ALHENA"]),
    ("TAU", ["ALDEBARAN", "ELNATH"]), ("TAU", ["ALDEBARAN", "ALCYONE"]),
    ("CMA", ["SIRIUS", "MIRZAM"]), ("CMA", ["SIRIUS", "ADHARA", "WEZEN"]),
    ("AUR", ["CAPELLA", "MENKALINAN", "ELNATH"]),
    ("PEG", ["MARKAB", "SCHEAT", "ALPHERATZ", "ALGENIB", "MARKAB"]), ("PEG", ["MARKAB", "ENIF"]),
    ("AND", ["ALPHERATZ", "MIRACH", "ALMACH"]),
    ("PER", ["MIRFAK", "ALGOL"]), ("UMI", ["POLARIS", "KOCHAB"]),
    ("SGR", ["KAUS AUSTRALIS", "NUNKI"]), ("LIB", ["ZUBENELGENUBI", "ZUBENESCHAMALI"]),
    ("CMI", ["PROCYON", "GOMEISA"]), ("ARI", ["HAMAL", "SHERATAN"]), ("DRA", ["ELTANIN", "RASTABAN"]),
    ("CET", ["DIPHDA", "MENKAR"]),
]
CONSTELLATION_NAMES = {
    "ORI": "ORION", "UMA": "THE BIG DIPPER", "CAS": "CASSIOPEIA", "CYG": "CYGNUS", "SCO": "SCORPIUS", "LEO": "LEO",
    "GEM": "GEMINI", "TAU": "TAURUS", "CMA": "CANIS MAJOR", "AUR": "AURIGA", "PEG": "PEGASUS", "AND": "ANDROMEDA",
    "PER": "PERSEUS", "SGR": "SAGITTARIUS", "LIB": "LIBRA", "CMI": "CANIS MINOR", "ARI": "ARIES", "DRA": "DRACO",
    "LYR": "LYRA", "AQL": "AQUILA", "BOO": "BOOTES", "VIR": "VIRGO", "UMI": "URSA MINOR", "CET": "CETUS",
}


# ------------------------------------------------------------------ astronomy
def julian_date(when_utc):
    y, m = when_utc.year, when_utc.month
    d = when_utc.day + (when_utc.hour + when_utc.minute / 60 + when_utc.second / 3600) / 24
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + a // 4
    return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + b - 1524.5


def gmst_deg(jd):
    t = (jd - 2451545.0) / 36525
    g = 280.46061837 + 360.98564736629 * (jd - 2451545.0) + 0.000387933 * t * t - t * t * t / 38710000
    return g % 360


def alt_az(ra_deg, dec_deg, jd, lat, lon):
    lst = (gmst_deg(jd) + lon) % 360
    ha = math.radians((lst - ra_deg) % 360)
    dec, phi = math.radians(dec_deg), math.radians(lat)
    sin_alt = math.sin(dec) * math.sin(phi) + math.cos(dec) * math.cos(phi) * math.cos(ha)
    alt = math.degrees(math.asin(max(-1, min(1, sin_alt))))
    y = -math.sin(ha) * math.cos(dec)
    x = math.sin(dec) * math.cos(phi) - math.cos(dec) * math.sin(phi) * math.cos(ha)
    az = (math.degrees(math.atan2(y, x)) + 360) % 360      # 0 N, 90 E, 180 S, 270 W
    return alt, az


def star_radec(star):
    (h, m, s), (dd, dm) = star[1], star[2]
    ra = 15 * (h + m / 60 + s / 3600)
    sign = -1 if (dd < 0 or (dd == 0 and dm < 0)) else 1
    dec = sign * (abs(dd) + abs(dm) / 60)
    return ra, dec


def moon_radec(jd):
    """Low-precision lunar position (Meeus, main terms; ~1 deg), returns RA/Dec in degrees."""
    t = (jd - 2451545.0) / 36525
    rad = math.radians
    lp = 218.3164477 + 481267.88123421 * t
    d = 297.8501921 + 445267.1114034 * t
    m = 357.5291092 + 35999.0502909 * t
    mp = 134.9633964 + 477198.8675055 * t
    f = 93.2720950 + 483202.0175233 * t
    lon = (lp + 6.288774 * math.sin(rad(mp)) + 1.274027 * math.sin(rad(2 * d - mp)) + 0.658314 * math.sin(rad(2 * d))
           + 0.213618 * math.sin(rad(2 * mp)) - 0.185116 * math.sin(rad(m)) - 0.114332 * math.sin(rad(2 * f))
           + 0.058793 * math.sin(rad(2 * d - 2 * mp)) + 0.057066 * math.sin(rad(2 * d - m - mp)) + 0.053322 * math.sin(rad(2 * d + mp))
           + 0.045758 * math.sin(rad(2 * d - m)) - 0.040923 * math.sin(rad(m - mp)) - 0.034720 * math.sin(rad(d))
           - 0.030383 * math.sin(rad(m + mp)))
    lat = (5.128122 * math.sin(rad(f)) + 0.280602 * math.sin(rad(mp + f)) + 0.277693 * math.sin(rad(mp - f))
           + 0.173237 * math.sin(rad(2 * d - f)) + 0.055413 * math.sin(rad(2 * d - mp + f)) + 0.046271 * math.sin(rad(2 * d - mp - f))
           + 0.032573 * math.sin(rad(2 * d + f)) + 0.017198 * math.sin(rad(2 * mp + f)))
    eps = rad(23.4392911 - 0.0130042 * t)
    lon_r, lat_r = rad(lon % 360), rad(lat)
    ra = math.degrees(math.atan2(math.sin(lon_r) * math.cos(eps) - math.tan(lat_r) * math.sin(eps), math.cos(lon_r))) % 360
    dec = math.degrees(math.asin(math.sin(lat_r) * math.cos(eps) + math.cos(lat_r) * math.sin(eps) * math.sin(lon_r)))
    return ra, dec


def project(alt, az):
    if az > 180 + 180:
        az -= 360
    x = (az - AZ_MIN) / (AZ_MAX - AZ_MIN) * WIDTH
    y = HORIZON_Y - alt / ALT_MAX * HORIZON_Y
    return x, y


def visible_sky(when_utc, lat, lon):
    jd = julian_date(when_utc)
    out = {}
    for star in STARS:
        ra, dec = star_radec(star)
        alt, az = alt_az(ra, dec, jd, lat, lon)
        if alt < 2 or not (AZ_MIN - 3 <= az <= AZ_MAX + 3):
            continue
        x, y = project(alt, az)
        out[star[0]] = {"x": x, "y": y, "mag": star[3], "colour": star[4], "con": star[5], "alt": alt, "az": az}
    ra, dec = moon_radec(jd)
    alt, az = alt_az(ra, dec, jd, lat, lon)
    moon = None
    if alt > 2 and AZ_MIN - 2 <= az <= AZ_MAX + 2:
        x, y = project(alt, az)
        moon = {"x": x, "y": y, "alt": alt, "az": az}
    return out, moon


# ------------------------------------------------------------------ rendering
SPARK = "M3 0h1v2h1v1h2v1H5v1H4v2H3V5H2V4H0V3h2V2h1Z"

KEEP_OUT = [  # boxes where labels must not go (name block, planet, astronaut/building)
    (100, 150, 1150, 450), (1260, 10, 1590, 320), (1540, 160, 2172, 724),
]


def _in_keep_out(x, y):
    return any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in KEEP_OUT)


def layer_sky(when_utc, lat, lon, phase="evening", weather="clear", moon_phase=0.5, rng=None):
    import random
    rng = rng or random.Random(11)
    if phase == "day":
        return "", {"stars": 0, "constellations": []}
    stars, moon = visible_sky(when_utc, lat, lon)
    limit = 1.3 if phase in ("dawn", "dusk") else 3.5
    dim = weather in ("overcast", "fog", "rain", "heavy_rain", "thunder", "snow")
    out = ['<g id="realsky" style="opacity:%s">' % ("0.35" if dim else "1")]
    # constellation lines (both ends visible)
    drawn_cons = set()
    for con, chain in LINES:
        pts = [stars[n] for n in chain if n in stars and stars[n]["mag"] <= limit + 1]
        if len(pts) < 2 or len(pts) < len(chain):
            continue
        d = "M" + " L".join(f"{fmt(round(p['x'], 1))} {fmt(round(p['y'], 1))}" for p in pts)
        out.append(f'<path d="{d}" fill="none" stroke="#b7c6f5" stroke-opacity=".5" stroke-width="2.4" stroke-dasharray="7 5"/>')
        drawn_cons.add(con)
    # stars
    count = 0
    labels = []
    for name, s in sorted(stars.items(), key=lambda kv: kv[1]["mag"]):
        if s["mag"] > limit:
            continue
        count += 1
        x, y = round(s["x"], 1), round(s["y"], 1)
        delay = -rng.uniform(0, 4)
        dur = rng.uniform(2.8, 5.5)
        if s["mag"] < 0.6:
            scale = 3.6
            out.append(f'<g transform="translate({fmt(x - 3.5 * scale)} {fmt(y - 3.5 * scale)}) scale({scale})" class="rs" '
                       f'style="animation-delay:{delay:.2f}s;animation-duration:{dur:.2f}s"><path d="{SPARK}" fill="{s["colour"]}"/></g>')
        elif s["mag"] < 1.6:
            scale = 2.6
            out.append(f'<g transform="translate({fmt(x - 3.5 * scale)} {fmt(y - 3.5 * scale)}) scale({scale})" class="rs" '
                       f'style="animation-delay:{delay:.2f}s;animation-duration:{dur:.2f}s"><path d="{SPARK}" fill="{s["colour"]}"/></g>')
        elif s["mag"] < 2.5:
            out.append(f'<rect x="{fmt(x - 3)}" y="{fmt(y - 3)}" width="6" height="6" fill="{s["colour"]}" class="rs" '
                       f'style="animation-delay:{delay:.2f}s;animation-duration:{dur:.2f}s"/>')
        else:
            out.append(rect(x - 2, y - 2, 4, 4, s["colour"], 'opacity=".75"'))
        if s["mag"] <= 1.3 and not _in_keep_out(x, y) and len(labels) < 8:
            labels.append((name, x, y))
    for name, x, y in labels:
        lw = caps_width(name) * 1.9
        lx = x + 14
        if lx + lw > WIDTH - 10:
            lx = x - 14 - lw
        if lx < 10 or y < 16:
            continue
        out.append(caps_text(name, lx, y - 6, 1.9, "#c3cff7", 'opacity=".85"'))
    # constellation names near their centroid
    for con in drawn_cons:
        pts = [s for s in stars.values() if s["con"] == con]
        cx = sum(p["x"] for p in pts) / len(pts)
        cy = min(p["y"] for p in pts) - 26
        label = CONSTELLATION_NAMES.get(con, con)
        lx = cx - caps_width(label) * 1.7 / 2
        if not _in_keep_out(cx, cy) and 10 < lx < WIDTH - caps_width(label) * 1.7 - 10 and cy > 8:
            out.append(caps_text(label, lx, cy, 1.7, "#9fb0e8", 'opacity=".75"'))
    # the real Moon with its phase
    if moon is not None:
        r = 18
        illum = (1 - math.cos(2 * math.pi * moon_phase)) / 2
        offset = 2 * r * illum
        direction = -1 if moon_phase <= 0.5 else 1
        mx, my = round(moon["x"], 1), round(moon["y"], 1)
        out.append(f'<g transform="translate({fmt(mx)} {fmt(my)})"><circle r="{r + 9}" fill="#e9f3ff" fill-opacity=".08"/>'
                   f'<circle r="{r}" fill="#e9f3ff"/><circle cx="4" cy="-4" r="3" fill="#ffffff"/><circle cx="-5" cy="3" r="2.5" fill="#c9d4f5"/>'
                   f'<circle cx="{fmt(direction * offset)}" r="{r + 0.5}" fill="#0b1238" fill-opacity=".95"/></g>')
        if not _in_keep_out(mx, my):
            out.append(caps_text("MOON", mx + r + 10, my - 6, 1.9, "#c3cff7", 'opacity=".85"'))
    out.append("</g>")
    info = {"stars": count, "constellations": sorted(CONSTELLATION_NAMES.get(c, c) for c in drawn_cons),
            "moon_up": moon is not None, "labels": [l[0] for l in labels]}
    return "".join(out), info
