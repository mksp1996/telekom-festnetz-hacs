"""Postal-code and street suggestions from Telekom's public T-Map search."""
from dataclasses import dataclass
import re

import aiohttp

SEARCH_URL = "https://t-map.telekom.de/tmap2/coverage_checker/search/"


@dataclass(frozen=True)
class Suggestions:
    cities: tuple[str, ...] = ()
    streets: tuple[str, ...] = ()


def _text(value):
    return value.strip() if isinstance(value, str) else ""


def parse_suggestions(payload, postcode: str, city: str = "") -> Suggestions:
    """Keep only matching postal codes and deduplicate street/house results."""
    if not isinstance(payload, dict) or not isinstance(payload.get("features"), list):
        raise ValueError("Invalid address search response")
    cities = {}
    streets = {}
    for feature in payload["features"][:100]:
        if not isinstance(feature, dict) or not isinstance(feature.get("properties"), dict):
            continue
        props = feature["properties"]
        if _text(props.get("postcode")) != postcode:
            continue
        place = _text(props.get("city"))
        if not place:
            continue
        cities.setdefault(place.casefold(), place)
        if not city or place.casefold() == city.casefold():
            street = _text(props.get("street"))
            if street:
                streets.setdefault(street.casefold(), street)
    return Suggestions(
        tuple(sorted(cities.values(), key=str.casefold)),
        tuple(sorted(streets.values(), key=str.casefold)),
    )


async def async_lookup(session, postcode: str, city: str = "", prefix: str = "") -> Suggestions:
    """Look up only the submitted postal code, city and optional street prefix."""
    if not re.fullmatch(r"[0-9]{5}", postcode):
        raise ValueError("Invalid postal code")
    query = " ".join(filter(None, (postcode, city.strip(), prefix.strip())))
    async with session.get(
        SEARCH_URL, params={"type": "address", "q": query},
        timeout=aiohttp.ClientTimeout(total=10), allow_redirects=False,
    ) as response:
        if response.status != 200:
            raise ValueError("Address search unavailable")
        return parse_suggestions(await response.json(content_type=None), postcode, city)
