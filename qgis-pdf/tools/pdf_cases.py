"""Generate PDF test cases with QPdfWriter.

Usage (from a QGIS python shell, e.g. python-qgis.bat):
    python pdf_cases.py <output-dir>

Writes one PDF per case plus loaded-module info, so control / patched
Qt6Gui.dll outputs can be compared case by case.
"""
import ctypes
import math
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from qgis.PyQt.QtCore import QRectF, Qt, qVersion
from qgis.PyQt.QtGui import (
    QBrush, QColor, QGuiApplication, QPagedPaintDevice, QPainter,
    QPainterPath, QPdfWriter, QPen,
)

app = QGuiApplication([])
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)


def loaded_qtgui_path() -> str:
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetModuleHandleW.restype = ctypes.c_void_p
    h = k32.GetModuleHandleW("Qt6Gui.dll")
    buf = ctypes.create_unicode_buffer(1024)
    k32.GetModuleFileNameW(ctypes.c_void_p(h), buf, 1024)
    return buf.value


def writer(name: str, pdfa: bool = False):
    w = QPdfWriter(str(OUT / f"{name}.pdf"))
    w.setResolution(300)
    if pdfa:
        w.setPdfVersion(QPagedPaintDevice.PdfVersion.PdfVersion_A1b)
    return w


PT = 72 / 300  # points per device unit at 300 dpi


def pt(v: float) -> float:
    return v / PT


def dashed_pen(alpha: int, width_pt: float = 0.0144) -> QPen:
    pen = QPen(QColor(0, 0, 0, alpha))
    pen.setWidthF(pt(width_pt))
    pen.setDashPattern([0.6, 0.6])
    pen.setCapStyle(Qt.PenCapStyle.FlatCap)
    pen.setJoinStyle(Qt.PenJoinStyle.BevelJoin)
    return pen


def wavy_paths(n=20, m=151):
    for row in range(n):
        path = QPainterPath()
        for column in range(m):
            x = 120 + 0.96 * column
            y = (120 + 19.2 * row + 3.6 * math.sin(column / 15 + row)
                 + 0.48 * math.cos(column / 5 + row))
            if column == 0:
                path.moveTo(pt(x), pt(y))
            else:
                path.lineTo(pt(x), pt(y))
        yield path


def case_repro(name, alpha, opacity=1.0):
    w = writer(name)
    p = QPainter(w)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setOpacity(opacity)
    p.setPen(dashed_pen(alpha))
    for path in wavy_paths():
        p.drawPath(path)
    p.end()


def thick_pen(color: QColor, width_pt=8.0, dashed=False) -> QPen:
    pen = QPen(color)
    pen.setWidthF(pt(width_pt))
    pen.setCapStyle(Qt.PenCapStyle.FlatCap)
    pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
    if dashed:
        pen.setDashPattern([3, 1])
        pen.setDashOffset(0.5)
    return pen


def case_overlaps(name, alpha=128, opacity=1.0, pdfa=False, cosmetic=False):
    """Self-intersection, several subpaths in one call, two separate calls."""
    w = writer(name, pdfa)
    p = QPainter(w)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setOpacity(opacity)
    pen = thick_pen(QColor(200, 0, 0, alpha))
    if cosmetic:
        pen.setCosmetic(True)
        pen.setWidthF(6)
    p.setPen(pen)
    # 1) self-intersecting figure-eight in one path
    eight = QPainterPath()
    eight.moveTo(pt(60), pt(60))
    eight.lineTo(pt(200), pt(160))
    eight.lineTo(pt(200), pt(60))
    eight.lineTo(pt(60), pt(160))
    eight.closeSubpath()
    p.drawPath(eight)
    # 2) two crossing subpaths in one call
    two = QPainterPath()
    two.moveTo(pt(260), pt(110)); two.lineTo(pt(420), pt(110))
    two.moveTo(pt(340), pt(40)); two.lineTo(pt(340), pt(180))
    p.drawPath(two)
    # 3) two separate calls crossing (should accumulate, as before)
    a = QPainterPath(); a.moveTo(pt(60), pt(300)); a.lineTo(pt(220), pt(300))
    b = QPainterPath(); b.moveTo(pt(140), pt(230)); b.lineTo(pt(140), pt(370))
    p.drawPath(a)
    p.drawPath(b)
    # 4) dashed with offset
    p.setPen(thick_pen(QColor(0, 0, 200, alpha), dashed=True))
    d = QPainterPath(); d.moveTo(pt(260), pt(300)); d.lineTo(pt(500), pt(330))
    p.drawPath(d)
    p.end()


