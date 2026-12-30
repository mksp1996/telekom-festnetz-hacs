"""Publish the optional dashboard card as a frontend module."""
from pathlib import Path

CARD_PATH = "/telekom-festnetz/availability-card.js"
CARD_RESOURCE = f"{CARD_PATH}?v=0.7.0"
CARD_FILE = Path(__file__).parent / "www" / "availability-card.js"


async def async_setup_map_card(hass, frontend, static_path_config) -> None:
    """Register a resource once at integration setup, not a panel or dashboard."""
    await hass.http.async_register_static_paths([
        static_path_config(CARD_PATH, str(CARD_FILE), False)
    ])
    frontend.add_extra_js_url(hass, CARD_RESOURCE)
