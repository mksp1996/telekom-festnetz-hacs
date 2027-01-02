"""Exercise the setup branching with lightweight HA API test doubles."""
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, patch


class Marker:
    def __init__(self, key, **kwargs):
        self.key = key
        self.default = kwargs.get("default")

    def __hash__(self):
        return hash(self.key)


class BaseFlow:
    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__()

    def async_show_form(self, **kwargs):
        return {"type": "form", **kwargs}

    async def async_set_unique_id(self, unique_id):
        self.unique_id = unique_id

    def _abort_if_unique_id_configured(self):
        pass

    def async_create_entry(self, **kwargs):
        return {"type": "create_entry", **kwargs}


def module(name, **attrs):
    result = types.ModuleType(name)
    result.__dict__.update(attrs)
    return result


# Import the actual flow without importing the integration package or starting HA.
package = "_telekom_setup_test"
root = module(package, __path__=[str(Path(__file__).parents[1] / "custom_components/telekom_festnetz")])
cv = module("homeassistant.helpers.config_validation", string=str)
selector = module("homeassistant.helpers.selector",
                  SelectSelector=lambda value: value,
                  SelectSelectorConfig=lambda **kwargs: kwargs,
                  SelectSelectorMode=types.SimpleNamespace(DROPDOWN="dropdown"))
config_entries = module("homeassistant.config_entries", ConfigFlow=BaseFlow)
doubles = {
    package: root,
    "homeassistant": module("homeassistant", config_entries=config_entries),
    "homeassistant.config_entries": config_entries,
    "homeassistant.helpers": module("homeassistant.helpers", config_validation=cv),
    "homeassistant.helpers.config_validation": cv,
    "homeassistant.helpers.aiohttp_client": module("homeassistant.helpers.aiohttp_client", async_get_clientsession=lambda _: None),
    "homeassistant.helpers.selector": selector,
    "voluptuous": module("voluptuous", Required=Marker, Optional=Marker, Schema=lambda fields: fields,
                         All=lambda *args: args, Coerce=lambda value: value, Range=lambda **kwargs: kwargs),
}
with patch.dict(sys.modules, doubles):
    flowmod = importlib.import_module(package + ".config_flow")


def field(form, key):
    return next((marker, val) for marker, val in form["data_schema"].items() if marker.key == key)


class TestGuidedFlow(unittest.IsolatedAsyncioTestCase):
    async def test_postcode_autofill_street_selection_and_finish(self):
        flow = flowmod.TelekomConfigFlow()
        flow._lookup = AsyncMock(side_effect=[
            flowmod.Suggestions(("Bonn",), ("Erste Straße",)),
            flowmod.Suggestions(("Bonn",), ("Friedrich-Ebert-Allee", "Friedrich-Wilhelm-Str.")),
        ])
        first = await flow.async_step_user({"name": "Test", "postcode": "53113"})
        self.assertEqual(first["step_id"], "location")
        city, choices = field(first, "city")
        self.assertEqual(city.default, "Bonn")
        self.assertTrue(choices["custom_value"])
        second = await flow.async_step_location({"city": "Bonn", "street_prefix": "Fried"})
        self.assertEqual(second["step_id"], "address")
        street, choices = field(second, "street")
        self.assertIsNone(street.default)
        self.assertEqual(choices["options"], ["Friedrich-Ebert-Allee", "Friedrich-Wilhelm-Str."])
        self.assertTrue(choices["custom_value"])
        with patch.object(flowmod, "async_check", AsyncMock()):
            result = await flow.async_step_address({"street": "Friedrich-Ebert-Allee", "house_number": "140", "interval": 24})
        self.assertEqual(result["data"], {
            "name": "Test", "postcode": "53113", "city": "Bonn",
            "street": "Friedrich-Ebert-Allee", "house_number": "140", "interval": 24,
        })
        self.assertEqual(flow._lookup.call_args_list[1].args, ("53113", "Bonn", "Fried"))

    async def test_multiple_city_choices_no_default_and_manual_fallback(self):
        flow = flowmod.TelekomConfigFlow()
        flow._lookup = AsyncMock(side_effect=[flowmod.Suggestions(("Ort A", "Ort B")), flowmod.Suggestions()])
        form = await flow.async_step_user({"name": "Test", "postcode": "01234"})
        self.assertIsNone(field(form, "city")[0].default)
        form = await flow.async_step_location({"city": "Ort C", "street_prefix": "Muster"})
        self.assertEqual(field(form, "street")[0].default, "Muster")
        self.assertIs(field(form, "street")[1], str)
        with patch.object(flowmod, "async_check", AsyncMock(side_effect=flowmod.TelekomError)):
            form = await flow.async_step_address({"street": "Musterstraße", "house_number": "5", "interval": 24})
        self.assertEqual(form["errors"]["base"], "cannot_connect")
        self.assertEqual(field(form, "street")[0].default, "Musterstraße")
        self.assertEqual(field(form, "house_number")[0].default, "5")

    async def test_invalid_postcode_and_lookup_failure(self):
        flow = flowmod.TelekomConfigFlow()
        flow.hass = object()
        with patch.object(flowmod, "async_lookup", AsyncMock(side_effect=ValueError)) as remote:
            form = await flow.async_step_user({"name": "Test", "postcode": "1234"})
            self.assertEqual(form["errors"]["postcode"], "invalid_postcode")
            remote.assert_not_called()
            form = await flow.async_step_user({"name": "Test", "postcode": "01234"})
            self.assertEqual(form["step_id"], "location")
            self.assertEqual(field(form, "city")[0].default, "")
            self.assertIs(field(form, "city")[1], str)


