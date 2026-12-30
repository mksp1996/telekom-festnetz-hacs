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


    def test_existing_raw_bandwidth_converts_to_mbps(self):
        result = api.parse_availability({"maxDownstream": 6016, "maxUpstream": 2400})
        self.assertAlmostEqual(result.mbps("downstream"), 6.016)
        self.assertAlmostEqual(result.mbps("upstream"), 2.4)

    def test_fiber_recommendation_independent_of_dsl_and_legacy_zero(self):
        # Minimal synthetic fixture shaped like a successful live response.
        result = api.parse_availability({
            "maxDownstream": 250000, "maxUpstream": 40000,
            "fiberBandbreite": 0, "homespassedBandBreite": 0,
            "tmagic": {"status": "ready",
                       "ausbaudatumAnfang": {"year": 2026, "monthValue": 12, "dayOfMonth": 30},
                       "ausbaudatumEnde": {"year": 2027, "monthValue": 5, "dayOfMonth": 25}},
            "empfehlungen": {"empfehlung": [
                {"quelle": "hpac", "zmpproduktName": "SVDSL 250",
                 "maxDownloadKabel": 250000, "maxUploadKabel": 40000},
                {"quelle": "tmagic", "produktName": "MagentaZuhause 1.000",
                 "maxDownloadKabel": 1000000, "maxUploadKabel": 500000},
            ]},
        })
        self.assertTrue(result.fiber_offered)
        self.assertEqual(result.mbps("fiber_downstream"), 1000)
        self.assertEqual(result.mbps("fiber_upstream"), 500)
        self.assertEqual(result.mbps("downstream"), 250)
        self.assertEqual(result.fiber_status, "ready")
        self.assertEqual(result.fiber_build_start.isoformat(), "2026-12-30")
        self.assertEqual(result.fiber_build_end.isoformat(), "2027-05-25")

    def test_dsl_only_and_homes_passed_not_bookability(self):
        result = api.parse_availability({
            "maxDownstream": 250000, "maxUpstream": 40000,
            "fiberBandbreite": 0, "homespassedBandBreite": 1000000,
            "empfehlungen": {"empfehlung": [{"quelle": "hpac", "maxDownloadKabel": 250000}]},
            "tmagic": {"status": "homesPassed"},
        })
        self.assertFalse(result.fiber_offered)
        self.assertIsNone(result.fiber_downstream)
        self.assertIsNone(result.fiber_upstream)
        self.assertEqual(result.mbps("homes_passed_downstream"), 1000)
        self.assertEqual(result.fiber_status, "homes_passed")

    def test_missing_or_unrecognized_fiber_fields_remain_unknown(self):
        result = api.parse_availability({
            "maxDownstream": 1000000, "maxUpstream": 500000,
            "tmagic": {"status": "newStatus", "ausbaudatumEnde": {"year": 2027}},
        })
        self.assertIsNone(result.fiber_offered)
        self.assertIsNone(result.fiber_downstream)
        self.assertIsNone(result.fiber_upstream)
        self.assertIsNone(result.fiber_status)
        self.assertIsNone(result.fiber_build_end)

    def test_provider_error_not_zero(self):
        for key in ("erroneous", "unbekannterFehler", "validierungsFehler", "fehlerHausnummer"):
            with self.subTest(key=key), self.assertRaises(api.TelekomError):
                api.parse_availability({"maxDownstream": 0, "maxUpstream": 0, key: True})


    def test_preferred_fiber_rates(self):
        result = api.parse_availability({
            "maxDownstream": 250000, "maxUpstream": 40000,
            "fiberBandbreite": 0,
            "empfehlungen": {"empfehlung": [
                {"quelle": "tmagic", "maxDownloadKabel": 1000000, "maxUploadKabel": 500000},
            ]},
        })
        self.assertEqual(result.preferred_technology, "fiber")
        self.assertEqual(result.preferred_mbps("downstream"), 1000)
        self.assertEqual(result.preferred_mbps("upstream"), 500)

    def test_preferred_dsl_when_no_fiber_offer(self):
        result = api.parse_availability({
            "maxDownstream": 6016, "maxUpstream": 2400,
            "fiberBandbreite": 0, "homespassedBandBreite": 1000000,
            "empfehlungen": {"empfehlung": [{"quelle": "hpac"}]},
            "tmagic": {"status": "homesPassed"},
        })
        self.assertEqual(result.preferred_technology, "fixed_line")
        self.assertAlmostEqual(result.preferred_mbps("downstream"), 6.016)
        self.assertAlmostEqual(result.preferred_mbps("upstream"), 2.4)

    def test_missing_fiber_upload_never_mixes_dsl(self):
        result = api.parse_availability({
            "maxDownstream": 250000, "maxUpstream": 40000,
            "fiberBandbreite": 1000000,
        })
        self.assertEqual(result.preferred_technology, "fiber")
        self.assertEqual(result.preferred_mbps("downstream"), 1000)
        self.assertIsNone(result.preferred_mbps("upstream"))

    def test_unknown_fiber_still_reports_general_bandwidth(self):
        result = api.parse_availability({"maxDownstream": 6016, "maxUpstream": 2400})
        self.assertIsNone(result.fiber_offered)
        self.assertEqual(result.preferred_technology, "fixed_line")
        self.assertAlmostEqual(result.preferred_mbps("downstream"), 6.016)

    def test_no_offer(self):
        result = api.parse_availability({
            "maxDownstream": 0, "maxUpstream": 0,
            "fiberBandbreite": 0, "empfehlungen": {"empfehlung": []},
        })
        self.assertEqual(result.preferred_technology, "none")
        self.assertEqual(result.preferred_mbps("downstream"), 0)


    def test_pre_marketing_does_not_replace_dsl(self):
        result = api.parse_availability({
            "maxDownstream": 50000, "maxUpstream": 10000,
            "tmagic": {"status": "vvmOngoing"},
            "empfehlungen": {"empfehlung": [
                {"quelle": "tmagic", "maxDownloadKabel": 1000000, "maxUploadKabel": 500000},
            ]},
        })
        self.assertTrue(result.fiber_offered)
        self.assertEqual(result.preferred_technology, "fixed_line")
        self.assertEqual(result.preferred_mbps("downstream"), 50)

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
