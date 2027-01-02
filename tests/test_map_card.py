"""Validate the optional frontend resource registration without Home Assistant."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, call

spec = importlib.util.spec_from_file_location(
    "telekom_map_card",
    Path(__file__).parents[1] / "custom_components/telekom_festnetz/map_card.py",
)
card = importlib.util.module_from_spec(spec)
spec.loader.exec_module(card)


class TestMapCard(unittest.IsolatedAsyncioTestCase):
    async def test_only_registers_local_resource(self):
        hass = SimpleNamespace(http=SimpleNamespace(async_register_static_paths=AsyncMock()))
        frontend = Mock()
        static_path = Mock(return_value="static")
        await card.async_setup_map_card(hass, frontend, static_path)
        static_path.assert_called_once_with(card.STATIC_PATH, str(card.STATIC_DIR), False)
        hass.http.async_register_static_paths.assert_awaited_once_with(["static"])
        self.assertEqual(frontend.add_extra_js_url.call_args_list, [call(hass, card.CARD_RESOURCE), call(hass, card.STATUS_RESOURCE)])
        self.assertTrue((card.STATIC_DIR / "status-card.js").is_file())
        frontend.async_register_built_in_panel.assert_not_called()
        self.assertTrue(card.CARD_FILE.is_file())
        self.assertTrue((card.STATIC_DIR / "vendor/leaflet.js").is_file())
        self.assertTrue((card.STATIC_DIR / "vendor/LEAFLET-LICENSE.txt").is_file())
        self.assertTrue(card.CARD_RESOURCE.endswith("?v=0.11.0"))


if __name__ == "__main__":
    unittest.main()