class TestReconfigureFlow(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.original = {
            "name": "Alter Name", "postcode": "01234", "city": "Teststadt",
            "street": "Teststraße", "house_number": "1", "house_number_suffix": "a",
            "district": "Nord", "interval": 12,
        }
        self.entry = types.SimpleNamespace(
            entry_id="existing-entry", title="Standort A", data=self.original.copy(),
            unique_id=flowmod._address_unique_id(flowmod._address(self.original)),
        )
        self.flow = flowmod.TelekomConfigFlow()
        self.flow._get_reconfigure_entry = lambda: self.entry
        self.flow.async_update_reload_and_abort = unittest.mock.Mock(return_value={
            "type": "abort", "reason": "reconfigure_successful",
        })
        self.flow.async_create_entry = unittest.mock.Mock()

    async def test_all_current_values_are_prefilled(self):
        form = await self.flow.async_step_reconfigure()
        self.assertEqual(form["step_id"], "reconfigure")
        for key, value in self.original.items():
            self.assertEqual(field(form, key)[0].default, self.entry.title if key == "name" else value)
        self.flow.async_update_reload_and_abort.assert_not_called()

    async def test_new_address_updates_same_entry_and_fingerprint(self):
        updates = {"name": "Standort B", "postcode": "01235", "city": "Anderer Ort",
                   "street": "Neue Straße", "house_number": "2", "house_number_suffix": "",
                   "district": "", "interval": 24}
        with patch.object(flowmod, "async_check", AsyncMock()) as check:
            result = await self.flow.async_step_reconfigure(updates)
        self.assertEqual(result["reason"], "reconfigure_successful")
        address = flowmod._address(updates)
        check.assert_awaited_once_with(address)
        self.flow.async_update_reload_and_abort.assert_called_once_with(
            self.entry, unique_id=flowmod._address_unique_id(address), title="Standort B",
            data_updates=updates, reason="reconfigure_successful",
        )
        self.assertNotEqual(self.entry.unique_id, self.flow.unique_id)
        self.assertEqual(self.entry.entry_id, "existing-entry")
        self.flow.async_create_entry.assert_not_called()

    async def test_same_address_can_change_name_and_interval(self):
        self.flow.async_set_unique_id = AsyncMock(return_value=self.entry)
        with patch.object(flowmod, "async_check", AsyncMock()):
            result = await self.flow.async_step_reconfigure({"name": "Neuer Name", "interval": 48})
        self.assertEqual(result["reason"], "reconfigure_successful")
        self.assertEqual(self.flow.async_update_reload_and_abort.call_args.kwargs["unique_id"], self.entry.unique_id)
        self.assertEqual(self.flow.async_update_reload_and_abort.call_args.kwargs["data_updates"]["interval"], 48)

    async def test_duplicate_address_leaves_entry_untouched(self):
        self.flow.async_set_unique_id = AsyncMock(return_value=types.SimpleNamespace(entry_id="other"))
        with patch.object(flowmod, "async_check", AsyncMock()) as check:
            result = await self.flow.async_step_reconfigure({"house_number": "5"})
        self.assertEqual(result["errors"]["base"], "duplicate_address")
        self.assertEqual(field(result, "house_number")[0].default, "5")
        check.assert_not_awaited()
        self.flow.async_update_reload_and_abort.assert_not_called()

    async def test_failed_checks_preserve_old_entry_and_input(self):
        for exception, error in ((flowmod.TelekomError, "cannot_connect"), (flowmod.CaptchaRequired, "captcha_required")):
            with patch.object(flowmod, "async_check", AsyncMock(side_effect=exception)):
                result = await self.flow.async_step_reconfigure({"house_number": "9"})
            self.assertEqual(result["errors"]["base"], error)
            self.assertEqual(field(result, "house_number")[0].default, "9")
        self.assertEqual(self.entry.data, self.original)
        self.flow.async_update_reload_and_abort.assert_not_called()

    async def test_invalid_postcode_not_sent(self):
        with patch.object(flowmod, "async_check", AsyncMock()) as check:
            result = await self.flow.async_step_reconfigure({"postcode": "123"})
        self.assertEqual(result["errors"]["base"], "invalid_address")
        check.assert_not_awaited()
        self.flow.async_update_reload_and_abort.assert_not_called()

    async def test_optional_reconfigure_search(self):
        self.flow._lookup = AsyncMock(side_effect=[
            flowmod.Suggestions(("Neustadt",), ()),
            flowmod.Suggestions(("Neustadt",), ("Neue Straße",)),
        ])
        result = await self.flow.async_step_reconfigure({"postcode":"54321", "search_suggestions":True})
        self.assertEqual(result["step_id"], "reconfigure_location")
        self.assertEqual(field(result,"city")[0].default,"Neustadt")
        result = await self.flow.async_step_reconfigure_location({"city":"Neustadt","street_prefix":"Neue"})
        self.assertEqual(result["step_id"],"reconfigure_address")
        self.assertEqual(field(result,"street")[0].default,"Neue Straße")
        with patch.object(flowmod, "async_check", AsyncMock()):
            result = await self.flow.async_step_reconfigure_address({"house_number":"3"})
        self.assertEqual(result["reason"],"reconfigure_successful")
        self.assertNotIn("search_suggestions",self.flow.async_update_reload_and_abort.call_args.kwargs["data_updates"])
