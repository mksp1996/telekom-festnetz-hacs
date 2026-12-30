"""Reported maximum DSL/general and fiber bandwidth, status and rollout dates."""
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.const import UnitOfDataRate

from .api import FIBER_STATES
from .entity import TelekomEntity
from .const import HIDDEN_BANDWIDTH_KEYS


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    async_add_entities(
        [Bandwidth(coordinator, entry, key) for key in (
            "downstream", "upstream", "fiber_downstream", "fiber_upstream",
            "homes_passed_downstream",
        )] + [Technology(coordinator, entry, "technology"),
              FiberStatus(coordinator, entry, "fiber_status")]
        + [FiberDate(coordinator, entry, key) for key in ("fiber_build_start", "fiber_build_end")]
        + [LastCheck(coordinator, entry)]
    )


class Bandwidth(TelekomEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.DATA_RATE
    _attr_native_unit_of_measurement = UnitOfDataRate.MEGABITS_PER_SECOND
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 3
    _attr_icon = "mdi:speedometer"

    def __init__(self, coordinator, entry, key):
        super().__init__(coordinator, entry, key)
        self.key = key
        # Keep older dedicated FTTH entities working but hide duplicates in the
        # automatically generated UI. They remain enabled and can be made visible again.
        self._attr_entity_registry_visible_default = key not in HIDDEN_BANDWIDTH_KEYS

    @property
    def native_value(self):
        if self.key in ("downstream", "upstream"):
            return self.coordinator.data.preferred_mbps(self.key)
        return self.coordinator.data.mbps(self.key)


class Technology(TelekomEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["fiber", "fixed_line", "none", "unknown"]
    _attr_icon = "mdi:ethernet"

    @property
    def native_value(self):
        return self.coordinator.data.preferred_technology


class FiberStatus(TelekomEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = sorted(set(FIBER_STATES.values()))
    _attr_icon = "mdi:lan-connect"

    @property
    def native_value(self):
        return self.coordinator.data.fiber_status


class FiberDate(TelekomEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.DATE
    _attr_icon = "mdi:calendar-clock"

    def __init__(self, coordinator, entry, key):
        super().__init__(coordinator, entry, key)
        self.key = key

    @property
    def native_value(self):
        return getattr(self.coordinator.data, self.key)


class LastCheck(TelekomEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry, "last_check")

    @property
    def native_value(self):
        return self.coordinator.data.checked_at
