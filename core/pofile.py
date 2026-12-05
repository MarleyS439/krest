"""
Minimal, dependency-free reader for gettext .po files and writer for .mo files.

Used at runtime (to read po/*.po directly when running from a source checkout)
and by tools/compile_translations.py (to build .mo files at install time), so
neither gettext's msgfmt nor any third-party package is needed.
"""
import array
import ast
import os
import struct
from typing import Dict, List, Optional


class PoEntry:
    __slots__ = ("msgid", "msgid_plural", "msgstr", "msgstr_plural", "flags", "comments", "references", "obsolete")

    def __init__(self):
        self.msgid: str = ""
        self.msgid_plural: Optional[str] = None
        self.msgstr: str = ""
        self.msgstr_plural: Dict[int, str] = {}
        self.flags: List[str] = []
        self.comments: List[str] = []
        self.references: List[str] = []
        self.obsolete: bool = False

    @property
    def fuzzy(self) -> bool:
        return "fuzzy" in self.flags

    @property
    def translated(self) -> bool:
        if self.fuzzy:
            return False
        if self.msgid_plural is not None:
            return bool(self.msgstr_plural) and all(self.msgstr_plural.values())
        return bool(self.msgstr)


def _unquote(token: str) -> str:
    token = token.strip()
    if not (token.startswith('"') and token.endswith('"')):
        raise ValueError(f"Invalid .po string: {token!r}")
    # .po escapes are a subset of Python's, so ast.literal_eval decodes them safely.
    return ast.literal_eval(token)


def parse_po(text: str) -> List[PoEntry]:
    """Parse the text of a .po file into entries (the header is the entry with msgid "")."""
    entries: List[PoEntry] = []
    entry = PoEntry()
    field: Optional[str] = None
    plural_index = 0
    has_content = False

    def flush():
        nonlocal entry, field, has_content
        if has_content:
            entries.append(entry)
        entry = PoEntry()
        field = None
        has_content = False

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            if has_content:
                flush()
            continue
        if line.startswith("#~"):
            entry.obsolete = True
            line = line[2:].strip()
            if not line:
                continue
        elif line.startswith("#,"):
            if has_content and field is not None:
                flush()
            entry.flags.extend(f.strip() for f in line[2:].split(",") if f.strip())
            continue
        elif line.startswith("#:"):
            if has_content and field is not None:
                flush()
            entry.references.extend(line[2:].split())
            continue
        elif line.startswith("#"):
            if has_content and field is not None:
                flush()
            entry.comments.append(line[1:].strip())
            continue

        if line.startswith("msgctxt"):
            # Contexts are not used by KRest; keep parsing robust anyway.
            field = "msgctxt"
            has_content = True
            continue
        if line.startswith("msgid_plural"):
            entry.msgid_plural = _unquote(line[len("msgid_plural"):])
            field = "msgid_plural"
        elif line.startswith("msgid"):
            if has_content and field not in (None, "msgctxt"):
                flush()
            entry.msgid = _unquote(line[len("msgid"):])
            field = "msgid"
            has_content = True
        elif line.startswith("msgstr["):
            close = line.index("]")
            plural_index = int(line[len("msgstr["):close])
            entry.msgstr_plural[plural_index] = _unquote(line[close + 1:])
            field = "msgstr_plural"
        elif line.startswith("msgstr"):
            entry.msgstr = _unquote(line[len("msgstr"):])
            field = "msgstr"
        elif line.startswith('"'):
            value = _unquote(line)
            if field == "msgid":
                entry.msgid += value
            elif field == "msgid_plural":
                entry.msgid_plural = (entry.msgid_plural or "") + value
            elif field == "msgstr":
                entry.msgstr += value
            elif field == "msgstr_plural":
                entry.msgstr_plural[plural_index] += value
            elif field == "msgctxt":
                pass
            else:
                raise ValueError(f"Unexpected continuation line: {raw_line!r}")
        else:
            raise ValueError(f"Unexpected line in .po file: {raw_line!r}")
    flush()
    return [e for e in entries if not e.obsolete]


def read_po(path: str) -> List[PoEntry]:
    with open(path, "r", encoding="utf-8") as f:
        return parse_po(f.read())


def catalog_from_entries(entries: List[PoEntry], include_header: bool = True) -> Dict[str, str]:
    """Return {msgid: msgstr} with untranslated and fuzzy entries left out.

    Plural entries are keyed as "singular\\0plural" with "\\0"-joined forms, as in .mo files.
    """
    catalog: Dict[str, str] = {}
    for e in entries:
        if e.msgid == "":
            if include_header:
                catalog[""] = e.msgstr
            continue
        if not e.translated:
            continue
        if e.msgid_plural is not None:
            forms = [e.msgstr_plural[i] for i in sorted(e.msgstr_plural)]
            catalog[e.msgid + "\0" + e.msgid_plural] = "\0".join(forms)
        else:
            catalog[e.msgid] = e.msgstr
    return catalog


def write_mo(catalog: Dict[str, str], path: str) -> None:
    """Write a GNU .mo file (little-endian, revision 0) from {msgid: msgstr}."""
    keys = sorted(catalog.keys())
    ids = b""
    strs = b""
    offsets = []
    for key in keys:
        kb = key.encode("utf-8")
        vb = catalog[key].encode("utf-8")
        offsets.append((len(ids), len(kb), len(strs), len(vb)))
        ids += kb + b"\0"
        strs += vb + b"\0"

    header_size = 7 * 4
    keys_table = header_size
    values_table = keys_table + len(keys) * 8
    key_start = values_table + len(keys) * 8
    value_start = key_start + len(ids)

    key_offsets: List[int] = []
    value_offsets: List[int] = []
    for k_off, k_len, v_off, v_len in offsets:
        key_offsets += [k_len, k_off + key_start]
        value_offsets += [v_len, v_off + value_start]

    data = struct.pack("<Iiiiiii", 0x950412DE, 0, len(keys), keys_table, values_table, 0, 0)
    table = array.array("i", key_offsets + value_offsets)
    if struct.pack("=i", 1) != struct.pack("<i", 1):
        table.byteswap()
    data += table.tobytes() + ids + strs

    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