def case_state_switch(name):
    """Translucent -> opaque -> translucent, then brush fills; checks no alpha leak."""
    w = writer(name)
    p = QPainter(w)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    y = 60
    for alpha in (100, 255, 60, 0, 255, 180):
        p.setPen(thick_pen(QColor(0, 120, 0, alpha), 6))
        l = QPainterPath(); l.moveTo(pt(60), pt(y)); l.lineTo(pt(400), pt(y))
        p.drawPath(l)
        y += 25
    # opaque fill after translucent stroke: must be fully opaque
    p.setPen(thick_pen(QColor(0, 0, 0, 90), 4))
    l = QPainterPath(); l.moveTo(pt(60), pt(240)); l.lineTo(pt(400), pt(240))
    p.drawPath(l)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor(0, 0, 255)))
    p.drawRect(QRectF(pt(60), pt(260), pt(100), pt(60)))
    # semi-transparent fill + semi-transparent pen (old path)
    p.setBrush(QBrush(QColor(255, 128, 0, 120)))
    p.setPen(thick_pen(QColor(0, 0, 0, 120), 4))
    p.drawRect(QRectF(pt(200), pt(260), pt(100), pt(60)))
    # back to translucent stroke only, then an opaque stroke
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(thick_pen(QColor(0, 0, 0, 90), 4))
    l = QPainterPath(); l.moveTo(pt(60), pt(360)); l.lineTo(pt(400), pt(360))
    p.drawPath(l)
    p.setPen(thick_pen(QColor(0, 0, 0, 255), 4))
    l = QPainterPath(); l.moveTo(pt(60), pt(380)); l.lineTo(pt(400), pt(380))
    p.drawPath(l)
    p.end()


def case_transform_clip(name):
    w = writer(name)
    p = QPainter(w)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setClipRect(QRectF(pt(50), pt(50), pt(300), pt(200)))
    p.translate(pt(200), pt(150))
    p.rotate(30)
    p.scale(1.5, 0.7)
    p.setPen(thick_pen(QColor(120, 0, 120, 140), 5, dashed=True))
    for i in range(-5, 6):
        l = QPainterPath(); l.moveTo(pt(-150), pt(i * 20)); l.lineTo(pt(150), pt(i * 20))
        p.drawPath(l)
    # drawLine / drawPolyline go through drawPath too
    p.resetTransform()
    p.setClipping(False)
    p.setPen(thick_pen(QColor(0, 0, 0, 128), 3))
    p.drawLine(int(pt(50)), int(pt(300)), int(pt(400)), int(pt(320)))
    p.end()


