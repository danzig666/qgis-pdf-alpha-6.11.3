"""Compare Qt feature headers of a build with the OSGeo4W qt6-devel headers.

Usage: python compare_config.py <build-dir> <qt6-devel apps/qt6/include dir> <qt version>
Exits 1 if any Gui/Core feature header differs (include guards ignored).
qconfig.h differences are reported but only warned about (OpenSSL etc. do
not affect Qt6Gui.dll).
"""
import re
import sys
from pathlib import Path

build, inc, ver = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]

PAIRS = [
    ("src/gui/qtgui-config.h", f"QtGui/qtgui-config.h", True),
    ("src/gui/qtgui-config_p.h", f"QtGui/{ver}/QtGui/private/qtgui-config_p.h", True),
    ("src/corelib/qtcore-config.h", f"QtCore/qtcore-config.h", True),
    ("src/corelib/qtcore-config_p.h", f"QtCore/{ver}/QtCore/private/qtcore-config_p.h", True),
    ("src/corelib/global/qconfig.h", f"QtCore/qconfig.h", False),
]


def defines(p: Path):
    out = set()
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line.startswith("#define") or re.match(r"#define QT_FEATURES_\w+_H$", line):
            continue
        out.add(line)
    return out


fail = False
for b, r, strict in PAIRS:
    bp, rp = build / b, inc / r
    if not bp.exists() or not rp.exists():
        print(f"{'ERROR' if strict else 'WARN'}: missing {bp if not bp.exists() else rp}")
        fail |= strict
        continue
    db, dr = defines(bp), defines(rp)
    if db == dr:
        print(f"OK    {b}")
        continue
    print(f"{'DIFF ' if strict else 'WARN '} {b}")
    for d in sorted(dr - db):
        print(f"      osgeo4w only: {d}")
    for d in sorted(db - dr):
        print(f"      build only  : {d}")
    fail |= strict

sys.exit(1 if fail else 0)
