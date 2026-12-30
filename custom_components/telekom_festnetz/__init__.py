"""Telekom Festnetz custom integration."""
from datetime import timedelta
import logging
from time import monotonic

from homeassistant.components import frontend, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import Address, Availability, TelekomError, async_check
from .const import DOMAIN, PLATFORMS, DEFAULT_INTERVAL
from .migration import remove_obsolete_entities
from .map_card import async_setup_map_card
from .map_ws import websocket_map_search

_LOGGER = logging.getLogger(__name__)


class TelekomCoordinator(DataUpdateCoordinator[Availability]):
    """Single request shared by all entities for an address."""

    def __init__(self, hass, entry):
        super().__init__(
            hass, _LOGGER, name=DOMAIN, config_entry=entry,
            update_interval=timedelta(hours=entry.data.get("interval", DEFAULT_INTERVAL)),
        )
        self.last_attempt = 0.0
        self.address = Address(**{key: entry.data[key] for key in
            ("postcode", "city", "street", "house_number")},
            house_number_suffix=entry.data.get("house_number_suffix", ""),
            district=entry.data.get("district", ""))

    async def _async_update_data(self):
        self.last_attempt = monotonic()
        try:
            return await async_check(self.address)
        except TelekomError as err:
            raise UpdateFailed(str(err)) from None


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Expose the optional card without altering dashboards or the sidebar."""
    await async_setup_map_card(hass, frontend, StaticPathConfig)
    websocket_api.async_register_command(hass, websocket_map_search)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    coordinator = TelekomCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Remove obsolete bandwidth entities from existing config entries."""
    if entry.version > 3:
        return False
    if entry.version < 3:
        remove_obsolete_entities(er.async_get(hass), DOMAIN, entry.entry_id)
        hass.config_entries.async_update_entry(entry, version=3)
    return True
