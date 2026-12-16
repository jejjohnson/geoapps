"""Render the GeoApps assets: the icon and the two logos.

Every output is a plain SVG written next to this file, and the icon also to
``web/packages/shell/public/favicon.svg``. The icon shares the tile
of GeoStack and its siblings (a 120-unit rounded square, r = 26) in a
lime-to-emerald gradient, beside GeoStack's blue-to-teal, GeoKnowledge's
violet-to-teal and GeoBench's amber-to-rose. Its glyph is an app window over a
map, with a pin on the contours: the apps are views over one map of events.

The logos come in a light and a dark variant for GitHub's ``<picture>`` /
``prefers-color-scheme`` switch.

Run from the repo root (any Python 3.12+, no dependencies)::

    python docs/assets/render.py
"""

from __future__ import annotations

import math
from pathlib import Path

OUT = Path(__file__).resolve().parent
# the web app serves the same icon as its favicon
WEB = OUT.parents[1] / "web" / "packages" / "shell" / "public" / "favicon.svg"

SANS = "ui-sans-serif, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"

# Lime to emerald: GeoApps' own hue, beside the stack's blue, violet and amber.
C1, C2 = "#84CC16", "#047857"
INK = "#064E3B"
ACCENT = {"light": "#047857", "dark": "#86EFAC"}
TEXT = {"light": "#1F2937", "dark": "#E5E7EB"}
W = "#FFFFFF"


def glyph_pin(cx: float, cy: float, r: float) -> str:
    """A map pin: a circle of radius r at (cx, cy) drawn down to a tip at cy + 2.3 r."""
    tip = cy + 2.3 * r
    a = math.asin(r / (tip - cy))
    x1, y1 = cx - r * math.cos(a), cy + r * math.sin(a)
    x2 = cx + r * math.cos(a)
    d = f"M{cx:.1f} {tip:.1f} L{x1:.1f} {y1:.1f} A{r} {r} 0 1 1 {x2:.1f} {y1:.1f} Z"
    return f'<path d="{d}" fill="{C2}"/><circle cx="{cx}" cy="{cy}" r="{r * 0.42:.1f}" fill="{W}"/>'


def glyph_window() -> str:
    """An app window: a title bar with three dots, a map of contours, a pin on them."""
    frame = (
        f'<rect x="18" y="26" width="92" height="76" rx="10" fill="{W}" fill-opacity="0.95"/>'
        f'<rect x="18" y="26" width="92" height="16" rx="10" fill="{INK}" fill-opacity="0.85"/>'
        f'<rect x="18" y="34" width="92" height="8" fill="{INK}" fill-opacity="0.85"/>'
    )
    dots = "".join(f'<circle cx="{x}" cy="34" r="3" fill="{W}"/>' for x in (28, 37, 46))
    contours = "".join(
        f'<ellipse cx="70" cy="78" rx="{r}" ry="{r * 0.55:.1f}" fill="none"'
        f' stroke="{C2}" stroke-width="2.5" stroke-opacity="{op}"/>'
        for r, op in ((34, 0.35), (24, 0.5), (14, 0.7))
    )
    return frame + dots + contours + glyph_pin(58, 56, 9)


def tile(gid: str, x: float = 0, y: float = 0, size: float = 128) -> str:
    """The gradient tile with the window glyph, at (x, y), ``size`` wide."""
    s = size / 128
    return (
        f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{C1}"/><stop offset="1" stop-color="{C2}"/>'
        "</linearGradient></defs>"
        f'<g transform="translate({x} {y}) scale({s:g})">'
        f'<rect x="4" y="4" width="120" height="120" rx="26" fill="url(#{gid})"/>'
        f"{glyph_window()}</g>"
    )


def svg(width: int, height: int, label: str, body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"'
        f' viewBox="0 0 {width} {height}" role="img" aria-label="{label}">\n'
        f"<title>{label}</title>\n{body}\n</svg>\n"
    )


def write_icon() -> None:
    icon = svg(128, 128, "GeoApps", tile("ic"))
    (OUT / "icon.svg").write_text(icon)
    WEB.write_text(icon)


def write_logos() -> None:
    for mode in ("light", "dark"):
        body = tile(f"logo-{mode}", x=6, y=6) + (
            f'<text x="154" y="92" font-family="{SANS}" font-size="72"'
            f' font-weight="700" letter-spacing="-1.5" fill="{TEXT[mode]}">'
            f'Geo<tspan fill="{ACCENT[mode]}">Apps</tspan></text>'
        )
        (OUT / f"logo-{mode}.svg").write_text(svg(560, 140, "GeoApps", body))


if __name__ == "__main__":
    write_icon()
    write_logos()
