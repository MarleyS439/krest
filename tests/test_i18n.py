import gettext
import importlib.util
import os
import re
import string
import tempfile
import unittest
import xml.etree.ElementTree as ET

from core import i18n
from core.pofile import catalog_from_entries, parse_po, read_po, write_mo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_ID = "io.github.marleys439.krest"


def load_update_po():
    spec = importlib.util.spec_from_file_location("update_po", os.path.join(ROOT, "tools", "update_po.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def placeholders(text):
    names = set()
    for _literal, field, _spec, _conv in string.Formatter().parse(text):
        if field is not None:
            names.add(field)
    return names


class PtBrCoverageTests(unittest.TestCase):
    """Every user-visible string in the code must have a pt_BR translation."""

    @classmethod
    def setUpClass(cls):
        cls.messages = load_update_po().extract_messages(ROOT)
        cls.entries = {e.msgid: e for e in read_po(os.path.join(ROOT, "po", "pt_BR.po"))}

    def test_strings_were_found(self):
        self.assertGreater(len(self.messages), 150)

    def test_every_string_is_translated(self):
        missing = [m for m in self.messages if m not in self.entries or not self.entries[m].translated]
        self.assertEqual(missing, [], "untranslated strings; run tools/update_po.py and fill po/pt_BR.po")

    def test_no_stale_entries(self):
        stale = [m for m in self.entries if m and m not in self.messages]
        self.assertEqual(stale, [], "run tools/update_po.py to drop unused strings")

    def test_placeholders_match(self):
        for msgid in self.messages:
            if "{" not in msgid:
                continue
            msgstr = self.entries[msgid].msgstr
            if "{{" in msgid:  # literal {{variable}} text, not formatted
                self.assertEqual(msgid.count("{{"), msgstr.count("{{"), msgid)
                continue
            self.assertEqual(placeholders(msgid), placeholders(msgstr), msgid)

    def test_accelerators_kept(self):
        for msgid in self.messages:
            if re.search(r"&\w", msgid):
                self.assertRegex(self.entries[msgid].msgstr, r"&\w", msgid)

    def test_pot_is_up_to_date(self):
        pot = {e.msgid for e in read_po(os.path.join(ROOT, "po", "krest.pot")) if e.msgid}
        self.assertEqual(pot, set(self.messages))


class DesktopAndMetainfoTests(unittest.TestCase):
    def test_desktop_entry_has_pt_br(self):
        with open(os.path.join(ROOT, "data", APP_ID + ".desktop"), encoding="utf-8") as f:
            keys = {line.split("=", 1)[0] for line in f if "=" in line}
        for key in ("Name", "GenericName", "Comment", "Keywords"):
            self.assertIn(key, keys)
            self.assertIn(key + "[pt_BR]", keys)

    def test_metainfo_has_pt_br(self):
        tree = ET.parse(os.path.join(ROOT, "data", APP_ID + ".metainfo.xml"))
        lang_attr = "{http://www.w3.org/XML/1998/namespace}lang"
        root = tree.getroot()
        for tag in ("name", "summary"):
            langs = {el.get(lang_attr) for el in root.findall(tag)}
            self.assertEqual(langs, {None, "pt-BR"}, tag)
        for container in root.iter("description"):
            for tag in ("p", "li"):
                english = [el for el in container.iter(tag) if el.get(lang_attr) is None]
                translated = [el for el in container.iter(tag) if el.get(lang_attr) == "pt-BR"]
                self.assertEqual(len(english), len(translated), f"<{tag}> in <description>")
        for caption_parent in root.iter("screenshot"):
            langs = {el.get(lang_attr) for el in caption_parent.findall("caption")}
            self.assertEqual(langs, {None, "pt-BR"})


class LanguageDetectionTests(unittest.TestCase):
    def tearDown(self):
        i18n.setup("en")

    def test_system_languages_order(self):
        env = {"LANGUAGE": "pt_BR:en", "LANG": "en_US.UTF-8"}
        self.assertEqual(i18n.system_languages(env), ["pt_BR", "en", "en_US"])
        self.assertEqual(i18n.system_languages({"LANG": "pt_BR.UTF-8"}), ["pt_BR"])
        self.assertEqual(i18n.system_languages({"LC_ALL": "pt_BR.UTF-8", "LANG": "en_US.UTF-8"}), ["pt_BR"])
        self.assertEqual(i18n.system_languages({"LC_MESSAGES": "pt_BR.utf8", "LANG": "en_US.UTF-8"}), ["pt_BR"])
        self.assertEqual(i18n.system_languages({"LANGUAGE": "", "LANG": "pt_BR.UTF-8"}), ["pt_BR"])

    def test_c_locale_ignores_language_variable(self):
        self.assertEqual(i18n.system_languages({"LANGUAGE": "pt_BR", "LANG": "C"}), ["en"])
        self.assertEqual(i18n.system_languages({"LC_ALL": "C.UTF-8"}), ["en"])
        self.assertEqual(i18n.system_languages({}), ["en"])

    def test_resolve_language(self):
        available = ["pt_BR"]
        self.assertEqual(i18n.resolve_language(["pt_BR"], available), "pt_BR")
        self.assertEqual(i18n.resolve_language(["pt"], available), "pt_BR")
        self.assertEqual(i18n.resolve_language(["pt_PT"], available), "pt_BR")
        self.assertEqual(i18n.resolve_language(["de_DE", "pt_BR"], available), "pt_BR")
        self.assertEqual(i18n.resolve_language(["en_US", "pt_BR"], available), "en")
        self.assertEqual(i18n.resolve_language(["fr_FR"], available), "en")

    def test_translation_switches(self):
        self.assertEqual(i18n.setup("pt_BR"), "pt_BR")
        self.assertEqual(i18n._("Send"), "Enviar")
        self.assertEqual(i18n._("Headers ({count})").format(count=3), "Cabeçalhos (3)")
        self.assertEqual(i18n.setup("en"), "en")
        self.assertEqual(i18n._("Send"), "Send")
        self.assertEqual(i18n._("not in catalog"), "not in catalog")


class MoCompilerTests(unittest.TestCase):
    def test_compiled_mo_matches_po(self):
        entries = read_po(os.path.join(ROOT, "po", "pt_BR.po"))
        catalog = catalog_from_entries(entries)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "krest.mo")
            write_mo(catalog, path)
            with open(path, "rb") as f:
                translations = gettext.GNUTranslations(f)
        for msgid, msgstr in catalog.items():
            if msgid:
                self.assertEqual(translations.gettext(msgid), msgstr)
        self.assertEqual(translations.gettext("Raw / Diagnostics"), "Diagnóstico / Bruto")

    def test_po_parser_handles_multiline_fuzzy_and_plural(self):
        text = '''msgid ""
msgstr ""
"Content-Type: text/plain; charset=UTF-8\\n"

#, fuzzy
msgid "Fuzzy"
msgstr "Nebuloso"

msgid ""
"Line one\\n"
"Line two"
msgstr ""
"Linha um\\n"
"Linha dois"

msgid "One file"
msgid_plural "{n} files"
msgstr[0] "Um arquivo"
msgstr[1] "{n} arquivos"
'''
        catalog = catalog_from_entries(parse_po(text))
        self.assertNotIn("Fuzzy", catalog)
        self.assertEqual(catalog["Line one\nLine two"], "Linha um\nLinha dois")
        self.assertEqual(catalog["One file\0{n} files"], "Um arquivo\0{n} arquivos")


if __name__ == "__main__":
    unittest.main()
