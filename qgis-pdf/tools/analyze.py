"""Compare PDF test outputs: size, content-stream operators, /CA values, rendering.

Usage: python analyze.py <ref-dir> <test-dir> [dpi]
"""
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pikepdf
import pypdfium2 as pdfium

ref_dir, test_dir = Path(sys.argv[1]), Path(sys.argv[2])
DPI = int(sys.argv[3]) if len(sys.argv) > 3 else 300

OPS = ("S", "f", "f*", "B", "d", "gs", "W", "W*", "cm")


def stream_stats(path: Path):
    pdf = pikepdf.open(path)
    ops = Counter()
    dashes = Counter()
    for page in pdf.pages:
        for operands, op in pikepdf.parse_content_stream(page):
            o = str(op)
            if o in OPS:
                ops[o] += 1
            if o == "d":
                dashes[pikepdf.unparse_content_stream([(operands, op)]).decode()] += 1
    cas = set()
    for obj in pdf.objects:
        if isinstance(obj, pikepdf.Dictionary) and "/CA" in obj:
            cas.add(round(float(obj.CA), 4))
    return ops, dashes, sorted(cas)


def render(path: Path):
    doc = pdfium.PdfDocument(str(path))
    img = doc[0].render(scale=DPI / 72, grayscale=False).to_numpy().astype(np.int16)
    return img[..., :3]


for ref in sorted(ref_dir.glob("*.pdf")):
    test = test_dir / ref.name
    if not test.exists():
        continue
    r_ops, _, r_ca = stream_stats(ref)
    t_ops, t_d, t_ca = stream_stats(test)
    a, b = render(ref), render(test)
    diff = np.abs(a - b).max(axis=2)
    print(f"== {ref.stem}")
    print(f"   size  {ref.stat().st_size:>10,} -> {test.stat().st_size:>10,}")
    print(f"   ops   ref {dict(r_ops)}")
    print(f"         new {dict(t_ops)}")
    print(f"   /CA   ref {r_ca}  new {t_ca}")
    if t_d:
        print(f"   dash  {dict(t_d.most_common(3))}")
    print(f"   pixel diff @{DPI}dpi: max {diff.max()}, mean {diff.mean():.4f}, "
          f">16: {(diff > 16).mean() * 100:.3f}%, >64: {(diff > 64).mean() * 100:.3f}%")
    print(f"   mean darkness ref {255 - a.mean():.4f}  new {255 - b.mean():.4f}")
