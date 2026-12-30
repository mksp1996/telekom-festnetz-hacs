"""Test the targeted registry cleanup (no running Home Assistant required)."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location(
    "telekom_migration",
    Path(__file__).parents[1] / "custom_components/telekom_festnetz/migration.py",
)
migration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(migration)


class Registry:
    def __init__(self):
        self.items = {
            ("sensor", "telekom_festnetz", "one_fiber_downstream"): "sensor.renamed_fiber",
            ("sensor", "telekom_festnetz", "one_fiber_upstream"): "sensor.hidden_fiber_up",
            ("sensor", "telekom_festnetz", "one_homes_passed_downstream"): "sensor.hidden_homes",
            ("sensor", "telekom_festnetz", "one_downstream"): "sensor.main_down",
            ("sensor", "telekom_festnetz", "one_upstream"): "sensor.main_up",
            ("sensor", "telekom_festnetz", "one_technology"): "sensor.tech",
            ("sensor", "telekom_festnetz", "two_fiber_downstream"): "sensor.other_address",
        }
        self.removed = []

    def async_get_entity_id(self, platform, domain, unique_id):
        return self.items.get((platform, domain, unique_id))

    def async_remove(self, entity_id):
        self.removed.append(entity_id)
        key = next(k for k, v in self.items.items() if v == entity_id)
        del self.items[key]


class TestMigration(unittest.TestCase):
    def test_removes_only_obsolete_entities_for_current_entry(self):
        registry = Registry()
        migration.remove_obsolete_entities(registry, "telekom_festnetz", "one")
        self.assertEqual(set(registry.removed), {
            "sensor.renamed_fiber", "sensor.hidden_fiber_up", "sensor.hidden_homes",
        })
        self.assertEqual(set(registry.items.values()), {
            "sensor.main_down", "sensor.main_up", "sensor.tech", "sensor.other_address",
        })

    def test_missing_and_already_removed_entities_are_safe(self):
        registry = Registry()
        migration.remove_obsolete_entities(registry, "telekom_festnetz", "missing")
        self.assertEqual(registry.removed, [])
        migration.remove_obsolete_entities(registry, "telekom_festnetz", "one")
        migration.remove_obsolete_entities(registry, "telekom_festnetz", "one")
        self.assertEqual(len(registry.removed), 3)
