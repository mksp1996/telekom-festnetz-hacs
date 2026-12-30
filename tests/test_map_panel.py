"""Test the shared availability map without a running Home Assistant."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock
from urllib.parse import parse_qs, urlparse

spec = importlib.util.spec_from_file_location(
    "telekom_map_panel",
    Path(__file__).parents[1] / "custom_components/telekom_festnetz/map_panel.py",
)
panel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(panel)


class TestMapPanel(unittest.TestCase):
    def setUp(self):
        self.hass = SimpleNamespace(data={})
        self.frontend = Mock()

    def register(self, entry):
        panel.async_register_map_panel(self.hass, entry, self.frontend)

    def unregister(self, entry):
        panel.async_unregister_map_panel(self.hass, entry, self.frontend)

    def test_map_starts_on_fixedline_layers_and_contains_no_address(self):
        self.register("address1")
        self.frontend.async_register_built_in_panel.assert_called_once()
        opts = self.frontend.async_register_built_in_panel.call_args.kwargs
        self.assertEqual(opts["component_name"], "iframe")
        self.assertEqual(opts["frontend_url_path"], panel.MAP_PATH)
        url = urlparse(opts["config"]["url"])
        self.assertEqual(url.scheme, "https")
        self.assertEqual(url.netloc, "t-map.telekom.de")
        self.assertEqual(url.path, "/tmap2/coverage_checker/")
        self.assertEqual(parse_qs(url.query), {
            "initLayerGroup": ["fixedline"],
            "initLayerIds": ["glasfaser,copper"],
            "lang": ["de"],
        })

    def test_shared_panel_and_reload(self):
        self.register("first")
        self.register("first")
        self.register("second")
        self.frontend.async_register_built_in_panel.assert_called_once()
        self.unregister("unknown")
        self.unregister("first")
        self.frontend.async_remove_panel.assert_not_called()
        self.unregister("second")
        self.frontend.async_remove_panel.assert_called_once_with(
            self.hass, panel.MAP_PATH, warn_if_unknown=False
        )
        self.assertEqual(self.hass.data, {})
        self.unregister("second")
        self.register("first")
        self.assertEqual(self.frontend.async_register_built_in_panel.call_count, 2)

    def test_does_not_replace_or_remove_another_dashboard(self):
        self.frontend.async_register_built_in_panel.side_effect = ValueError
        with self.assertLogs("telekom_map_panel", level="WARNING"):
            self.register("first")
        self.unregister("first")
        self.frontend.async_remove_panel.assert_not_called()
        self.assertEqual(self.hass.data, {})


if __name__ == "__main__":
    unittest.main()
