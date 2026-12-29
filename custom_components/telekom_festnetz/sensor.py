"""Reported maximum bandwidth and last successful check."""
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass

from .entity import TelekomEntity


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    async_add_entities([Bandwidth(coordinator, entry, key) for key in ("downstream", "upstream")]
                       + [LastCheck(coordinator, entry)])


class Bandwidth(TelekomEntity, SensorEntity):
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:speedometer"

    def __init__(self, coordinator, entry, key):
        super().__init__(coordinator, entry, key)
        self.key = key
        self.unit = entry.data.get("bandwidth_unit", "raw")
        if self.unit != "raw":
            self._attr_device_class = SensorDeviceClass.DATA_RATE
            self._attr_native_unit_of_measurement = "Mbit/s"

    @property
    def native_value(self):
        value = getattr(self.coordinator.data, self.key)
        return value / 1000 if self.unit == "kbit/s" else value


class LastCheck(TelekomEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry, "last_check")

    @property
    def native_value(self):
        return self.coordinator.data.checked_at
