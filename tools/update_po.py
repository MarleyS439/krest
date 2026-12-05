#!/usr/bin/env python3
"""
Extract translatable strings and update the translation files.

Finds every _("...") and N_("...") call in main.py, core/ and ui/, writes
po/krest.pot and merges it into each po/<lang>.po (existing translations are
kept, new strings are added untranslated, strings no longer used are dropped).

Usage: python3 tools/update_po.py [--check]
  --check  only report untranslated strings; exit 1 if any (does not write).
"""
import ast
import os
import sys
from typing import Dict, List, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core.pofile import read_po  # noqa: E402

SOURCE_DIRS = ("core", "ui")
SOURCE_FILES = ("main.py",)
MARKERS = {"_", "N_"}

HEADER = """# Translations for KRest.
# Copyright (C) 2026 MarleyS439. All rights reserved.
#
msgid ""
msgstr ""
"Project-Id-Version: krest\\n"
"PO-Revision-Date: 2026-12-05 00:00-0300\\n"
"Last-Translator: MarleyS439\\n"
"Language-Team: Portuguese (Brazil)\\n"
"Language: {lang}\\n"
"MIME-Version: 1.0\\n"
"Content-Type: text/plain; charset=UTF-8\\n"
"Content-Transfer-Encoding: 8bit\\n"
"Plural-Forms: nplurals=2; plural=(n > 1);\\n"
"""


def source_files(root: str = ROOT) -> List[str]:
    files = [os.path.join(root, f) for f in SOURCE_FILES]
    for d in SOURCE_DIRS:
        for dirpath, _dirs, names in os.walk(os.path.join(root, d)):
            files.extend(os.path.join(dirpath, n) for n in sorted(names) if n.endswith(".py"))
    return sorted(files)


def extract_messages(root: str = ROOT) -> Dict[str, List[str]]:
    """Return {msgid: ["path:line", ...]} in order of first appearance."""
    messages: Dict[str, List[str]] = {}
    for path in source_files(root):
        with open(path, "r", encoding="utf-8") as f:
            tree = ast.parse(f.read(), filename=path)
        rel = os.path.relpath(path, root)
        found: List[Tuple[int, str]] = []
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id in MARKERS
                and node.args
            ):
                arg = node.args[0]
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    found.append((node.lineno, arg.value))
                else:
                    raise SystemExit(f"{rel}:{node.lineno}: _() needs a literal string")
        for lineno, msg in sorted(found):
            messages.setdefault(msg, []).append(f"{rel}:{lineno}")
    return messages


def _quote(s: str) -> str:
    s = s.replace("\\", "\\\\").replace('"', '\\"').replace("\t", "\\t")
    if "\n" in s and s != "\n":
        parts = s.split("\n")
        lines = [p + "\\n" for p in parts[:-1]] + ([parts[-1]] if parts[-1] else [])
        return '""\n' + "\n".join(f'"{line}"' for line in lines)
    return '"' + s.replace("\n", "\\n") + '"'


def render(messages: Dict[str, List[str]], translations: Dict[str, str], lang: str) -> str:
    out = [HEADER.format(lang=lang)]
    for msgid, refs in messages.items():
        out.append("")
        out.append("#: " + " ".join(refs))
        if "{" in msgid:
            out.append("#, python-brace-format")
        out.append("msgid " + _quote(msgid))
        out.append("msgstr " + _quote(translations.get(msgid, "")))
    return "\n".join(out) + "\n"


def main(argv: List[str]) -> int:
    check = "--check" in argv
    messages = extract_messages()
    po_dir = os.path.join(ROOT, "po")
    missing_total = 0
    if not check:
        with open(os.path.join(po_dir, "krest.pot"), "w", encoding="utf-8") as f:
            f.write(render(messages, {}, ""))
    for name in sorted(os.listdir(po_dir)):
        if not name.endswith(".po"):
            continue
        lang = name[:-3]
        path = os.path.join(po_dir, name)
        existing = {e.msgid: e.msgstr for e in read_po(path) if e.msgid and e.translated}
        missing = [m for m in messages if not existing.get(m)]
        missing_total += len(missing)
        if not check:
            with open(path, "w", encoding="utf-8") as f:
                f.write(render(messages, existing, lang))
        print(f"{lang}: {len(messages) - len(missing)}/{len(messages)} translated")
        for m in missing:
            print(f"  untranslated: {m!r}")
    return 1 if (check and missing_total) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
