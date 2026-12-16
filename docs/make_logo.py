#!/usr/bin/env python3
"""Generates images/logo.svg: the SimSiPM wordmark with an SiPM pulse (main peak plus afterpulses).

    pip install numpy fonttools font-manrope
    python docs/make_logo.py [output.svg]

* The text is converted to outlines, so the logo does not depend on any installed font (GitHub shows
  SVG images without web fonts). The font is Manrope (SIL Open Font License).
* The pulse is a filled shape of variable width, like a line drawn with a flexible fountain pen: thin
  at both ends, thin on the up strokes and thick on the down strokes. It has electronic noise, a sharp
  rise, a fast decay with a small slow component, and afterpulses.
* The pulse passes behind "Sim" and in front of "SiPM": it is drawn twice, clipped at the border
  between the two words.
* The colours follow prefers-color-scheme (light and dark pages).
"""
import sys
from pathlib import Path

import font_manrope
import numpy as np
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
FONT_DIR = Path(font_manrope.__file__).parent / "files"

SIZE = 200.0                    # font size (px of the SVG user space)
TRACKING = -4.0                 # letter spacing
MARGIN = 60.0                   # space around the wordmark
SIM_WEIGHT, SIPM_WEIGHT = "Medium", "Bold"

PEAK = 1.95                     # height of the main peak, in cap heights
PULSE_BELOW = 0.12              # pulse baseline below the text baseline, in cap heights
WIDTH = 12.5                    # maximum width of the pen stroke
NOISE = 1.5                     # standard deviation of the electronic noise (px)
SEED = 11


# ---------------------------------------------------------------------------------------------
# text as outlines
# ---------------------------------------------------------------------------------------------
def text_path(weight, text, x, baseline, size=SIZE, tracking=TRACKING):
    """SVG path data of `text` (outlines) starting at x on the given baseline; returns (d, end_x, cap_height)."""
    font = TTFont(FONT_DIR / f"Manrope-{weight}.ttf")
    scale = size / font["head"].unitsPerEm
    cmap, glyphs, hmtx = font.getBestCmap(), font.getGlyphSet(), font["hmtx"]
    pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    for ch in text:
        name = cmap[ord(ch)]
        glyphs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, x, baseline)))
        x += hmtx[name][0] * scale + tracking
    return pen.getCommands(), x - tracking, font["OS/2"].sCapHeight * scale


# ---------------------------------------------------------------------------------------------
# the pulse
# ---------------------------------------------------------------------------------------------
TAU_RISE, TAU_FAST, TAU_SLOW, SLOW_FRACTION = 2.0, 20.0, 100.0, 0.2   # px: sharp rise, fast decay, slow tail


def _shape(t):
    return (1 - SLOW_FRACTION) * np.exp(-t / TAU_FAST) + SLOW_FRACTION * np.exp(-t / TAU_SLOW) - np.exp(-t / TAU_RISE)


PULSE_MAX = _shape(np.linspace(0, 200, 20001)).max()


def pulse(t):
    """Unit-height SiPM pulse starting at t = 0: sharp rise, fast decay and a small slow component."""
    t = np.asarray(t, dtype=float)
    return np.where(t > 0, _shape(np.maximum(t, 0)), 0.0) / PULSE_MAX


def centre_line(x_start, x_end, y0, x_peak, height):
    """Points of the pulse train with noise: baseline y0, main peak at x_peak and afterpulses after it."""
    # (position relative to the main peak in px, amplitude relative to the main peak)
    events = [(0.0, 1.0), (200.0, 0.40), (360.0, 0.25), (400.0, 0.10)]
    x = np.arange(x_start, x_end, 0.25)
    v = sum(a * pulse(x - (x_peak + dt)) for dt, a in events)
    rng = np.random.default_rng(SEED)
    sigma = 4.0 / 0.25                              # noise correlation length: 4 px, in samples
    kernel = np.exp(-0.5 * (np.arange(-4 * sigma, 4 * sigma + 1) / sigma) ** 2)
    noise = np.convolve(rng.normal(size=x.size + kernel.size), kernel, mode="same")[: x.size]
    noise *= NOISE / noise.std()
    return x, y0 - height * v + noise


def smooth(a, n):
    k = np.ones(2 * n + 1) / (2 * n + 1)
    return np.convolve(np.pad(a, n, mode="edge"), k, mode="valid")


