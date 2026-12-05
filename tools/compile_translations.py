#!/usr/bin/env python3
"""
Compile po/<lang>.po into <outdir>/<lang>/LC_MESSAGES/krest.mo.

Pure Python (no gettext tools needed). install.sh runs it at install time.
Usage: python3 tools/compile_translations.py [OUTDIR]   (default: ./locale)
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core.pofile import catalog_from_entries, read_po, write_mo  # noqa: E402


def compile_all(outdir: str) -> list:
    written = []
    po_dir = os.path.join(ROOT, "po")
    for name in sorted(os.listdir(po_dir)):
        if not name.endswith(".po"):
            continue
        lang = name[:-3]
        catalog = catalog_from_entries(read_po(os.path.join(po_dir, name)))
        target = os.path.join(outdir, lang, "LC_MESSAGES", "krest.mo")
        write_mo(catalog, target)
        written.append((lang, target, len(catalog) - (1 if "" in catalog else 0)))
    return written


def main(argv):
    outdir = os.path.abspath(argv[0]) if argv else os.path.join(ROOT, "locale")
    for lang, target, count in compile_all(outdir):
        print(f"{lang}: {count} messages -> {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
