"""Diagnostics expose only explicitly allowed, non-address fields."""
from pathlib import Path
import importlib.util
import sys
import types
import unittest
from unittest.mock import patch
from dataclasses import replace
from test_api import api

package = "_telekom_diagnostics_test"
root = types.ModuleType(package)
root.__path__ = [str(Path(__file__).parents[1] / "custom_components/telekom_festnetz")]
with patch.dict(sys.modules,{package:root}):
    diagnostics = __import__(package + ".diagnostics",fromlist=["diagnostic_summary"])

class TestDiagnostics(unittest.TestCase):
    def test_only_allowlisted_data(self):
        data = replace(api.parse_availability({"maxDownstream":250000,"maxUpstream":40000}),
                       map_coordinates=(50.01,7.01),regio_carrier="Private carrier")
        summary = diagnostics.diagnostic_summary(data)
        self.assertEqual(summary["download_mbit_s"],250)
        self.assertNotIn("map_coordinates",summary)
        self.assertNotIn("regio_carrier",summary)
        self.assertNotIn("address",summary)
        self.assertEqual(diagnostics.diagnostic_summary(None),{"data_received":False})
