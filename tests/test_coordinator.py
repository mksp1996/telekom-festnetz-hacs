"""Exercise coordinator fallback, persisted history, and opt-in notifications."""
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, Mock, patch

def module(name, **attrs):
    result = types.ModuleType(name)
    result.__dict__.update(attrs)
    return result

class Coordinator:
    @classmethod
    def __class_getitem__(cls, _): return cls
    def __init__(self, hass, *args, **kwargs): self.hass = hass

class UpdateFailed(Exception): pass

class Store:
    def __init__(self, *args):
        self.async_load = AsyncMock(return_value=None)
        self.async_save = AsyncMock()

pkg = "_telekom_coordinator_test"
path = Path(__file__).parents[1] / "custom_components/telekom_festnetz"
notification = Mock()
doubles = {
    "homeassistant": module("homeassistant", __path__=[]),
    "homeassistant.components": module("homeassistant.components", __path__=[], frontend=Mock(), persistent_notification=notification, websocket_api=Mock()),
    "homeassistant.components.http": module("homeassistant.components.http", StaticPathConfig=Mock()),
    "homeassistant.config_entries": module("homeassistant.config_entries", ConfigEntry=object),
    "homeassistant.core": module("homeassistant.core", HomeAssistant=object),
    "homeassistant.helpers": module("homeassistant.helpers", __path__=[], entity_registry=Mock()),
    "homeassistant.helpers.storage": module("homeassistant.helpers.storage", Store=Store),
    "homeassistant.helpers.update_coordinator": module("homeassistant.helpers.update_coordinator", DataUpdateCoordinator=Coordinator, UpdateFailed=UpdateFailed),
    pkg + ".map_ws": module(pkg + ".map_ws", websocket_map_search=Mock(), websocket_map_location=Mock()),
}
with patch.dict(sys.modules, doubles):
    spec = importlib.util.spec_from_file_location(pkg, path / "__init__.py", submodule_search_locations=[str(path)])
    integration = importlib.util.module_from_spec(spec)
    sys.modules[pkg] = integration
    spec.loader.exec_module(integration)
api = integration.async_check.__globals__

class TestCoordinator(unittest.IsolatedAsyncioTestCase):
    def make(self, notify=True):
        return integration.TelekomCoordinator(object(),types.SimpleNamespace(
            entry_id="test",unique_id="address",title="Test",data={
                "postcode":"01234","city":"Test","street":"Test","house_number":"1","notify_improvements":notify
            }))
    def result(self, bandwidth, tmap="ok"):
        from dataclasses import replace
        data = api["parse_availability"]({"maxDownstream":bandwidth,"maxUpstream":40000})
        return replace(data,tmap_status=tmap)

    async def test_stale_preserves_last_good_and_recovers(self):
        c = self.make()
        first = self.result(100000)
        faster = self.result(250000)
        notification.reset_mock()
        with patch.object(integration,"async_check",AsyncMock(side_effect=[first,integration.TelekomError("Unavailable"),self.result(10000,"request_failed"),faster])):
            await c._async_update_data()
            stale = await c._async_update_data()
            self.assertTrue(stale.stale)
            self.assertEqual(stale.checked_at,first.checked_at)
            self.assertEqual(stale.downstream,first.downstream)
            partial = await c._async_update_data()
            self.assertTrue(partial.stale)
            self.assertEqual(partial.downstream,first.downstream)
            notification.async_create.assert_not_called()
            recovered = await c._async_update_data()
        self.assertFalse(recovered.stale)
        notification.async_create.assert_called_once()
        self.assertIn("250",notification.async_create.call_args.args[1])
        self.assertEqual(len(c.history.changes),1)

    async def test_first_failure_no_fake_data(self):
        c = self.make()
        with patch.object(integration,"async_check",AsyncMock(side_effect=integration.TelekomError("Unavailable"))):
            with self.assertRaises(UpdateFailed):
                await c._async_update_data()

    async def test_notifications_disabled(self):
        c = self.make(False)
        notification.reset_mock()
        with patch.object(integration,"async_check",AsyncMock(side_effect=[self.result(100000),self.result(250000)])):
            await c._async_update_data()
            await c._async_update_data()
        notification.async_create.assert_not_called()
        self.assertEqual(len(c.history.changes),1)
