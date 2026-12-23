#!/usr/bin/env python3
"""make_icons.py — draws the ARC Field Scanner Studio app icon (PWA + desktop) with Pillow.
Writes docs/app/icons/icon-192.png, icon-512.png, icon-maskable-512.png, docs/app/icons/mark.svg
and app/build/icon.png.

The mark is the scanner's own side profile, simplified: the white loop (the arc that gives ARC its
name; ARC is not an acronym), the blue head panel and handle, and a cyan line inside the arc, on
graphite. Only the four print colours. No crosshair, ring gaps or centre dot: it must not read as
a gun sight."""
import pathlib

from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parent.parent
WHITE, OCEAN, CYAN, GRAPHITE = "#F2F4F5", "#0B3D91", "#3FD0FF", "#2B2F33"

# One 32-unit drawing shared by the SVG and the PNGs (x right, y down).
ARC_C, ARC_R, ARC_W = (16.0, 16.0), 9.5, 4.6          # white loop: left half-circle
LINE_R, LINE_W = 6.4, 1.1                              # cyan line inside the loop
RECTS = [  # (x, y, w, h, corner radius, colour), drawn after the arcs
    (14.0, 3.6, 15.0, 8.4, 3.5, WHITE),   # head
    (18.0, 5.2, 9.5, 5.2, 2.0, OCEAN),    # head panel (the touchscreen side)
    (22.0, 12.0, 4.5, 11.4, 1.2, OCEAN),  # handle
    (14.0, 23.2, 13.5, 4.6, 2.3, WHITE),  # bar that closes the loop
]


def svg() -> str:
    cx, cy = ARC_C
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">',
             f'<rect width="32" height="32" rx="7" fill="{GRAPHITE}"/>',
             f'<path d="M{cx:g} {cy - ARC_R:g}A{ARC_R:g} {ARC_R:g} 0 0 0 {cx:g} {cy + ARC_R:g}" fill="none" '
             f'stroke="{WHITE}" stroke-width="{ARC_W:g}"/>',
             f'<path d="M{cx:g} {cy - LINE_R:g}A{LINE_R:g} {LINE_R:g} 0 0 0 {cx:g} {cy + LINE_R:g}" fill="none" '
             f'stroke="{CYAN}" stroke-width="{LINE_W:g}" stroke-linecap="round"/>']
    parts += [f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{r:g}" fill="{c}"/>'
              for x, y, w, h, r, c in RECTS]
    return "".join(parts) + "</svg>\n"


def draw(size: int, pad_frac: float, rounded: bool = True) -> Image.Image:
    S = size * 4  # supersample
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if rounded:
        d.rounded_rectangle((0, 0, S - 1, S - 1), radius=S * 7 / 32, fill=GRAPHITE)
    else:  # maskable: full bleed, the platform applies its own mask
        d.rectangle((0, 0, S, S), fill=GRAPHITE)
    pad = S * pad_frac
    k = (S - 2 * pad) / 32

    def P(x, y):
        return pad + x * k, pad + y * k

    cx, cy = ARC_C
    for r, w, col in ((ARC_R, ARC_W, WHITE), (LINE_R, LINE_W, CYAN)):
        ro = (r + w / 2) * k
        x0, y0 = P(cx, cy)
        # Pillow: 0 deg = east, clockwise; 90..270 is the left half through west
        d.arc((x0 - ro, y0 - ro, x0 + ro, y0 + ro), start=90, end=270, fill=col, width=max(1, round(w * k)))
    for i in (-1, 1):  # round caps on the cyan line
        x, y = P(cx, cy + i * LINE_R)
        e = LINE_W * k / 2
        d.ellipse((x - e, y - e, x + e, y + e), fill=CYAN)
    for x, y, w, h, r, c in RECTS:
        x0, y0 = P(x, y)
        x1, y1 = P(x + w, y + h)
        d.rounded_rectangle((x0, y0, x1, y1), radius=r * k, fill=c)
    return im.resize((size, size), Image.LANCZOS)


def main():
    out = ROOT / "docs" / "app" / "icons"
    out.mkdir(parents=True, exist_ok=True)
    draw(192, 0.0).save(out / "icon-192.png")
    draw(512, 0.0).save(out / "icon-512.png")
    draw(512, 0.18, rounded=False).save(out / "icon-maskable-512.png")
    (out / "mark.svg").write_text(svg(), encoding="utf-8")
    b = ROOT / "app" / "build"
    b.mkdir(parents=True, exist_ok=True)
    draw(512, 0.0).save(b / "icon.png")
    print("icons written")


if __name__ == "__main__":
    main()
