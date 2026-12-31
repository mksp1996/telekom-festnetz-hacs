"""Offline tests for the address lookup and strict filtering."""
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import AsyncMock, MagicMock

spec = importlib.util.spec_from_file_location(
    "telekom_address_lookup",
    Path(__file__).parents[1] / "custom_components/telekom_festnetz/address_lookup.py",
)
lookup = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = lookup
spec.loader.exec_module(lookup)


def feature(postcode, city, street, house="1"):
    return {"properties": {"postcode": postcode, "city": city, "street": street,
                           "housenumber": house, "id": "not-exposed"}}


class TestAddressLookup(unittest.IsolatedAsyncioTestCase):
    def test_exact_postcode_and_distinct_cities(self):
        result = lookup.parse_suggestions({"features": [
            feature("01234", "Ort B", "Bergstraße"),
            feature("01234", "Ort A", "Ahornweg"),
            feature("01234", "Ort A", "Ahornweg", "2"),
            feature("01235", "Anderer Ort", "Andere Straße"),
            feature("01234", "ort a", "ahornweg"),
            None,
        ]}, "01234")
        self.assertEqual(result.cities, ("Ort A", "Ort B"))
        self.assertEqual(result.streets, ("Ahornweg", "Bergstraße"))

    def test_selected_city_filters_streets(self):
        result = lookup.parse_suggestions({"features": [
            feature("53113", "Bonn", "Friedrich-Ebert-Allee"),
            feature("53113", "Bonn", "Friedrich-Wilhelm-Str."),
            feature("53113", "Anderer Ort", "Andere Straße"),
            feature("53111", "Bonn", "Andere Straße"),
        ]}, "53113", "bonn")
        self.assertEqual(result.streets, ("Friedrich-Ebert-Allee", "Friedrich-Wilhelm-Str."))

    def test_empty_and_malformed_results(self):
        self.assertEqual(lookup.parse_suggestions({"features": []}, "01234"), lookup.Suggestions())
        with self.assertRaises(ValueError):
            lookup.parse_suggestions({}, "01234")

    async def test_query_only_public_endpoint(self):
        session = MagicMock()
        response = AsyncMock(status=200)
        response.json.return_value = {"features": [feature("53113", "Bonn", "Friedrich-Ebert-Allee")]}
        session.get.return_value.__aenter__.return_value = response
        result = await lookup.async_lookup(session, "53113", "Bonn", "Fried")
        self.assertEqual(result.streets, ("Friedrich-Ebert-Allee",))
        args, kwargs = session.get.call_args
        self.assertEqual(args[0], lookup.SEARCH_URL)
        self.assertEqual(kwargs["params"], {"type": "address", "q": "53113 Bonn Fried"})
        self.assertFalse(kwargs["allow_redirects"])
        with self.assertRaises(ValueError):
            await lookup.async_lookup(session, "1234")
        response.status = 503
        with self.assertRaises(ValueError):
            await lookup.async_lookup(session, "53113")
