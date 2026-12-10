"""Download and extract OSGeo4W v2 (x86_64) packages, verifying their MD5.

Usage:
    python fetch_osgeo4w.py --dest DIR PKG[=VERSION] [PKG[=VERSION] ...]

Without =VERSION the current version from setup.ini is used. VERSION may be
a prefix (e.g. "6.11.3" matches "6.11.3-1"); the newest matching entry wins.
"""
import argparse
import bz2
import hashlib
import io
import re
import sys
import tarfile
import subprocess
from pathlib import Path

MIRROR = "https://download.osgeo.org/osgeo4w/v2"


def fetch(url: str) -> bytes:
    # curl is used because download.osgeo.org answers 403 to urllib for
    # some large files; curl ships with Windows 10+ and the GitHub runners.
    return subprocess.run(["curl", "-fsSL", "--retry", "3", url],
                          check=True, capture_output=True).stdout


def parse_setup_ini(text: str):
    """Return {package: [(version, path, size, md5), ...]} (current first)."""
    pkgs = {}
    for block in re.split(r"^@ ", text, flags=re.M)[1:]:
        name = block.split("\n", 1)[0].strip()
        entries = re.findall(r"^version: (\S+)\s*\ninstall: (\S+) (\d+) ([0-9a-f]{32})",
                             block, flags=re.M)
        pkgs[name] = entries
    return pkgs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", required=True)
    ap.add_argument("--mirror", default=MIRROR)
    ap.add_argument("packages", nargs="+")
    a = ap.parse_args()

    ini = bz2.decompress(fetch(f"{a.mirror}/x86_64/setup.ini.bz2")).decode("utf-8", "replace")
    pkgs = parse_setup_ini(ini)
    dest = Path(a.dest)
    dest.mkdir(parents=True, exist_ok=True)

    for spec in a.packages:
        name, _, want = spec.partition("=")
        entries = pkgs.get(name)
        if not entries:
            sys.exit(f"package not found in setup.ini: {name}")
        if want:
            entries = [e for e in entries if e[0] == want or e[0].startswith(want + "-")
                       or e[0].startswith(want)]
            if not entries:
                sys.exit(f"{name}: no version matching {want}")
        version, path, size, md5 = entries[0]
        data = fetch(f"{a.mirror}/{path}")
        got = hashlib.md5(data).hexdigest()
        if got != md5 or len(data) != int(size):
            sys.exit(f"{name}-{version}: checksum/size mismatch ({got} != {md5})")
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:bz2") as tf:
            tf.extractall(dest, filter="data")
        print(f"{name} {version} ({int(size) // 1024} KiB) -> {dest}")
        with open(dest / "osgeo4w-packages.txt", "a", encoding="utf-8") as f:
            f.write(f"{name} {version} {md5}\n")


if __name__ == "__main__":
    main()
