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
