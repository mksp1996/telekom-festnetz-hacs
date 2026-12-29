"""Positive reported bandwidth is an availability indication, not an order guarantee."""
from homeassistant.components.binary_sensor import BinarySensorEntity

from .entity import TelekomEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([BandwidthReported(entry.runtime_data, entry, "bandwidth_reported")])


class BandwidthReported(TelekomEntity, BinarySensorEntity):
    _attr_icon = "mdi:lan-connect"

    @property
    def is_on(self):
        return self.coordinator.data.downstream > 0
