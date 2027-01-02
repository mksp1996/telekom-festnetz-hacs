"""Home Assistant websocket command for the card's manual address search."""
import asyncio

import aiohttp
import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .map_search import async_search_map


@websocket_api.websocket_command({
    vol.Required("type"): "telekom_festnetz/map_search",
    vol.Required("query"): vol.All(str, vol.Length(min=3, max=160)),
})
@websocket_api.async_response
async def websocket_map_search(hass, connection, msg):
    try:
        results = await async_search_map(async_get_clientsession(hass), msg["query"])
    except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
        connection.send_error(msg["id"], "search_failed", "Telekom-Adresssuche derzeit nicht verfügbar")
        return
    connection.send_result(msg["id"], results)


@websocket_api.websocket_command({
    vol.Required("type"): "telekom_festnetz/map_location",
    vol.Required("entity_id"): str,
})
@websocket_api.async_response
async def websocket_map_location(hass, connection, msg):
    """Return exact, already retrieved coordinates only to an authorized admin."""
    # Unlike a manual public search, this reads a private configured location.
    # Require admin even if ordinary dashboard entity states are readable.
    if not connection.user.is_admin:
        connection.send_error(msg["id"], "unauthorized", "Nur Administratoren können gespeicherte Adressen zentrieren")
        return
    from homeassistant.helpers import entity_registry as er
    entity = er.async_get(hass).async_get(msg["entity_id"])
    if (entity is None or entity.platform != "telekom_festnetz" or
            not entity.config_entry_id or not entity.unique_id.endswith("_technology")):
        connection.send_error(msg["id"], "not_found", "Anschlusstechnik-Sensor nicht gefunden")
        return
    entry = hass.config_entries.async_get_entry(entity.config_entry_id)
    data = getattr(getattr(entry, "runtime_data", None), "data", None)
    if data is None or data.map_coordinates is None:
        connection.send_error(msg["id"], "not_found", "Keine exakt bestätigten Koordinaten verfügbar")
        return
    lat, lon = data.map_coordinates
    connection.send_result(msg["id"], {"lat": lat, "lon": lon, "label": "Überwachter Anschluss"})
