"""Lifecycle tests with the Home Assistant runtime and synthetic provider replies."""
from dataclasses import replace
from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.telekom_festnetz import api
from custom_components.telekom_festnetz.const import DOMAIN


def entry_for(hass):
    entry = MockConfigEntry(
        domain=DOMAIN, title="Testanschluss", version=3, unique_id="synthetic-address",
        data={"name":"Testanschluss", "postcode":"01234", "city":"Testort",
              "street":"Teststraße", "house_number":"1", "interval":24},
    )
    entry.add_to_hass(hass)
    return entry


def reading():
    return replace(api.parse_availability({
        "maxDownstream": 250000, "maxUpstream": 40000,
        "fiberBandbreite": 2000000,
        "empfehlungen":{"empfehlung":[{
            "quelle":"tmagic", "produktName":"Glasfaser 2.000",
            "maxDownloadKabel":2000000, "maxUploadKabel":1000000,
        }]},
    }), tmap_status="ok", tmap_fiber_available=True)


async def test_load_refresh_unload(hass: HomeAssistant):
    entry = entry_for(hass)
    data = reading()
    with patch("custom_components.telekom_festnetz.async_check", AsyncMock(return_value=data)) as check:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED
        registry = er.async_get(hass)
        download = registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_downstream")
        upload = registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_upstream")
        tech = registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_technology")
        assert download and upload and tech
        assert float(hass.states.get(download).state) == 2000
        assert hass.states.get(download).attributes["unit_of_measurement"] == "Mbit/s"
        assert float(hass.states.get(upload).state) == 1000
        assert hass.states.get(tech).state == "fiber"
        assert hass.states.get(tech).attributes["stale"] is False
        check.side_effect = api.TelekomError("Synthetic outage")
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        assert float(hass.states.get(download).state) == 2000
        assert hass.states.get(download).attributes["stale"] is True
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.NOT_LOADED
