"""ARC Field Scanner scan UI frame for the render screen texture (an original design).

Portrait 2:3, because the 480 x 320 display lies glass-up along the head and is read from behind
the scanner: its long side points at the camera nose ("up" in the image = toward the nose).
It mirrors what the firmware draws (docs/APP.md): live view, reticle, label, confidence, scan bar."""
import math
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H = 1120, 1680
CY, NAVY = (63, 208, 255), (4, 16, 30)
F = "/usr/share/fonts/truetype/dejavu/"


def font(size, bold=False, mono=False):
    name = "DejaVuSansMono-Bold.ttf" if mono and bold else "DejaVuSansMono.ttf" if mono else \
        "DejaVuSansCondensed-Bold.ttf" if bold else "DejaVuSansCondensed.ttf"
    return ImageFont.truetype(F + name, size)


def frame(progress=0.64, out="scan_ui.png"):
    img = Image.new("RGB", (W, H), NAVY)
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    d, g = ImageDraw.Draw(img), ImageDraw.Draw(glow)
    for x in range(0, W, 56):  # faint survey grid
        d.line([(x, 0), (x, H)], fill=(10, 34, 56), width=1)
    for y in range(0, H, 56):
        d.line([(0, y), (W, y)], fill=(10, 34, 56), width=1)
    # header
    d.rectangle([0, 0, W, 110], fill=(7, 28, 52))
    d.text((40, 42), "FIELD SURVEY", font=font(36, True, True), fill=(140, 200, 230))
    d.text((W - 300, 40), "BAT 82%", font=font(34, True, True), fill=(220, 240, 250))
    d.rectangle([W - 120, 42, W - 44, 72], outline=(220, 240, 250), width=3)
    d.rectangle([W - 116, 46, W - 116 + int(72 * 0.82), 68], fill=CY)
    # camera view placeholder: a soft "object" under the reticle
    cx, cy = W // 2, 560
    for r in range(330, 0, -6):
        c = int(18 + 30 * (1 - r / 330))
        d.ellipse([cx - r * 0.95, cy - r, cx + r * 0.95, cy + r], fill=(c // 2, c, c + 18))
    for dd in (g, d):  # reticle + progress ring + corner brackets
        dd.ellipse([cx - 220, cy - 220, cx + 220, cy + 220], outline=CY, width=5)
        dd.arc([cx - 262, cy - 262, cx + 262, cy + 262], -90, -90 + 360 * progress, fill=CY, width=14)
        for sx in (-1, 1):
            for sy in (-1, 1):
                x0, y0 = cx + sx * 330, cy + sy * 330
                dd.line([(x0, y0), (x0 - sx * 80, y0)], fill=CY, width=8)
                dd.line([(x0, y0), (x0, y0 - sy * 80)], fill=CY, width=8)
        dd.line([(cx - 32, cy), (cx + 32, cy)], fill=CY, width=4)
        dd.line([(cx, cy - 32), (cx, cy + 32)], fill=CY, width=4)
    ys = cy - 262 + int(524 * ((progress * 3) % 1))  # scan sweep
    g.rectangle([cx - 330, ys - 3, cx + 330, ys + 3], fill=CY)
    d.rectangle([cx - 330, ys - 2, cx + 330, ys + 2], fill=(150, 235, 255))
    # readout
    px, py = 70, 960
    d.text((px, py), "TARGET", font=font(32, False, True), fill=(120, 180, 210))
    d.text((px, py + 40), "CUP", font=font(104, True), fill=(235, 248, 255))
    d.text((px, py + 165), "COCO class 41", font=font(30, False, True), fill=(120, 180, 210))
    qx = 620
    d.text((qx, py), "CONFIDENCE", font=font(32, False, True), fill=(120, 180, 210))
    d.text((qx, py + 40), "0.87", font=font(96, True, True), fill=CY)
    d.text((px, py + 250), f"SCAN  {int(progress * 100)} %", font=font(40, True, True), fill=(235, 248, 255))
    d.rectangle([px, py + 310, W - px, py + 346], outline=CY, width=3)
    d.rectangle([px + 4, py + 314, px + 4 + int((W - 2 * px - 8) * progress), py + 342], fill=CY)
    g.rectangle([px + 4, py + 314, px + 4 + int((W - 2 * px - 8) * progress), py + 342], fill=CY)
    for i, (k, v) in enumerate((("RANGE", "0.6 m"), ("LIGHT", "OK"), ("FRAMES", "1 / 1"))):
        x = px + i * 340
        d.text((x, py + 384), k, font=font(28, False, True), fill=(120, 180, 210))
        d.text((x, py + 420), v, font=font(34, True, True), fill=(220, 240, 250))
    # buttons
    bw = (W - 2 * 40 - 2 * 30) // 3
    for i, t in enumerate(("SCAN", "SELECT", "LEARN")):
        x0 = 40 + i * (bw + 30)
        d.rounded_rectangle([x0, H - 150, x0 + bw, H - 50], 20, outline=CY, width=4,
                            fill=(10, 52, 84) if i == 0 else None)
        d.text((x0 + bw / 2, H - 100), t, font=font(42, True), fill=(235, 248, 255), anchor="mm")
    glow = glow.filter(ImageFilter.GaussianBlur(10))
    img = ImageChops.add(img, glow)
    img.save(out)
    return out


if __name__ == "__main__":
    frame(float(sys.argv[1]) if len(sys.argv) > 1 else 0.64, sys.argv[2] if len(sys.argv) > 2 else "scan_ui.png")
_ = math
