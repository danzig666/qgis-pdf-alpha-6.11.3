"""Export the first (or named) layout of a QGIS project to a plain (non-GeoPDF) PDF.

Usage: python-qgis.bat qgis_project_export.py <project.qgz> <output.pdf> [layout name]
The project is opened read-only (never saved).
"""
import ctypes
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from qgis.core import QgsApplication, QgsLayoutExporter, QgsProject, QgsRenderContext

proj_path, out = sys.argv[1], sys.argv[2]
want = sys.argv[3] if len(sys.argv) > 3 else None

app = QgsApplication([], False)
app.initQgis()

k32 = ctypes.WinDLL("kernel32")
k32.GetModuleHandleW.restype = ctypes.c_void_p
buf = ctypes.create_unicode_buffer(1024)
k32.GetModuleFileNameW(ctypes.c_void_p(k32.GetModuleHandleW("Qt6Gui.dll")), buf, 1024)
print("Qt6Gui.dll", buf.value)

project = QgsProject.instance()
if not project.read(proj_path):
    sys.exit(f"cannot read project {proj_path}")
print("layers:", len(project.mapLayers()),
      "invalid:", [l.name() for l in project.mapLayers().values() if not l.isValid()])

alpha_override = os.environ.get("CONTOUR_ALPHA")  # e.g. "0.15"; not saved to the project
if alpha_override:
    a = float(alpha_override)
    for lyr in project.mapLayers().values():
        if "szintvonal" not in lyr.name() or not hasattr(lyr, "renderer") or lyr.renderer() is None:
            continue
        for sym in lyr.renderer().symbols(QgsRenderContext()):
            sym.setOpacity(1.0)
            for sl in sym.symbolLayers():
                if sl.layerType() == "SimpleLine":
                    c = sl.color(); c.setAlphaF(a); sl.setColor(c)
        print("alpha override", a, "->", lyr.name())

if os.environ.get("NO_LABEL_BUFFER"):  # not saved to the project
    def _nobuf(settings):
        fmt = settings.format(); buf = fmt.buffer(); buf.setEnabled(False)
        fmt.setBuffer(buf); settings.setFormat(fmt)
    for lyr in project.mapLayers().values():
        lab = getattr(lyr, "labeling", lambda: None)()
        if lab is None:
            continue
        if lab.type() == "simple":
            s0 = lab.settings(); _nobuf(s0); lab.setSettings(s0)
        elif lab.type() == "rule-based":
            for rule in lab.rootRule().descendants():
                if rule.settings():
                    _nobuf(rule.settings())
        print("label buffer off ->", lyr.name(), lab.type())

layouts = project.layoutManager().printLayouts()
layout = next((l for l in layouts if want is None or l.name() == want), None)
print("layout:", layout.name())

s = QgsLayoutExporter.PdfExportSettings()
s.writeGeoPdf = False
s.dpi = layout.renderContext().dpi()
s.forceVectorOutput = bool(layout.customProperty("forceVector", False))
s.rasterizeWholeImage = bool(layout.customProperty("rasterize", False))
s.appendGeoreference = bool(layout.customProperty("pdfAppendGeoreference", True))
s.exportMetadata = bool(layout.customProperty("pdfIncludeMetadata", True))
s.simplifyGeometries = bool(layout.customProperty("pdfSimplify", True))
s.exportLayersAsSeperateFiles = False
if os.environ.get("TEXT_AS_TEXT"):
    from qgis.core import Qgis
    s.textRenderFormat = Qgis.TextRenderFormat.AlwaysText
    print("text render format: AlwaysText")
print("dpi", s.dpi, "forceVector", s.forceVectorOutput, "simplify", s.simplifyGeometries)

t = time.time()
res = QgsLayoutExporter(layout).exportToPdf(out, s)
print("export result", res, "seconds", round(time.time() - t, 1),
      "size", os.path.getsize(out) if os.path.exists(out) else None)
app.exitQgis()
