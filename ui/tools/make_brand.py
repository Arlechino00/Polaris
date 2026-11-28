"""Generate the Polaris brand SVGs: mark, favicon, and lockups with outlined wordmark.

Run from the repo root: uv run --with fonttools --with brotli python ui/tools/make_brand.py ui
(needs `npm install` first: the wordmark is outlined from the shipped Barlow Condensed 700 font)
"""
import math
import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

UI = Path(sys.argv[1])
OUT = UI / "public" / "brand"
OUT.mkdir(parents=True, exist_ok=True)
INK, PAPER = "#12324A", "#F3F6F5"

# ---------------------------------------------------------------- mark geometry (40 x 40)
ox, oy = 4.5, 34.5          # observer on the horizon
ang = math.radians(48)      # altitude of the pole star
R = 15                      # sextant arc radius
SIGHT = 27.0


def pt(r, a):
    return ox + r * math.cos(a), oy - r * math.sin(a)


def star(cx, cy, n, e, k):
    p = (f"M{cx:.2f} {cy - n:.2f}L{cx + k:.2f} {cy - k:.2f}L{cx + e:.2f} {cy:.2f}L{cx + k:.2f} {cy + k:.2f}"
         f"L{cx:.2f} {cy + e:.2f}L{cx - k:.2f} {cy + k:.2f}L{cx - e:.2f} {cy:.2f}L{cx - k:.2f} {cy - k:.2f}Z")
    shade = (f"M{cx:.2f} {cy - n:.2f}V{cy:.2f}L{cx - k:.2f} {cy - k:.2f}Z "
             f"M{cx + e:.2f} {cy:.2f}H{cx:.2f}L{cx + k:.2f} {cy - k:.2f}Z "
             f"M{cx:.2f} {cy + e:.2f}V{cy:.2f}L{cx + k:.2f} {cy + k:.2f}Z "
             f"M{cx - e:.2f} {cy:.2f}H{cx:.2f}L{cx - k:.2f} {cy + k:.2f}Z")
    return p, shade


sx, sy = pt(SIGHT, ang)
sx, sy = sx + 0.5, sy + 0.3
ax, ay = pt(R, 0)
bx, by = pt(R, ang)
ticks = []
for i in range(1, 6):
    a = ang * i / 6
    x1, y1 = pt(R, a)
    x2, y2 = pt(R + (2.8 if i == 3 else 1.7), a)
    ticks.append(f"M{x1:.2f} {y1:.2f}L{x2:.2f} {y2:.2f}")
gx, gy = pt(SIGHT - 8.2, ang)
sp, ss = star(sx, sy, 9.2, 5.4, 1.7)


def mark_group(color: str, paper: str) -> str:
    return f'''<g fill="none" stroke="{color}" stroke-linecap="round" stroke-width="1.6">
    <path d="M{ox:.2f} {oy:.2f}H37"/>
    <path d="M{ox:.2f} {oy:.2f}L{gx:.2f} {gy:.2f}"/>
    <path d="M{ax:.2f} {ay:.2f}A{R} {R} 0 0 0 {bx:.2f} {by:.2f}"/>
    <path d="{' '.join(ticks)}" stroke-width="1.2"/>
  </g>
  <path d="{sp}" fill="{paper}" stroke="{color}" stroke-width="1.2" stroke-linejoin="round"/>
  <path d="{ss}" fill="{color}"/>'''


NOTE = ("<!-- Polaris: taking the pole star's altitude. A horizon line, a sight line up to the north star\n"
        "     and a graduated sextant arc between them: a measured margin with its own scale.\n"
        "     Navy chart ink only; magenta and the status colours are reserved in the console (DESIGN.md). -->")

(OUT / "polaris-mark.svg").write_text(
    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40" role="img" aria-label="Polaris">\n'
    f'  <title>Polaris</title>\n  {NOTE}\n  {mark_group("currentColor", "#fff")}\n</svg>\n')

# ---------------------------------------------------------------- favicon (bold, 16-32 px)
fsx, fsy = pt(26, ang)
fsx += 0.6
hx, hy = pt(18.5, ang)
fp, _ = star(fsx, fsy, 9.5, 5.6, 2.0)
(UI / "public" / "favicon.svg").write_text(
    f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40"><!-- Polaris, simplified for 16-32 px -->
  <rect width="40" height="40" rx="7" fill="{PAPER}"/>
  <g fill="none" stroke="{INK}" stroke-linecap="round" stroke-width="3">
    <path d="M{ox:.2f} {oy:.2f}H36"/><path d="M{ox:.2f} {oy:.2f}L{hx:.2f} {hy:.2f}"/>
    <path d="M{ox + 13:.2f} {oy:.2f}A13 13 0 0 0 {pt(13, ang)[0]:.2f} {pt(13, ang)[1]:.2f}"/>
  </g>
  <path d="{fp}" fill="{INK}"/>
</svg>
''')

# ---------------------------------------------------------------- outlined wordmark
font = TTFont(str(UI / "node_modules/@fontsource/barlow-condensed/files/barlow-condensed-latin-700-normal.woff2"))
gs, cmap = font.getGlyphSet(), font.getBestCmap()
upm = font["head"].unitsPerEm
cap = font["OS/2"].sCapHeight or 700


def wordmark(text: str, cap_px: float, tracking_em: float):
    """Outlined text: returns (path d, width) with the cap height = cap_px, baseline at y=cap_px."""
    s = cap_px / cap
    x, parts = 0.0, []
    for i, ch in enumerate(text):
        g = cmap[ord(ch)]
        pen = SVGPathPen(gs)
        gs[g].draw(TransformPen(pen, (s, 0, 0, -s, x, cap_px)))
        parts.append(pen.getCommands())
        x += gs[g].width * s + (tracking_em * upm * s if i < len(text) - 1 else 0)
    return " ".join(parts), x


def lockup(name: str, color: str, paper: str, bg: str | None):
    mark = 40.0
    word_cap = 17.0
    d, ww = wordmark("POLARIS", word_cap, 0.12)
    gap = 11.0
    W, H = mark + gap + ww + 6, mark
    ty = (H - word_cap) / 2 + 2.0  # optically centred on the horizon/star mass
    rect = f'<rect width="{W:.1f}" height="{H:.1f}" fill="{bg}"/>' if bg else ""
    (OUT / name).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.1f} {H:.1f}" role="img" aria-label="Polaris">\n'
        f'  <title>Polaris</title>\n  {NOTE}\n  {rect}\n  {mark_group(color, paper)}\n'
        f'  <path transform="translate({mark + gap:.1f} {ty:.2f})" d="{d}" fill="{color}"/>\n</svg>\n')


lockup("polaris-lockup.svg", INK, "#fff", None)           # on light grounds
lockup("polaris-lockup-paper.svg", INK, "#fff", PAPER)    # with chart-paper ground, for slides/docs
lockup("polaris-lockup-reverse.svg", "#fff", INK, None)   # white on navy (e.g. a title slide)
print("ok", sorted(p.name for p in OUT.iterdir()))
