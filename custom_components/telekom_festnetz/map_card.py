"""Publish the optional dashboard card as a frontend module."""
from pathlib import Path

STATIC_PATH = "/telekom-festnetz"
CARD_PATH = f"{STATIC_PATH}/availability-card.js"
CARD_RESOURCE = f"{CARD_PATH}?v=0.11.0"
STATUS_RESOURCE = f"{STATIC_PATH}/status-card.js?v=0.11.0"
STATIC_DIR = Path(__file__).parent / "www"
CARD_FILE = STATIC_DIR / "availability-card.js"


async def async_setup_map_card(hass, frontend, static_path_config) -> None:
    """Register local assets once, not a panel or dashboard."""
    await hass.http.async_register_static_paths([
        static_path_config(STATIC_PATH, str(STATIC_DIR), False)
    ])
    frontend.add_extra_js_url(hass, CARD_RESOURCE)
    frontend.add_extra_js_url(hass, STATUS_RESOURCE)
