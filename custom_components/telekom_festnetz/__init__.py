"""Telekom Festnetz custom integration."""
from datetime import timedelta
import logging
from time import monotonic

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import Address, Availability, TelekomError, async_check
from .const import DOMAIN, PLATFORMS, DEFAULT_INTERVAL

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


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    coordinator = TelekomCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
