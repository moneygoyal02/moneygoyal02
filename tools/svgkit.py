"""Small helpers for emitting SVG + SMIL/CSS animation markup."""

from pixelfont import cells_to_path, caps_cells, caps_width, display_cells, display_width


def fmt(v):
    """Compact number formatting for attributes."""
    if isinstance(v, float):
        s = f"{v:.3f}".rstrip("0").rstrip(".")
        return s if s not in ("", "-0") else "0"
    return str(v)


def rect(x, y, w, h, fill, extra=""):
    return f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" fill="{fill}"{(" " + extra) if extra else ""}/>'


def caps_text(text, x, y, scale, fill, extra=""):
    """CAPS pixel text placed with its top-left at (x, y), scaled."""
    d = cells_to_path(caps_cells(text))
    return f'<g transform="translate({fmt(x)} {fmt(y)}) scale({fmt(scale)})"{(" " + extra) if extra else ""}><path d="{d}" fill="{fill}"/></g>'


def display_text(text, x, y, scale, fill, extra=""):
    d = cells_to_path(display_cells(text))
    return f'<g transform="translate({fmt(x)} {fmt(y)}) scale({fmt(scale)})"{(" " + extra) if extra else ""}><path d="{d}" fill="{fill}"/></g>'


def bitmap_paths(bitmap, palette, x=0, y=0, scale=1, extra=""):
    """Render an ASCII bitmap (list of strings) using a {char: colour} palette into a <g> of paths."""
    by_colour = {}
    for dy, row in enumerate(bitmap):
        for dx, ch in enumerate(row):
            colour = palette.get(ch)
            if colour:
                by_colour.setdefault(colour, set()).add((dx, dy))
    paths = "".join(f'<path d="{cells_to_path(cells)}" fill="{colour}"/>' for colour, cells in by_colour.items())
    return f'<g transform="translate({fmt(x)} {fmt(y)}) scale({fmt(scale)})"{(" " + extra) if extra else ""}>{paths}</g>'


def animate_discrete(attr, keyframes, dur, begin=None, extra=""):
    """SMIL discrete animation. keyframes = [(time_fraction, value), ...] sorted, first at 0."""
    key_times = ";".join(fmt(t) for t, _ in keyframes)
    values = ";".join(fmt(v) if isinstance(v, (int, float)) else str(v) for _, v in keyframes)
    begin_attr = f' begin="{begin}"' if begin is not None else ""
    return (f'<animate attributeName="{attr}" calcMode="discrete" keyTimes="{key_times}" values="{values}" '
            f'dur="{fmt(dur)}s" repeatCount="indefinite"{begin_attr}{(" " + extra) if extra else ""}/>')


def animate_linear(attr, keyframes, dur, begin=None):
    key_times = ";".join(fmt(t) for t, _ in keyframes)
    values = ";".join(fmt(v) if isinstance(v, (int, float)) else str(v) for _, v in keyframes)
    begin_attr = f' begin="{begin}"' if begin is not None else ""
    return (f'<animate attributeName="{attr}" calcMode="linear" keyTimes="{key_times}" values="{values}" '
            f'dur="{fmt(dur)}s" repeatCount="indefinite"{begin_attr}/>')


def segments_to_keyframes(segments, period):
    """segments: list of (start_s, end_s, value) covering [0, period) in order -> discrete keyframes."""
    frames = []
    for start, end, value in segments:
        frames.append((start / period, value))
    return frames


REDUCED_MOTION = "@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important}}"
