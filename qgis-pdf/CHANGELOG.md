# Changelog

The newest section is used as the GitHub release description.

## 6.11.3-1 – patches 0001 + 0002

- Semi-transparent solid pens (pen alpha < 255 or painter opacity < 1) are written as native PDF strokes (`S` with an ExtGState `/CA`) instead of filled outline polygons.
- Native strokes now also cover:
  - fill + semi-transparent stroke in one draw call (QGIS polygons with a translucent outline);
  - cosmetic pens;
  - zero-width hairlines (`0 w`).
- Dash pattern, dash offset, width, cap, join and miter limit are written natively, the same way Qt already writes opaque pens.
- Every stroke is wrapped in `q … Q`, so the alpha and the pen state never leak into later drawing.
- One path is still composited as one shape, so a self-overlapping path does not get darker where it crosses itself (QTBUG-37101). Separate draw calls accumulate, as before.
- Size: a dashed test drawing went from 6.7 MB to 25 kB. A real A0 QGIS sheet went from 567 MB to 10.4 MB; this also needed contour opacity 30 %, labels as text and no label buffer (see README).
- Visible change: native strokes are at least 1 device pixel wide, so very thin translucent lines look stronger at full-page zoom. Lower the symbol opacity (about 30 % for contours).
- Visible change: translucent hairlines now render as real 1-pixel hairlines instead of near-invisible 0.1-unit polygons.
- Unchanged: opaque pens, gradient and pattern pens, PDF/A-1b output.
- Drop-in replacement for OSGeo4W `qt6-libs-6.11.3-1` (QGIS 4.4.0). Verified in CI: Qt feature headers, all 10 218 exports, imports, and Qt6Core symbol resolution.

## 6.11.3-1 – patch 0001 (release r2)

- Semi-transparent solid pens without a brush (non-cosmetic, non-zero width) are written as native PDF strokes with `/CA` instead of filled outline polygons.
- Drop-in replacement for OSGeo4W `qt6-libs-6.11.3-1` (QGIS 4.4.0).
