"""Privacy-focused diagnostics; never include addresses, IDs or provider payloads."""
from .const import DOMAIN


def diagnostic_summary(data):
    if data is None:
        return {"data_received": False}
    return {
        "data_received": True,
        "stale": data.stale,
        "checked_at": data.checked_at.isoformat(),
        "technology": data.preferred_technology,
        "download_mbit_s": data.preferred_mbps("downstream"),
        "upload_mbit_s": data.preferred_mbps("upstream"),
        "availability_status": data.availability_status,
        "fiber_availability_status": data.fiber_availability_status,
        "fiber_status": data.fiber_status,
        "tmap_check": data.tmap_status,
        "tariff_count": len(data.tariffs),
        "tariff_list_reported": data.tariff_list_reported,
    }


async def async_get_config_entry_diagnostics(hass, config_entry):
    coordinator = getattr(config_entry, "runtime_data", None)
    return {"integration": DOMAIN, "data": diagnostic_summary(getattr(coordinator, "data", None))}
