import json
import os
import tempfile
import unittest

from core import i18n
from core.models import CollectionFolder, Environment, KeyValueItem, RequestItem
from core import portability as p


def sample_collection():
    return CollectionFolder(
        name="Sample API",
        items=[
            RequestItem(
                name="List users",
                method="GET",
                url="{{baseUrl}}/users",
                params=[KeyValueItem(key="page", value="2", enabled=True)],
                headers=[
                    KeyValueItem(key="Accept", value="application/json", enabled=True),
                    KeyValueItem(key="X-Debug", value="1", enabled=False),
                ],
                auth_type="bearer",
                auth_data={"token": "{{token}}"},
            ),
            CollectionFolder(
                name="Posts",
                items=[
                    RequestItem(
                        name="Create post",
                        method="POST",
                        url="{{baseUrl}}/posts",
                        headers=[KeyValueItem(key="Content-Type", value="application/json", enabled=True)],
                        body_type="json",
                        body_content='{\n  "title": "Hello",\n  "userId": 1\n}',
                    ),
                ],
            ),
        ],
    )


def all_requests(folder):
    for item in folder.items:
        if isinstance(item, CollectionFolder):
            yield from all_requests(item)
        else:
            yield item


def by_name(folder, name):
    return next(r for r in all_requests(folder) if r.name == name)


class PortabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        i18n.setup("en")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def path(self, name):
        return os.path.join(self.tmp.name, name)

    def write(self, name, text):
        path = self.path(name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def assert_sample_roundtrip(self, folder):
        users = by_name(folder, "List users")
        self.assertEqual(users.method, "GET")
        self.assertTrue(users.url.startswith("{{baseUrl}}/users"))
        create = by_name(folder, "Create post")
        self.assertEqual(create.method, "POST")
        self.assertEqual(create.body_type, "json")
        self.assertEqual(json.loads(create.body_content), {"title": "Hello", "userId": 1})

    def test_krest_json_roundtrip(self):
        data = [sample_collection().to_dict()]
        result = p.import_from_file(self.write("c.json", json.dumps(data)))
        self.assertEqual(result.format_label, "KRest JSON")
        self.assertEqual(result.collections[0].name, "Sample API")
        self.assert_sample_roundtrip(result.collections[0])
        users = by_name(result.collections[0], "List users")
        self.assertEqual(users.auth_type, "bearer")
        self.assertEqual(users.auth_data, {"token": "{{token}}"})
        self.assertFalse(users.headers[1].enabled)

    def test_postman_roundtrip(self):
        text = p.export_postman_json([sample_collection()])
        doc = json.loads(text)
        self.assertEqual(doc["info"]["schema"], p.POSTMAN_SCHEMA_V21)
        result = p.import_from_file(self.write("c.postman.json", text))
        self.assertEqual(result.format_label, "Postman Collection")
        self.assertEqual(result.collections[0].name, "Sample API")
        self.assert_sample_roundtrip(result.collections[0])
        users = by_name(result.collections[0], "List users")
        self.assertEqual(users.auth_type, "bearer")
        self.assertEqual(users.auth_data.get("token"), "{{token}}")

    def test_bruno_zip_roundtrip_with_environments(self):
        env = Environment(name="Local", variables=[KeyValueItem(key="baseUrl", value="http://127.0.0.1:8000")])
        path = self.path("c.zip")
        p.export_bruno_zip([sample_collection()], path, environments=[env])
        result = p.import_from_file(path)
        self.assertEqual(result.format_label, "Bruno ZIP")
        self.assert_sample_roundtrip(result.collections[0])
        self.assertEqual(len(result.environments), 1)
        self.assertEqual(result.environments[0].variables[0].key, "baseUrl")
        self.assertEqual(result.environments[0].variables[0].value, "http://127.0.0.1:8000")

    def test_bru_request_roundtrip(self):
        req = by_name(sample_collection(), "List users")
        parsed, seq = p.parse_bru_request(p.request_to_bru(req, seq=3))
        self.assertEqual(seq, 3)
        self.assertEqual(parsed.name, "List users")
        self.assertEqual(parsed.method, "GET")
        self.assertEqual(parsed.auth_type, "bearer")
        self.assertEqual(parsed.auth_data.get("token"), "{{token}}")
        disabled = [h for h in parsed.headers if h.key == "X-Debug"]
        self.assertEqual(len(disabled), 1)
        self.assertFalse(disabled[0].enabled)

    def test_bruno_yaml_roundtrip(self):
        text = p.export_bruno_yaml([sample_collection()])
        result = p.import_from_file(self.write("c.yaml", text))
        self.assertIn("Bruno", result.format_label)
        self.assert_sample_roundtrip(result.collections[0])

    def test_openapi_roundtrip(self):
        for as_yaml, name in ((True, "spec.yaml"), (False, "spec.json")):
            text = p.export_openapi([sample_collection()], as_yaml=as_yaml)
            result = p.import_from_file(self.write(name, text))
            self.assertEqual(result.format_label, "OpenAPI Spec")
            methods = sorted(r.method for r in all_requests(result.collections[0]))
            self.assertEqual(methods, ["GET", "POST"])

    def test_openapi_import_creates_base_url_environment(self):
        spec = {
            "openapi": "3.0.0",
            "info": {"title": "Pets", "version": "1"},
            "servers": [{"url": "https://api.example.com/v1"}],
            "paths": {"/pets": {"get": {"summary": "List pets"}}},
        }
        result = p.import_openapi(spec)
        self.assertEqual(result.collections[0].name, "Pets")
        self.assertEqual(result.environments[0].variables[0].value, "https://api.example.com/v1")
        req = next(all_requests(result.collections[0]))
        self.assertEqual(req.method, "GET")
        self.assertIn("/pets", req.url)

    def test_invalid_files_raise(self):
        with self.assertRaises(ValueError):
            p.import_from_file(self.write("bad.json", json.dumps("just a string")))
        empty_zip = self.path("empty.zip")
        import zipfile
        with zipfile.ZipFile(empty_zip, "w"):
            pass
        with self.assertRaises(ValueError):
            p.import_from_file(empty_zip)


if __name__ == "__main__":
    unittest.main()
