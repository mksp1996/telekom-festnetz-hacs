"""Authenticated, on-demand searches for the optional availability map."""
import aiohttp


def parse_map_results(payload):
    """Return bounded public search results without address identifiers."""
    if not isinstance(payload, dict) or not isinstance(payload.get("features"), list):
        return []
    results = []
    for feature in payload["features"][:20]:
        if not isinstance(feature, dict):
            continue
        geometry, props = feature.get("geometry"), feature.get("properties")
        if not isinstance(geometry, dict) or not isinstance(props, dict):
            continue
        coords = geometry.get("coordinates")
        if geometry.get("type") != "Point" or not isinstance(coords, list) or len(coords) != 2:
            continue
        lon, lat = coords
        if not all(type(v) in (float, int) for v in (lat, lon)):
            continue
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue
        def piece(key):
            value = props.get(key)
            return str(value)[:100] if isinstance(value, (str, int)) else ""
        street = " ".join(filter(None, (piece("street"), piece("housenumber"))))
        city = " ".join(filter(None, (piece("postcode"), piece("city"))))
        label = ", ".join(filter(None, (street, city))) or f"{lat:.5f}, {lon:.5f}"
        result = {"label": label, "lat": lat, "lon": lon}
        if result not in results:
            results.append(result)
    return results[:8]


async def async_search_map(session, query):
    """Send only the manually entered query to the fixed Telekom endpoint."""
    async with session.get(
        "https://t-map.telekom.de/tmap2/coverage_checker/search/",
        params={"type": "address", "q": query.strip()},
        timeout=aiohttp.ClientTimeout(total=10),
        allow_redirects=False,
    ) as response:
        if response.status != 200:
            raise ValueError("Telekom search unavailable")
        return parse_map_results(await response.json(content_type=None))
