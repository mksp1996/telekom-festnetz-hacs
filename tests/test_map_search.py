"""Tests for the map address-search parser and fixed request endpoint."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, MagicMock

spec = importlib.util.spec_from_file_location(
    "telekom_map_search",
    Path(__file__).parents[1] / "custom_components/telekom_festnetz/map_search.py",
)
search = importlib.util.module_from_spec(spec)
spec.loader.exec_module(search)


def feature(coords, props):
    return {"geometry": {"type": "Point", "coordinates": coords}, "properties": props}


class TestMapSearch(unittest.IsolatedAsyncioTestCase):
    def test_parser(self):
        valid = feature([7.12817, 50.70804], {
            "street": "Teststraße", "housenumber": "1", "postcode": "12345",
            "city": "Teststadt", "id": "not-returned",
        })
        result = search.parse_map_results({"features": [
            valid, valid, feature([999, 51], {}), feature([True, 51], {}),
            feature([float("nan"), 51], {}), None,
        ]})
        self.assertEqual(result, [{"label": "Teststraße 1, 12345 Teststadt",
                                  "lat": 50.70804, "lon": 7.12817}])
        self.assertEqual(search.parse_map_results(None), [])
        self.assertEqual(search.parse_map_results({"features": "bad"}), [])

    async def test_fixed_endpoint_and_only_manual_query(self):
        session = MagicMock()
        response = AsyncMock()
        response.status = 200
        response.json.return_value = {"features": []}
        session.get.return_value.__aenter__.return_value = response
        self.assertEqual(await search.async_search_map(session, " Teststadt "), [])
        args, kwargs = session.get.call_args
        self.assertEqual(args[0], "https://t-map.telekom.de/tmap2/coverage_checker/search/")
        self.assertEqual(kwargs["params"], {"type": "address", "q": "Teststadt"})
        self.assertFalse(kwargs["allow_redirects"])
        response.status = 503
        with self.assertRaises(ValueError):
            await search.async_search_map(session, "Teststadt")
