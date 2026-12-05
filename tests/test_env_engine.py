import unittest

from core.env_engine import EnvironmentEngine
from core.models import Environment, KeyValueItem


def make_engine(active=True):
    env = Environment(
        id="dev",
        name="Dev",
        variables=[
            KeyValueItem(key="baseUrl", value="https://api.example.com", enabled=True),
            KeyValueItem(key="token", value="abc123", enabled=True),
            KeyValueItem(key="api.version", value="v2", enabled=True),
            KeyValueItem(key="disabled", value="nope", enabled=False),
            KeyValueItem(key="  spaced  ", value="ok", enabled=True),
        ],
    )
    other = Environment(id="prod", name="Prod", variables=[KeyValueItem(key="baseUrl", value="https://prod.example.com")])
    return EnvironmentEngine([env, other], "dev" if active else None)


class EnvironmentEngineTests(unittest.TestCase):
    def test_substitutes_known_variables(self):
        engine = make_engine()
        self.assertEqual(engine.interpolate("{{baseUrl}}/users"), "https://api.example.com/users")
        self.assertEqual(engine.interpolate("Bearer {{token}}"), "Bearer abc123")
        self.assertEqual(engine.interpolate("/{{api.version}}/items"), "/v2/items")

    def test_unknown_and_disabled_variables_are_left_untouched(self):
        engine = make_engine()
        self.assertEqual(engine.interpolate("{{missing}}"), "{{missing}}")
        self.assertEqual(engine.interpolate("{{disabled}}"), "{{disabled}}")

    def test_keys_are_trimmed(self):
        self.assertEqual(make_engine().interpolate("{{spaced}}"), "ok")

    def test_no_active_environment_changes_nothing(self):
        engine = make_engine(active=False)
        self.assertEqual(engine.interpolate("{{baseUrl}}/x"), "{{baseUrl}}/x")
        self.assertIsNone(engine.get_active_env())

    def test_switching_environment(self):
        engine = make_engine()
        engine.active_env_id = "prod"
        self.assertEqual(engine.interpolate("{{baseUrl}}"), "https://prod.example.com")

    def test_multiple_and_repeated_variables(self):
        engine = make_engine()
        self.assertEqual(
            engine.interpolate("{{baseUrl}}?t={{token}}&again={{token}}"),
            "https://api.example.com?t=abc123&again=abc123",
        )

    def test_non_strings_and_empty_are_returned_as_is(self):
        engine = make_engine()
        self.assertEqual(engine.interpolate(""), "")
        self.assertIsNone(engine.interpolate(None))

    def test_interpolate_dict_and_items(self):
        engine = make_engine()
        self.assertEqual(
            engine.interpolate_dict({"Authorization": "Bearer {{token}}"}),
            {"Authorization": "Bearer abc123"},
        )
        items = engine.interpolate_items([KeyValueItem(key="X-Base", value="{{baseUrl}}", enabled=False)])
        self.assertEqual(items[0].value, "https://api.example.com")
        self.assertFalse(items[0].enabled)


if __name__ == "__main__":
    unittest.main()
