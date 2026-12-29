"""Manual refresh button (rate-limited by the coordinator debounce)."""
from homeassistant.components.button import ButtonEntity
from homeassistant.exceptions import HomeAssistantError
from time import monotonic

from .entity import TelekomEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Refresh(entry.runtime_data, entry, "refresh")])


class Refresh(TelekomEntity, ButtonEntity):
    _attr_icon = "mdi:refresh"

    @property
    def available(self):
        return True

    async def async_press(self):
        if monotonic() - self.coordinator.last_attempt < 300:
            raise HomeAssistantError("Bitte mindestens 5 Minuten zwischen Abfragen warten.")
        await self.coordinator.async_request_refresh()
