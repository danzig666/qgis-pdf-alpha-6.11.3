"""Render before/after comparison images for the README.

Usage: python make_readme_images.py <outdir>
Expects out/v2_orig, out/v2_fix2 (pdf_cases.py with official / patched DLL)
and out/fix2/project_alphaorig.pdf, out/fix2/project_alpha30.pdf.
"""
import sys
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent / "out"
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
FONT = ImageFont.truetype("arial.ttf", 26)
SMALL = ImageFont.truetype("arial.ttf", 20)


def render(pdf: Path, dpi: float, crop_pt=None) -> Image.Image:
    page = pdfium.PdfDocument(str(pdf))[0]
    if crop_pt:
        # crop_pt = (left, top, right, bottom) in PDF points from the top-left
        w, h = page.get_size()
        l, t, r, b = crop_pt
        img = page.render(scale=dpi / 72, crop=(l, h - b, w - r, t)).to_pil()
    else:
        img = page.render(scale=dpi / 72).to_pil()
    return img.convert("RGB")


def side_by_side(items, title, path, gap=30):
    """items: [(label, sublabel, image)]"""
    pad_top = 90
    w = sum(i[2].width for i in items) + gap * (len(items) + 1)
    h = max(i[2].height for i in items) + pad_top + gap
    canvas = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(canvas)
    d.text((gap, 10), title, fill="black", font=FONT)
    x = gap
    for label, sub, img in items:
        d.text((x, 45), label, fill="black", font=FONT)
        if sub:
            d.text((x + d.textlength(label, font=FONT) + 15, 50), sub, fill=(90, 90, 90), font=SMALL)
        canvas.paste(img, (x, pad_top))
        d.rectangle([x - 1, pad_top - 1, x + img.width, pad_top + img.height], outline=(200, 200, 200))
        x += img.width + gap
    canvas.save(path, optimize=True)
    print(path, canvas.size)


def kb(p: Path):
    n = p.stat().st_size
    return f"{n:,} bytes".replace(",", " ")


o, f = ROOT / "v2_orig", ROOT / "v2_fix2"

# 1) the synthetic repro, zoomed in so the individual dashes are visible
name = "01_repro_alpha242.pdf"
crop = (130.05, 130.30, 130.75, 130.70)
side_by_side([
    ("Official Qt6Gui.dll", kb(o / name), render(o / name, 1100 * 72, crop)),
    ("Patched", kb(f / name), render(f / name, 1100 * 72, crop)),
], "Dashed pen, alpha 242, width 0.0144 pt, dash 0.0086 pt (zoomed 110 000 %)", OUT / "repro-dashes.png")

# 2) overlap semantics
name = "05_overlaps_alpha128.pdf"
crop = (40, 30, 520, 390)
side_by_side([
    ("Official", kb(o / name), render(o / name, 110, crop)),
    ("Patched", kb(f / name), render(f / name, 110, crop)),
], "Alpha 128: self-intersection, two subpaths in one call, two separate calls, dash offset",
   OUT / "overlaps.png")

# 3) fill + semi-transparent stroke in one draw call
name = "11_fill_and_stroke.pdf"
crop = (40, 40, 440, 500)
side_by_side([
    ("Official", kb(o / name), render(o / name, 110, crop)),
    ("Patched", kb(f / name), render(f / name, 110, crop)),
], "Brush + semi-transparent pen in one call (polygons, rotated rectangle)", OUT / "fill-and-stroke.png")

# 4) hairlines (zero-width cosmetic pens)
name = "14_hairline_0.pdf"
crop = (60, 40, 540, 400)
side_by_side([
    ("Official", kb(o / name), render(o / name, 110, crop)),
    ("Patched", kb(f / name), render(f / name, 110, crop)),
], "Zero-width (hairline) pen, alpha 128, under scale/rotation", OUT / "hairline.png")

# 5) the real project: full sheet, opacity 95 % vs 30 % (map area only)
p95, p30 = ROOT / "fix2" / "project_alphaorig.pdf", ROOT / "fix2" / "project_alpha30.pdf"
page = pdfium.PdfDocument(str(p95))[0]
w, h = page.get_size()
map_crop = (0.02 * w, 0.02 * h, 0.83 * w, 0.98 * h)
side_by_side([
    ("Patched, contour opacity 95 %", "", render(p95, 22, map_crop)),
    ("Patched, contour opacity 30 %", "", render(p30, 22, map_crop)),
], "A0 sheet at full-page zoom: native strokes need a lower opacity to stay faint",
   OUT / "project-fullpage.png")

# 6) the real project, zoomed in (30 %)
cx, cy = 1276, 408  # a labelled area (points from top-left)
side_by_side([
    ("Contour opacity 30 %", "~8x", render(p30, 600, (cx - 70, cy - 40, cx + 70, cy + 40))),
], "Patched DLL, real project: contours as native strokes, labels as text objects, no label buffer",
   OUT / "project-zoom.png")