def case_fill_and_stroke(name, opacity=1.0):
    """Polygons with fill + semi-transparent (dashed) outline, overlapping."""
    w = writer(name)
    p = QPainter(w)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setOpacity(opacity)
    specs = [
        (QColor(255, 200, 0, 120), QColor(0, 0, 0, 160), False),   # both translucent
        (QColor(0, 160, 255), QColor(200, 0, 0, 128), True),        # opaque fill, dashed pen
        (QColor(0, 200, 0, 90), QColor(0, 0, 0, 255), False),       # opaque pen (old native)
    ]
    for i, (fill, line, dashed) in enumerate(specs):
        p.setBrush(QBrush(fill))
        pen = thick_pen(line, 5, dashed=dashed)
        pen.setJoinStyle(Qt.PenJoinStyle.BevelJoin)
        p.setPen(pen)
        poly = QPainterPath()
        x0, y0 = 60 + i * 90, 60 + i * 40
        poly.moveTo(pt(x0), pt(y0)); poly.lineTo(pt(x0 + 160), pt(y0 + 10))
        poly.lineTo(pt(x0 + 120), pt(y0 + 140)); poly.lineTo(pt(x0 + 10), pt(y0 + 110))
        poly.closeSubpath()
        p.drawPath(poly)
    # drawRect / drawPolygon with brush + translucent pen, under rotation
    p.translate(pt(300), pt(400)); p.rotate(15)
    p.setBrush(QBrush(QColor(128, 0, 128, 100)))
    p.setPen(thick_pen(QColor(0, 0, 0, 100), 3))
    p.drawRect(QRectF(pt(-80), pt(-40), pt(160), pt(80)))
    p.end()


def case_cosmetic(name, width_px, alpha=128):
    """Cosmetic pen (width in device px; 0 = hairline) under transforms."""
    w = writer(name)
    p = QPainter(w)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    for k, (sx, rot, dashed) in enumerate([(1, 0, False), (3, 0, True), (2, 25, True), (0.5, -10, False)]):
        p.save()
        p.translate(pt(100), pt(80 + k * 90))
        p.rotate(rot)
        p.scale(sx, sx)
        pen = QPen(QColor(0, 0, 160, alpha))
        pen.setCosmetic(True)
        pen.setWidthF(width_px)
        if dashed:
            pen.setDashPattern([4, 2])
        p.setPen(pen)
        path = QPainterPath(); path.moveTo(0, 0)
        for i in range(1, 60):
            path.lineTo(pt(i * 6 / sx), pt(10 * math.sin(i / 4) / sx))
        p.drawPath(path)
        p.restore()
    # several hairlines crossing in one path (self-overlap)
    pen = QPen(QColor(160, 0, 0, alpha)); pen.setCosmetic(True); pen.setWidthF(width_px)
    p.setPen(pen)
    star = QPainterPath(); star.moveTo(pt(450), pt(100))
    for i in range(1, 6):
        a = i * 4 * math.pi / 5
        star.lineTo(pt(450 + 60 * math.sin(a)), pt(160 - 60 * math.cos(a)))
    p.drawPath(star)
    p.end()


CASES = [
    ("01_repro_alpha242", lambda n: case_repro(n, 242)),
    ("02_repro_alpha255", lambda n: case_repro(n, 255)),
    ("03_repro_opacity095", lambda n: case_repro(n, 255, 0.95)),
    ("04_repro_alpha242_opacity05", lambda n: case_repro(n, 242, 0.5)),
    ("05_overlaps_alpha128", lambda n: case_overlaps(n)),
    ("06_overlaps_opacity05", lambda n: case_overlaps(n, 255, 0.5)),
    ("07_overlaps_cosmetic", lambda n: case_overlaps(n, cosmetic=True)),
    ("08_overlaps_pdfa1b", lambda n: case_overlaps(n, pdfa=True)),
    ("09_state_switch", case_state_switch),
    ("10_transform_clip", case_transform_clip),
    ("11_fill_and_stroke", lambda n: case_fill_and_stroke(n)),
    ("12_fill_and_stroke_opacity07", lambda n: case_fill_and_stroke(n, 0.7)),
    ("13_cosmetic_3px", lambda n: case_cosmetic(n, 3)),
    ("14_hairline_0", lambda n: case_cosmetic(n, 0)),
    ("15_hairline_0_opaque", lambda n: case_cosmetic(n, 0, 255)),
]

print("qVersion", qVersion())
print("Qt6Gui.dll", loaded_qtgui_path())
for name, fn in CASES:
    fn(name)
    print(name, (OUT / f"{name}.pdf").stat().st_size)
(OUT / "module.txt").write_text(loaded_qtgui_path(), encoding="utf-8")
