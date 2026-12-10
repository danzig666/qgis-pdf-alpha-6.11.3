"""Check that a rebuilt Qt6Gui.dll can replace the original one alone.

Usage: python dllcheck.py <original Qt6Gui.dll> <new Qt6Gui.dll> <installed Qt6Core.dll>
"""
import sys

import pefile

pefile.MAX_SYMBOL_EXPORT_COUNT = 1_000_000  # default 8192 truncates Qt export tables


def load(path):
    pe = pefile.PE(path, fast_load=True)
    pe.max_symbol_exports = 1_000_000
    pe.parse_data_directories(directories=[
        pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
        pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXPORT"],
    ])
    return pe


def exports(pe):
    return {s.name.decode() for s in pe.DIRECTORY_ENTRY_EXPORT.symbols if s.name}


def imports(pe):
    out = {}
    for e in pe.DIRECTORY_ENTRY_IMPORT:
        out[e.dll.decode().lower()] = {i.name.decode() if i.name else f"#{i.ordinal}" for i in e.imports}
    return out


orig, new, core = load(sys.argv[1]), load(sys.argv[2]), load(sys.argv[3])
ok = True

print("machine", hex(orig.FILE_HEADER.Machine), hex(new.FILE_HEADER.Machine),
      "linker", f"{orig.OPTIONAL_HEADER.MajorLinkerVersion}.{orig.OPTIONAL_HEADER.MinorLinkerVersion}",
      f"{new.OPTIONAL_HEADER.MajorLinkerVersion}.{new.OPTIONAL_HEADER.MinorLinkerVersion}")
if orig.FILE_HEADER.Machine != new.FILE_HEADER.Machine:
    ok = False

eo, en = exports(orig), exports(new)
missing = eo - en
print(f"exports: orig {len(eo)}, new {len(en)}, missing {len(missing)}, extra {len(en - eo)}")
for s in sorted(missing)[:20]:
    print("  MISSING", s)
ok &= not missing

io, inn = imports(orig), imports(new)
print("import DLLs only in orig:", sorted(set(io) - set(inn)))
print("import DLLs only in new :", sorted(set(inn) - set(io)))
ok &= not (set(inn) - set(io))

core_exports = exports(core)
need = inn.get("qt6core.dll", set())
unresolved = {s for s in need if not s.startswith("#") and s not in core_exports}
print(f"Qt6Core imports: {len(need)}, unresolved in installed Qt6Core.dll: {len(unresolved)}")
for s in sorted(unresolved)[:20]:
    print("  UNRESOLVED", s)
ok &= not unresolved

print("RESULT:", "OK" if ok else "FAIL")
sys.exit(0 if ok else 1)
