"""Provider history and notifications are based on real changes only."""
from dataclasses import replace
import importlib.util
from pathlib import Path
import sys
import unittest
from test_api import api

spec = importlib.util.spec_from_file_location("telekom_history", Path(__file__).parents[1] / "custom_components/telekom_festnetz/history.py")
history = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = history
spec.loader.exec_module(history)


class TestHistory(unittest.TestCase):
    def data(self, down, up=40000):
        return api.parse_availability({"maxDownstream":down,"maxUpstream":up,"fiberBandbreite":0,
                                       "empfehlungen":{"empfehlung":[]}})

    def test_baseline_and_improvement(self):
        h = history.ChangeHistory("address")
        self.assertEqual(h.observe(self.data(100000)), (False, []))
        self.assertEqual(h.observe(self.data(100000)), (False, []))
        changed, reasons = h.observe(self.data(250000))
        self.assertTrue(changed)
        self.assertEqual(reasons, ["Download: 100 → 250 Mbit/s"])
        self.assertEqual(h.changes[0]["changes"]["download"], {"from":100,"to":250})
        self.assertEqual(h.observe(self.data(100000)), (True, []))

    def test_fiber_and_missing(self):
        h = history.ChangeHistory("address")
        h.observe(self.data(100000))
        data = replace(self.data(100000),fiber_offered=True,fiber_downstream=2000000,fiber_upstream=None)
        changed, reasons = h.observe(data)
        self.assertTrue(changed)
        self.assertIn("Glasfaser-Angebot neu gemeldet", reasons)
        self.assertFalse(any("Upload" in reason for reason in reasons))

    def test_persistence_limit_address_isolation(self):
        h = history.ChangeHistory("address")
        for i in range(40):
            h.observe(self.data(100000+i*1000))
        self.assertEqual(len(h.changes),25)
        restored = history.ChangeHistory.load("address",h.dump())
        self.assertEqual(restored.changes,h.changes)
        self.assertEqual(restored.latest,h.latest)
        self.assertEqual(history.ChangeHistory.load("different",h.dump()).changes,[])
        self.assertIsNone(history.ChangeHistory.load("different",h.dump()).latest)
