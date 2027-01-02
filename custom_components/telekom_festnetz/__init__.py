"""Telekom Festnetz custom integration."""
from dataclasses import replace
from datetime import timedelta
import logging
from time import monotonic

from homeassistant.components import frontend, persistent_notification, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import Address, Availability, TelekomError, async_check
from .const import DOMAIN, PLATFORMS, DEFAULT_INTERVAL
from .migration import remove_obsolete_entities
from .map_card import async_setup_map_card
from .map_ws import websocket_map_search, websocket_map_location
from .history import ChangeHistory

_LOGGER = logging.getLogger(__name__)


class TelekomCoordinator(DataUpdateCoordinator[Availability]):
    """Single request shared by all entities for an address."""

    def __init__(self, hass, entry):
        super().__init__(
            hass, _LOGGER, name=DOMAIN, config_entry=entry,
            update_interval=timedelta(hours=entry.data.get("interval", DEFAULT_INTERVAL)),
        )
        self.last_attempt = 0.0
        self.entry = entry
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.history = ChangeHistory(entry.unique_id)
        self.last_good = None
        self._init_address(entry)

    async def async_load_history(self):
        try:
            self.history = ChangeHistory.load(self.entry.unique_id, await self.store.async_load())
        except (OSError, ValueError):
            _LOGGER.warning("Änderungsverlauf konnte nicht geladen werden")

    def _init_address(self, entry):
        self.address = Address(**{key: entry.data[key] for key in
            ("postcode", "city", "street", "house_number")},
            house_number_suffix=entry.data.get("house_number_suffix", ""),
            district=entry.data.get("district", ""))

    async def _async_update_data(self):
        self.last_attempt = monotonic()
        try:
            data = await async_check(self.address)
        except TelekomError as err:
            if self.last_good is None:
                raise UpdateFailed(str(err)) from None
            if not self.last_good.stale:
                _LOGGER.warning("Telekom-Abfrage fehlgeschlagen; letzte gültige Daten bleiben markiert erhalten")
            self.last_good = replace(self.last_good, stale=True)
            return self.last_good
        # Preserve a previously address-validated T-Map result if the
        # supplementary source fails; never report an artificial downgrade.
        if (self.last_good is not None and
                self.last_good.tmap_status in ("ok", "regio_ok", "no_available_fiber") and
                data.tmap_status not in ("ok", "regio_ok", "no_available_fiber")):
            self.last_good = replace(self.last_good, stale=True)
            return self.last_good
        self.last_good = data
        # A failed supplementary request may hide a faster T-Map offer.
        # Avoid recording or notifying a spurious technology/speed change.
        prior_tmap = (self.history.latest or {}).get("tmap_status")
        if data.tmap_status in ("ok", "regio_ok", "no_available_fiber") or (
                data.tmap_status == "no_kls_id" and prior_tmap not in ("ok", "regio_ok", "no_available_fiber")):
            first = self.history.latest is None
            changed, reasons = self.history.observe(data)
            if first or changed:
                try:
                    await self.store.async_save(self.history.dump())
                except (OSError, ValueError):
                    _LOGGER.warning("Änderungsverlauf konnte nicht gespeichert werden")
            if changed and reasons and self.entry.data.get("notify_improvements", False):
                persistent_notification.async_create(
                    self.hass, "\n".join(reasons), title=f"Telekom Festnetz – {self.entry.title}",
                    notification_id=f"{DOMAIN}_{self.entry.entry_id}",
                )
        return data


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Expose the optional card without altering dashboards or the sidebar."""
    await async_setup_map_card(hass, frontend, StaticPathConfig)
    websocket_api.async_register_command(hass, websocket_map_search)
    websocket_api.async_register_command(hass, websocket_map_location)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    coordinator = TelekomCoordinator(hass, entry)
    await coordinator.async_load_history()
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

async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove only this integration's locally stored change history."""
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()
