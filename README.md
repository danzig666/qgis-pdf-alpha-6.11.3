# Qt6Gui.dll with native semi-transparent PDF strokes (for QGIS 4.x on Windows)

This fork of [qt/qtbase](https://github.com/qt/qtbase) carries one small patch to
Qt's PDF engine (`src/gui/painting/qpdf.cpp`) and a GitHub Actions workflow that
builds a **drop-in replacement `Qt6Gui.dll`** for the OSGeo4W / QGIS 4.x
installation. Nothing else in QGIS or Qt is changed. Only one DLL is swapped.

Branch: `dev` of this fork. The patch targets the upstream tag `v6.11.3` (the Qt version in
QGIS 4.4.0, OSGeo4W package `qt6-libs-6.11.3-1`). The CI builds from that tag plus
`qgis-pdf/patches/`; the `QPdfEngine: …` commit on `dev` is the same change applied
(cleanly) to Qt's development branch, in case it is ever proposed upstream.

## The problem

When Qt writes a PDF (`QPdfWriter`, which is what QGIS layout export uses), a
pen is drawn as a native PDF stroke **only if it is fully opaque**. If the pen
color has alpha < 255, or the painter opacity is < 1, Qt converts the stroke
into an outline and fills it. For a dashed pen every single dash becomes its own
filled polygon. (This dates back to the fix for
[QTBUG-37101](https://qt-project.atlassian.net/browse/QTBUG-37101), Qt 5.3.)

For a QGIS map with dense, dashed, semi-transparent contour lines this is
catastrophic. A 1:30 000 A0 zoning plan with 0.5 m / 1 m contour lines came out
at **567 MB**, and a similar one at 721 MB. Almost all of it was millions of
tiny dash polygons.

## What the patch does

In `QPdfEngine::drawPath()`, if the pen

* has a solid-color brush (not a gradient or pattern),
* is not cosmetic and not zero-width,
* is drawn **without** a fill brush, and
* the output is not PDF/A-1b,

then the path is written as a native stroke (`S`). The pen color is written
opaque, and the effective alpha (pen alpha × painter opacity) goes into an
ExtGState `/CA`. Width, cap, join, miter limit, dash pattern and dash offset
are written natively, exactly as Qt already does for opaque pens. The whole
block is wrapped in `q … Q`, so neither the alpha nor the pen state leaks into
later drawing.

A single `S` operator is composited as one shape, so a self-overlapping path
does not get darker where it crosses itself, which was the original reason for
QTBUG-37101. Separate draw calls still accumulate, as before. All other cases
(pen + brush, cosmetic pens, gradients, PDF/A-1b, …) keep the old code path.

The change touches **function bodies in `qpdf.cpp` only**. No header, class
layout or virtual table changes, which is why the DLL can be swapped alone.
See [`qgis-pdf/patches/0001-qpdf-native-alpha-stroke.patch`](qgis-pdf/patches/0001-qpdf-native-alpha-stroke.patch).

## Results

Synthetic test: 20 dashed polylines, 151 points each, width 0.0144 pt, alpha 242.

| Qt6Gui.dll | PDF size |
|---|---:|
| official 6.11.3 | 6 725 634 bytes |
| patched | 24 628 bytes |
| official, same lines fully opaque (control) | 24 471 bytes |

Real QGIS project (A0, 1:30 000, three contour layers, labelled):

| Export | Size |
|---|---:|
| official DLL, original style | 567 MB |
| patched DLL, original style | 327 MB |
| patched DLL, contour opacity 30 %, labels as text, **no label buffer** | **10.4 MB** |

## Lessons learned and catches

These are the things that actually mattered. Read them before you use the DLL.

1. **Native strokes look stronger at full-page zoom. Lower the opacity.**
   The old filled micro-polygons were rendered by viewers by area coverage, so
   very thin lines (0.15 map units ≈ 0.005 mm at 1:30 000) looked faint when the
   whole sheet was visible. That faintness was the reason the lines were made
   semi-transparent in the first place. Viewers (PDF-XChange, Chrome/pdfium, …)
   draw a native stroke at least 1 device pixel wide, so at 95 % opacity the
   contours look almost solid. With the patched DLL, set the contour opacity to
   **about 30 %**. That looked right in PDF-XChange; 5 % and 15 % were also
   exported for comparison.

2. **Set the opacity on the symbol, not on the layer.** Use either the symbol's
   *Opacity* slider (Layer Properties → Symbology, top "Line" level) or the
   alpha of the *Simple line* color. Both reach Qt as a pen alpha or painter
   opacity and become native strokes. Layer-level opacity (Rendering tab) was
   not tested.

3. **`/SA false` (turning off stroke adjustment) does not help.** We tried
   changing Qt's default ExtGState from `/SA true` to `/SA false`. Both
   PDF-XChange and pdfium rendered it identically, so that change is **not**
   part of the patch.

4. **Label buffers were the second size problem.** With the contours fixed, the
   remaining ~310 MB of the 327 MB file were the white **text buffers** (halos)
   of the contour labels, about 105 000 filled glyph-outline shapes (1.16 GB of
   uncompressed path data). QGIS always writes buffers as paths, even when the
   text itself is exported as text. Switching to "export text as text objects"
   alone only saved 5 MB. Turning the buffer off brought the file to 10 MB. If
   you need label contrast, try a simple background shape or a smaller buffer
   instead (not measured).

5. **Export text as text objects.** Layout → Export as PDF → *Text export:
   Always export text as text objects*. Otherwise every glyph of every label
   becomes a curve path.

6. **Do not test with `QT_QPA_PLATFORM=offscreen`.** Our first headless exports
   used the offscreen platform plugin. It does not use the Windows font
   database, so labels became empty boxes and were placed beside the lines.
   That looked like a regression but was a test-harness artefact. Use the
   normal `windows` platform (QGIS GUI or `QT_QPA_PLATFORM=windows`).

7. **The DLL must match the installed Qt exactly.** Build from the same qtbase
   tag as the OSGeo4W `qt6-libs` package, with the same configure flags and the
   same OSGeo4W `zlib`/`libpng`/`freetype`/`libjpeg-turbo` packages. The CI
   checks that:
   * the generated `qtgui-config*.h` / `qtcore-config*.h` equal the ones in
     OSGeo4W `qt6-devel` (feature flags change private class layouts);
   * the new DLL exports every symbol the official one does (10 218 for
     6.11.3), imports the same DLLs, and all its Qt6Core imports exist in the
     official `Qt6Core.dll`.

   `qconfig.h` differs only in OpenSSL detection, which does not affect
   Qt6Gui. An unpatched control build made with this setup produced
   byte-identical PDFs to the official DLL.

8. **Never edit `qpdf_p.h`.** `Qt6PrintSupport.dll` derives from
   `QPdfEngine` / `QPdfEnginePrivate`. Adding a member or a virtual function
   there would force you to replace more DLLs.

9. **Compiler.** The official DLL is linked with MSVC 14.44 (VS 2022 v143).
   VS 2019 (14.29) is not enough for Qt 6.11. The CI uses the `windows-2022`
   runner.

10. **`pefile` truncates exports at 8192 by default.** Qt6Gui has more than
    10 000 exports. `dllcheck.py` raises the limit; without that the
    comparison gives false alarms.

11. **Remaining visual differences are expected.**
    * Sharp corners with miter joins: Qt's own stroker mitres them, while PDF
      viewers bevel once the PDF miter limit is exceeded. Opaque pens already
      behaved like this (native strokes); see
      [QTBUG-151925](https://qt-project.atlassian.net/browse/QTBUG-151925).
    * Anti-aliasing at line ends and edges differs by a pixel row. The colour
      and opacity of the line body are identical.

12. **OSGeo4W updates overwrite the DLL.** Re-running the OSGeo4W installer
    for `qt6-libs` puts the official DLL back. If the Qt version changes, the
    old patched DLL must **not** be reused. Build a new one (see below).

13. **Not covered by the patch:** strokes combined with a fill in the same draw
    call, cosmetic and zero-width pens, gradient and pattern pens, and PDF/A-1b.
    These still produce outline fills.

## Install

1. Close QGIS.
2. Back up `C:\Program Files\QGIS 4.4.0\apps\qt6\bin\Qt6Gui.dll`.
   The official 6.11.3-1 DLL has SHA-256
   `de062b2ff73fb0144098123b8345fc4a97445c924868058b6fb207a3f0291f8b`.
3. Copy the `Qt6Gui.dll` from a [release](../../releases) over it. This needs
   an administrator shell for Program Files:

   ```powershell
   Copy-Item "C:\Program Files\QGIS 4.4.0\apps\qt6\bin\Qt6Gui.dll" "$env:USERPROFILE\Qt6Gui.official.dll"
   Copy-Item .\Qt6Gui.dll "C:\Program Files\QGIS 4.4.0\apps\qt6\bin\Qt6Gui.dll" -Force
   ```

4. Start QGIS, open a project and export a layout to PDF.

**Rollback:** close QGIS and copy the backup back.

## Building

### GitHub Actions (recommended)

`.github/workflows/build-qt6gui.yml` does the following:

1. clones upstream `qtbase` at `v<qt_version>` and applies `qgis-pdf/patches/*.patch`;
2. downloads the OSGeo4W `zlib`, `libpng`, `freetype`, `libjpeg-turbo`
   (+ `-devel`) packages, plus `qt6-devel` and `qt6-libs` of the same Qt version
   for comparison;
3. configures with the OSGeo4W flags
   (`-release -force-debug-info -system-zlib -system-libpng -system-libjpeg -system-freetype`)
   and builds only the `Gui` target;
4. fails if the Qt feature headers differ from OSGeo4W's, or if the DLL is not
   a drop-in replacement for the official one;
5. uploads `Qt6Gui.dll`, `Qt6Gui.pdb`, the patch, `BUILD-INFO.txt` and
   `SHA256SUMS.txt` as an artifact and as a **GitHub release**.

It runs on every push to `dev` that touches the patch or CI files,
and manually via *Actions → Build patched Qt6Gui.dll → Run workflow*.

**When QGIS ships a new Qt:** look up the new package version, e.g.
`qt6-libs-6.11.4-1` (QGIS → Help → About, or `apps\qt6\bin\Qt6Core.dll`
→ Properties → Details). Run the workflow with `qt_version=6.11.4`,
`osgeo4w_qt_release=1`. If the patch no longer applies, rebase the commit on the
new tag and refresh `qgis-pdf/patches/` with
`git format-patch -1 <commit> -o qgis-pdf/patches`.

The workflow file must be on the repository's default branch for the manual
*Run workflow* button to appear (here: `dev`). Pushes to `dev` trigger it either
way.

### Locally

Requirements: VS 2022 Build Tools (C++ x64, MSVC 14.44, Windows SDK), CMake ≥ 3.22,
Ninja, Python. Download the OSGeo4W packages into `deps/o4w` with
`qgis-pdf/ci/fetch_osgeo4w.py`. Copy the dependency DLLs into `deps/o4w/bin`:
their CMake config files reference them. Then run
`qgis-pdf/tools/build-qtgui.cmd <build-dir> <qtbase-dir>`. The first configure
takes a few minutes; rebuilding after a change to `qpdf.cpp` takes seconds.

## Testing tools (`qgis-pdf/tools`)

Run the QGIS scripts with the QGIS Python (`bin\python-qgis.bat`), preferably from a
**copy** of the QGIS installation that holds the DLL under test.

* `pdf_cases.py <outdir>`: writes 10 small PDFs with `QPdfWriter`: pen alpha,
  painter opacity, both combined, self-intersection, several subpaths, separate
  overlapping calls, cosmetic pen, PDF/A-1b, opaque/translucent switching
  followed by fills, transform + clip. It also prints which `Qt6Gui.dll` was
  actually loaded.
* `analyze.py <refdir> <newdir> [dpi]`: compares sizes, content-stream operators
  (`S`, `f`, `d`, `gs`), `/CA` values, and renders both with pdfium for a pixel
  diff.
* `dllcheck.py <official.dll> <new.dll> <Qt6Core.dll>`: the drop-in check.
* `qgis_project_export.py <project.qgz> <out.pdf> [layout]`: headless layout
  export without GeoPDF. The project is never saved. Optional environment
  variables, applied only for the export:
  * `CONTOUR_ALPHA=0.3`: line opacity for layers whose name contains
    "szintvonal";
  * `TEXT_AS_TEXT=1`: export text as text objects;
  * `NO_LABEL_BUFFER=1`: turn label buffers off.

  Use it with `QT_QPA_PLATFORM=windows` (see catch 6).

## License

Qt is available under the LGPL v3 / GPL / commercial licenses. This patch is
offered under the same terms as the file it modifies (`qpdf.cpp`). As the LGPL
requires, the full source of the modification is in this repository.
