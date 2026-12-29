"""Offline tests for the provider response and input validation."""
import importlib.util
import pathlib
import sys
import unittest

spec = importlib.util.spec_from_file_location("telekom_api", pathlib.Path(__file__).parents[1] / "custom_components/telekom_festnetz/api.py")
api = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = api
spec.loader.exec_module(api)


class TestAvailability(unittest.TestCase):
    def test_numeric(self):
        result = api.parse_availability({"maxDownstream": "250000", "maxUpstream": 40000})
        self.assertEqual(result.downstream, 250000)
        self.assertEqual(result.upstream, 40000)
        self.assertIsNotNone(result.checked_at.tzinfo)

    def test_zero(self):
        self.assertEqual(api.parse_availability({"maxDownstream": 0, "maxUpstream": 0}).downstream, 0)

    def test_missing_fields(self):
        for value in (None, {}, [], {"maxDownstream": 10}):
            with self.subTest(value=value), self.assertRaises(api.TelekomError):
                api.parse_availability(value)

    def test_invalid_values(self):
        for value in (True, None, "NaN", float("inf"), -1, "unknown"):
            with self.subTest(value=value), self.assertRaises(api.TelekomError):
                api.parse_availability({"maxDownstream": value, "maxUpstream": 0})

    def test_error_response(self):
        with self.assertRaises(api.TelekomError):
            api.parse_availability({"error": "failed", "maxDownstream": 0, "maxUpstream": 0})

    def test_address(self):
        api.Address("01234", "Testort", "Teststraße", "1")
        with self.assertRaises(ValueError):
            api.Address("123", "Testort", "Teststraße", "1")
        with self.assertRaises(ValueError):
            api.Address("01234", "", "Teststraße", "1")

from unittest.mock import patch


class Response:
    def __init__(self, status, body=None):
        self.status = status
        self.body = body

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def text(self):
        return self.body

    async def json(self, **kwargs):
        return self.body


class Session:
    def __init__(self, first, second):
        self.first = first
        self.second = second
        self.posted = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    def get(self, *args, **kwargs):
        return self.first

    def post(self, url, *, data, **kwargs):
        self.posted = data
        return self.second


class TestRequest(unittest.IsolatedAsyncioTestCase):
    ADDRESS = api.Address("01234", "Testort", "Teststraße", "1")

    async def test_success(self):
        session = Session(Response(200, "false"), Response(200, {"maxDownstream": 100, "maxUpstream": 40}))
        with patch.object(api.aiohttp, "ClientSession", return_value=session):
            result = await api.async_check(self.ADDRESS)
        self.assertEqual(result.downstream, 100)
        self.assertEqual(session.posted["plz"], "01234")

    async def test_captcha_stops_post(self):
        session = Session(Response(200, "true"), None)
        with patch.object(api.aiohttp, "ClientSession", return_value=session), self.assertRaises(api.CaptchaRequired):
            await api.async_check(self.ADDRESS)
        self.assertIsNone(session.posted)

    async def test_http_failure(self):
        session = Session(Response(200, "false"), Response(503))
        with patch.object(api.aiohttp, "ClientSession", return_value=session), self.assertRaisesRegex(api.TelekomError, "503"):
            await api.async_check(self.ADDRESS)


if __name__ == "__main__":
    unittest.main()
