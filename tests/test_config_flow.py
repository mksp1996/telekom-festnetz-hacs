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