def pen_outline(x, y, step=0.8):
    """Closed outline (two sides of the stroke) of a line drawn with a flexible pen: thin at both
    ends, thin when the line goes up, thick when it goes down."""
    s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
    t = np.arange(0, s[-1], step)
    px, py = np.interp(t, s, x), np.interp(t, s, y)
    gx, gy = np.gradient(px), np.gradient(py)
    norm = np.hypot(gx, gy)
    tx, ty = gx / norm, gy / norm                   # tangent (y points down)
    nx, ny = -ty, tx

    u = t / t[-1]
    ease = lambda a: np.clip(a, 0, 1) ** 2 * (3 - 2 * np.clip(a, 0, 1))
    taper = np.maximum(ease(u / 0.10) * ease((1 - u) / 0.16), 0.03)
    down = smooth(np.clip(ty, 0, 1), 6)             # 1 when the pen moves down
    w = WIDTH * taper * (0.40 + 0.60 * down)
    w = smooth(w, 3)

    left = np.stack([px + nx * w / 2, py + ny * w / 2], axis=1)
    right = np.stack([px - nx * w / 2, py - ny * w / 2], axis=1)
    return left, right


def rdp(points, eps):
    """Ramer-Douglas-Peucker simplification of a polyline (iterative)."""
    keep = np.zeros(len(points), dtype=bool)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1:
            continue
        p, q = points[a], points[b]
        d = q - p
        norm = np.hypot(*d) or 1.0
        dist = np.abs(d[0] * (points[a + 1:b, 1] - p[1]) - d[1] * (points[a + 1:b, 0] - p[0])) / norm
        i = int(dist.argmax())
        if dist[i] > eps:
            keep[a + 1 + i] = True
            stack += [(a, a + 1 + i), (a + 1 + i, b)]
    return points[keep]


def pulse_path(x_start, x_end, y0, x_peak, height):
    x, y = centre_line(x_start, x_end, y0, x_peak, height)
    left, right = pen_outline(x, y)
    outline = np.concatenate([rdp(left, 0.06), rdp(right, 0.06)[::-1]])
    return "M" + " L".join(f"{a:.1f} {b:.1f}" for a, b in outline) + " Z"


# ---------------------------------------------------------------------------------------------
def main(out):
    x0 = MARGIN
    _, sim_end, cap = text_path(SIM_WEIGHT, "Sim", x0, 0)
    gap = 22.0
    sipm_x = sim_end + gap
    _, sipm_end, _ = text_path(SIPM_WEIGHT, "SiPM", sipm_x, 0)
    split = sim_end + gap / 2                       # the pulse changes layer here

    peak_h = PEAK * cap
    below = PULSE_BELOW * cap                       # the pulse baseline is a little below the text baseline
    top = MARGIN * 0.55
    y0 = top + peak_h                               # baseline of the pulse
    baseline = y0 - below                           # baseline of the text
    height = y0 + MARGIN * 0.6
    width = sipm_end + MARGIN

    sim_d, _, _ = text_path(SIM_WEIGHT, "Sim", x0, baseline)
    sipm_d, _, _ = text_path(SIPM_WEIGHT, "SiPM", sipm_x, baseline)
    _, si_end, _ = text_path(SIM_WEIGHT, "Si", x0, 0)
    m_start = si_end + TRACKING
    x_peak = m_start + 0.30 * (sim_end - m_start)   # the rise is behind the "m"
    pulse_d = pulse_path(8.0, width - 8.0, y0, x_peak, peak_h)

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.0f} {height:.0f}" width="{width:.0f}" height="{height:.0f}" role="img" aria-labelledby="t">
  <title id="t">SimSiPM</title>
  <style>
    .sim {{ fill: #64748b; }}
    .sipm {{ fill: #0f172a; }}
    .pulse {{ fill: #e11d2e; }}
    @media (prefers-color-scheme: dark) {{
      .sim {{ fill: #94a3b8; }}
      .sipm {{ fill: #f1f5f9; }}
      .pulse {{ fill: #ff4757; }}
    }}
  </style>
  <defs>
    <clipPath id="behind"><rect x="0" y="0" width="{split:.1f}" height="{height:.0f}"/></clipPath>
    <clipPath id="front"><rect x="{split:.1f}" y="0" width="{width - split:.1f}" height="{height:.0f}"/></clipPath>
    <path id="pulse" d="{pulse_d}"/>
  </defs>
  <!-- the pulse goes behind "Sim" and in front of "SiPM" -->
  <use href="#pulse" class="pulse" clip-path="url(#behind)"/>
  <path class="sim" d="{sim_d}"/>
  <path class="sipm" d="{sipm_d}"/>
  <use href="#pulse" class="pulse" clip-path="url(#front)"/>
</svg>
"""
    Path(out).write_text(svg, encoding="utf-8")
    print(f"wrote {out}: {width:.0f} x {height:.0f}, {len(svg) / 1024:.1f} kB")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ROOT / "images" / "logo.svg")
