"""Reported maximum DSL/general and fiber bandwidth, status and rollout dates."""
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.const import UnitOfDataRate

from .api import FIBER_STATES
from .entity import TelekomEntity


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    async_add_entities(
        [Bandwidth(coordinator, entry, key) for key in (
            "downstream", "upstream",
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

    @property
    def native_value(self):
        return self.coordinator.data.preferred_mbps(self.key)

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data
        technology = data.preferred_technology
        source = data.regio_source if technology == "regio" else data.fiber_source if technology == "fiber" else "ace"
        return {
            "source": "Telekom T-Map" if source == "tmap" else "Telekom ACE",
            "tmap_check": data.tmap_status,
            "stale": data.stale,
            "checked_at": data.checked_at.isoformat(),
        }


class Technology(TelekomEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["fiber", "regio", "fixed_line", "none", "unknown"]
    _attr_icon = "mdi:ethernet"

    @property
    def native_value(self):
        return self.coordinator.data.preferred_technology

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data
        return {
            "stale": data.stale,
            "tmap_check": data.tmap_status,
            "change_history": self.coordinator.history.changes,
            "availability_status": data.availability_status,
            "fiber_availability_status": data.fiber_availability_status,
            "tariffs": [tariff.attributes() for tariff in data.tariffs],
            "tariff_list_reported": data.tariff_list_reported,
            "preferred_download_mbit_s": data.preferred_mbps("downstream"),
            "preferred_upload_mbit_s": data.preferred_mbps("upstream"),
            "fiber_status": data.fiber_status,
            "fiber_build_start": data.fiber_build_start.isoformat() if data.fiber_build_start else None,
            "fiber_build_end": data.fiber_build_end.isoformat() if data.fiber_build_end else None,
            "checked_at": data.checked_at.isoformat(),
            "regio_offered": data.regio_offered,
            "regio_download_mbit_s": data.mbps("regio_downstream"),
            "regio_upload_mbit_s": data.mbps("regio_upstream"),
            "regio_tariff": data.regio_tariff,
            "regio_carrier": data.regio_carrier,
            "regio_source": "Telekom T-Map" if data.regio_source == "tmap" else "Telekom ACE",
            "regio_tmap_available": data.tmap_regio_available,
        }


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

    @property
    def extra_state_attributes(self):
        return {"stale": self.coordinator.data.stale}
