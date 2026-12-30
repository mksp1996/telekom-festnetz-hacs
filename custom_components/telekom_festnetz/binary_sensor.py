"""Separate general bandwidth and fiber recommendation indicators."""
from homeassistant.components.binary_sensor import BinarySensorEntity

from .entity import TelekomEntity


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    async_add_entities([
        BandwidthReported(coordinator, entry, "bandwidth_reported"),
        FiberOffered(coordinator, entry, "fiber_offered"),
    ])


class BandwidthReported(TelekomEntity, BinarySensorEntity):
    _attr_icon = "mdi:lan-connect"

    @property
    def is_on(self):
        value = self.coordinator.data.preferred_mbps("downstream")
        return value > 0 if value is not None else None


class FiberOffered(TelekomEntity, BinarySensorEntity):
    _attr_icon = "mdi:lan-connect"

    @property
    def is_on(self):
        return self.coordinator.data.fiber_offered
