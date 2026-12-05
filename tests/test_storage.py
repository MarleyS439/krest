import json
import os
import stat
import tempfile
import unittest
from unittest import mock

from core import i18n
from core import storage
from core.models import CollectionFolder, RequestItem


class StorageTests(unittest.TestCase):
    def setUp(self):
        i18n.setup("en")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = mock.patch.dict(os.environ, {"XDG_DATA_HOME": self.tmp.name})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_uses_xdg_data_home(self):
        self.assertEqual(storage.data_dir(), os.path.join(self.tmp.name, "krest"))

    def test_relative_xdg_data_home_is_ignored(self):
        with mock.patch.dict(os.environ, {"XDG_DATA_HOME": "relative/dir"}):
            self.assertTrue(storage.data_dir().endswith(os.path.join(".local", "share", "krest")))

    def test_defaults_are_neutral_and_private(self):
        envs = storage.StorageManager.load_environments()
        cols = storage.StorageManager.load_collections()
        self.assertTrue(cols and envs)
        mode = stat.S_IMODE(os.stat(storage.data_dir()).st_mode)
        self.assertEqual(mode, 0o700)
        for path in (storage.collections_file(), storage.environments_file()):
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
        with open(storage.environments_file(), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("api.example.com", text)

    def test_save_and_load_roundtrip(self):
        folder = CollectionFolder(name="Mine", items=[RequestItem(name="Ping", url="http://127.0.0.1/ping")])
        storage.StorageManager.save_collections([folder])
        loaded = storage.StorageManager.load_collections()
        self.assertEqual(loaded[0].name, "Mine")
        self.assertEqual(loaded[0].items[0].url, "http://127.0.0.1/ping")
        storage.StorageManager.save_session({"layout_mode": "vertical"})
        self.assertEqual(storage.StorageManager.load_session(), {"layout_mode": "vertical"})
        leftovers = [n for n in os.listdir(storage.data_dir()) if n.startswith(".tmp-")]
        self.assertEqual(leftovers, [])

    def test_corrupt_file_falls_back_to_defaults(self):
        storage.StorageManager.ensure_data_dir()
        with open(storage.collections_file(), "w", encoding="utf-8") as f:
            f.write("{not json")
        cols = storage.StorageManager.load_collections()
        self.assertTrue(cols)
        with open(storage.collections_file(), encoding="utf-8") as f:
            json.load(f)


if __name__ == "__main__":
    unittest.main()
