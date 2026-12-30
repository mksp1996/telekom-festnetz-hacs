"""A shared, full-screen view of the official Telekom coverage map."""

import logging

_LOGGER = logging.getLogger(__name__)

MAP_PATH = "telekom-festnetz-karte"
MAP_URL = (
    "https://t-map.telekom.de/tmap2/coverage_checker/"
    "?initLayerGroup=fixedline&initLayerIds=glasfaser%2Ccopper&lang=de"
)
_DATA_KEY = "telekom_festnetz_map_panel_entries"


def async_register_map_panel(hass, entry_id: str, frontend) -> None:
    """Register one map for all loaded addresses, without overwriting other panels."""
    entries = hass.data.get(_DATA_KEY)
    if entries is not None:
        entries.add(entry_id)
        return

    try:
        # Home Assistant's built-in iframe handles the responsive layout,
        # navigation and browser sandbox. No custom scripts or address data.
        frontend.async_register_built_in_panel(
            hass,
            component_name="iframe",
            frontend_url_path=MAP_PATH,
            sidebar_title="Telekom Verfügbarkeit",
            sidebar_icon="mdi:map-search-outline",
            config={"url": MAP_URL},
        )
    except ValueError:
        # A manually created dashboard might already use this URL path.
        # Keep that dashboard and do not let an optional map break the sensors.
        _LOGGER.warning("Telekom map panel path is already in use: %s", MAP_PATH)
        return

    hass.data[_DATA_KEY] = {entry_id}


def async_unregister_map_panel(hass, entry_id: str, frontend) -> None:
    """Remove only our panel, after the last loaded entry has been unloaded."""
    entries = hass.data.get(_DATA_KEY)
    if entries is None or entry_id not in entries:
        return

    entries.remove(entry_id)
    if not entries:
        frontend.async_remove_panel(hass, MAP_PATH, warn_if_unknown=False)
        hass.data.pop(_DATA_KEY, None)
