"""
Translations for KRest.

English is the source language and the fallback. Other languages come from
gettext catalogs and are chosen automatically from the system locale, using
the same variables and order as GNU gettext: LANGUAGE (a colon-separated list,
ignored when the locale is "C"/"POSIX"), then LC_ALL, LC_MESSAGES and LANG.

Catalogs are looked up, in order, in:
  1. $KREST_LOCALEDIR/<lang>/LC_MESSAGES/krest.mo (set by the installed launcher);
  2. <app>/locale/<lang>/LC_MESSAGES/krest.mo (compiled in a source checkout);
  3. <app>/po/<lang>.po, read directly, so a fresh checkout needs no build step.

Only the Python standard library is used.
"""
import gettext
import os
from typing import Dict, Iterable, List, Mapping, Optional

from core.pofile import catalog_from_entries, read_po

DOMAIN = "krest"
APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE_PO_DIR = os.path.join(APP_ROOT, "po")

_translation: Optional[gettext.NullTranslations] = None
_language: str = "en"


class _DictTranslations(gettext.NullTranslations):
    """Translations backed by a {msgid: msgstr} dict (used for .po files)."""

    def __init__(self, catalog: Dict[str, str]):
        super().__init__()
        self._catalog = {k: v for k, v in catalog.items() if k}

    def gettext(self, message):
        return self._catalog.get(message, message)

    def ngettext(self, msgid1, msgid2, n):
        forms = self._catalog.get(msgid1 + "\0" + msgid2)
        if forms:
            parts = forms.split("\0")
            # pt_BR and English: singular for n == 1 (pt_BR also uses it for 0
            # in some styles, but gettext's standard pt_BR rule is n > 1).
            idx = 0 if n <= 1 else 1
            return parts[min(idx, len(parts) - 1)]
        return msgid1 if n == 1 else msgid2


def _normalize(value: str) -> str:
    """'pt_BR.UTF-8@euro' -> 'pt_BR', 'pt-br' -> 'pt_BR'."""
    value = value.split(".", 1)[0].split("@", 1)[0].strip().replace("-", "_")
    if "_" in value:
        lang, region = value.split("_", 1)
        return f"{lang.lower()}_{region.upper()}"
    return value.lower()


def system_languages(environ: Optional[Mapping[str, str]] = None) -> List[str]:
    """Return the user's preferred languages, most preferred first."""
    env = os.environ if environ is None else environ
    primary = ""
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        if env.get(var, "").strip():
            primary = env[var].strip()
            break

    if primary in ("C", "POSIX") or primary.startswith(("C.", "POSIX.")):
        return ["en"]

    langs: List[str] = []
    language_var = env.get("LANGUAGE", "").strip()
    if language_var:
        langs.extend(part for part in language_var.split(":") if part.strip())
    if primary:
        langs.append(primary)

    result: List[str] = []
    for lang in langs:
        norm = _normalize(lang)
        if norm and norm not in result:
            result.append(norm)
    return result or ["en"]


def _locale_dirs() -> List[str]:
    dirs = []
    env_dir = os.environ.get("KREST_LOCALEDIR", "").strip()
    if env_dir:
        dirs.append(env_dir)
    dirs.append(os.path.join(APP_ROOT, "locale"))
    return dirs


def available_languages() -> List[str]:
    found = set()
    for base in _locale_dirs():
        if os.path.isdir(base):
            for name in os.listdir(base):
                if os.path.isfile(os.path.join(base, name, "LC_MESSAGES", DOMAIN + ".mo")):
                    found.add(name)
    if os.path.isdir(SOURCE_PO_DIR):
        for name in os.listdir(SOURCE_PO_DIR):
            if name.endswith(".po"):
                found.add(name[:-3])
    return sorted(found)


def resolve_language(preferred: Iterable[str], available: Iterable[str]) -> str:
    """Pick the first preferred language that has a catalog; 'en' when none does."""
    available = list(available)
    for lang in preferred:
        lang = _normalize(lang)
        if lang == "en" or lang.startswith("en_"):
            return "en"
        if lang in available:
            return lang
        base = lang.split("_", 1)[0]
        if base in available:
            return base
        same_base = sorted(a for a in available if a.split("_", 1)[0] == base)
        if same_base:
            return same_base[0]
    return "en"


def _load_catalog(lang: str) -> gettext.NullTranslations:
    for base in _locale_dirs():
        mo_path = os.path.join(base, lang, "LC_MESSAGES", DOMAIN + ".mo")
        if os.path.isfile(mo_path):
            try:
                with open(mo_path, "rb") as f:
                    return gettext.GNUTranslations(f)
            except (OSError, ValueError):
                continue
    po_path = os.path.join(SOURCE_PO_DIR, lang + ".po")
    if os.path.isfile(po_path):
        try:
            return _DictTranslations(catalog_from_entries(read_po(po_path), include_header=False))
        except (OSError, ValueError):
            pass
    return gettext.NullTranslations()


def setup(language: Optional[str] = None) -> str:
    """Load the catalog for `language` (or the system language). Returns the language used."""
    global _translation, _language
    if language is None:
        language = resolve_language(system_languages(), available_languages())
    else:
        language = resolve_language([language], available_languages())
    _language = language
    _translation = gettext.NullTranslations() if language == "en" else _load_catalog(language)
    return language


def current_language() -> str:
    if _translation is None:
        setup()
    return _language


def _(message: str) -> str:
    """Translate a user-visible string."""
    if _translation is None:
        setup()
    return _translation.gettext(message)


def ngettext(singular: str, plural: str, n: int) -> str:
    if _translation is None:
        setup()
    return _translation.ngettext(singular, plural, n)


def N_(message: str) -> str:
    """Mark a string for extraction without translating it yet."""
    return message
