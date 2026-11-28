"""Trace the supplied Polaris logo (JPEG with a painted checkerboard) into clean SVGs.

Run from the repo root (source: docs/brand-source/polaris-logo-source.jpeg, supplied by @gabi200):
  uv run --with potracer --with numpy --with pillow python ui/tools/trace_logo.py \
      docs/brand-source/polaris-logo-source.jpeg ui/public/brand
Then regenerate the paper/reverse lockups (see DESIGN.md › Brand).
"""
import sys
from pathlib import Path

import numpy as np
import potrace
from PIL import Image

SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
NAVY, MAGENTA = "#12324A", "#B0257D"  # the console's own tokens (DESIGN.md)

im = np.asarray(Image.open(SRC).convert("RGB")).astype(int)
r, g, b = im[..., 0], im[..., 1], im[..., 2]
mx, mn = im.max(-1), im.min(-1)
magenta = (r - g > 45) & (r > 100) & (b > 50)
navy = (mx < 125) & ~magenta & ((mx - mn) < 60)   # dark and unsaturated; checkerboard is light

H, W = navy.shape
ys, xs = np.nonzero(navy | magenta)
x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
# Mark vs wordmark: the widest empty column band between them.
cols = (navy | magenta)[y0:y1 + 1].any(0)
gaps, run = [], None
for x in range(x0, x1 + 1):
    if not cols[x] and run is None:
        run = x
    if cols[x] and run is not None:
        gaps.append((x - run, run, x))
        run = None
_, gap_l, gap_r = max(gaps)


def trace(mask: np.ndarray) -> str:
    bmp = potrace.Bitmap(~mask)  # potracer, boolean input: False = ink (verified on a test shape)
    plist = bmp.trace(turdsize=40, alphamax=1.0, opticurve=True, opttolerance=0.3)
    parts = []
    for curve in plist:
        s = curve.start_point
        d = [f"M{s.x:.1f} {s.y:.1f}"]
        for seg in curve.segments:
            if seg.is_corner:
                d.append(f"L{seg.c.x:.1f} {seg.c.y:.1f}L{seg.end_point.x:.1f} {seg.end_point.y:.1f}")
            else:
                d.append(f"C{seg.c1.x:.1f} {seg.c1.y:.1f} {seg.c2.x:.1f} {seg.c2.y:.1f} "
                         f"{seg.end_point.x:.1f} {seg.end_point.y:.1f}")
        parts.append("".join(d) + "Z")
    return "".join(parts)


def svg(x_from: int, x_to: int, name: str, pad: int = 20, square: bool = False, use_current=False):
    sub_n = navy[:, x_from:x_to + 1]
    sub_m = magenta[:, x_from:x_to + 1]
    yy, xx = np.nonzero(sub_n | sub_m)
    bx0, bx1, by0, by1 = xx.min() - pad, xx.max() + pad, yy.min() - pad, yy.max() + pad
    w, h = bx1 - bx0, by1 - by0
    if square:
        s = max(w, h)
        bx0 -= (s - w) // 2
        by0 -= (s - h) // 2
        w = h = s
    shift = f"translate({x_from + bx0 * 0 - 0:.0f} 0)"
    dn = trace(navy[by0:by0 + h, x_from + bx0:x_from + bx0 + w])
    dm = trace(magenta[by0:by0 + h, x_from + bx0:x_from + bx0 + w])
    ink = "currentColor" if use_current else NAVY
    (OUT / name).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="Polaris">\n'
        f'  <title>Polaris</title>\n'
        f'  <path fill="{ink}" fill-rule="evenodd" d="{dn}"/>\n'
        + (f'  <path fill="{MAGENTA}" fill-rule="evenodd" d="{dm}"/>\n' if dm else "")
        + "</svg>\n")
    return w, h


print("bbox", x0, y0, x1, y1, "split", gap_l, gap_r)
print("lockup", svg(x0, x1, "polaris-lockup.svg", pad=24))
print("mark", svg(x0, gap_l, "polaris-mark.svg", pad=12, square=True, use_current=True))
print("wordmark", svg(gap_r, x1, "polaris-wordmark.svg", pad=8, use_current=True))
