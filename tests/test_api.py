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


    def test_tmap_exact_kls_projection(self):
        payload = {"features": [
            {"properties": {"id": "456"}, "geometry": {"type": "Point", "coordinates": [8, 50]}},
            {"properties": {"id": "123"}, "geometry": {"type": "Point", "coordinates": [7, 51]}},
        ]}
        x, y = api._tmap_coordinates(payload, "123")
        self.assertAlmostEqual(x, 779236.43555, places=2)
        self.assertAlmostEqual(y, 6621293.72274, places=2)
        self.assertIsNone(api._tmap_coordinates(payload, "999"))
        self.assertIsNone(api._kls_identifier(True))

    def test_tmap_maximum_available_fiber_and_no_mobile_mix(self):
        products = {"products": [
            {"type": "AVAILABLE_FIBER", "displayStatus": "AVAILABLE", "hybrid": False,
             "speed": {"download": {"fixedline": 1000000}, "upload": {"fixedline": 500000}}},
            {"type": "AVAILABLE_FIBER", "displayStatus": "AVAILABLE", "hybrid": False,
             "speed": {"download": {"fixedline": 2000000}, "upload": {"fixedline": 1000000}}},
            {"type": "AVAILABLE_FIBER", "displayStatus": "PLANNED",
             "speed": {"download": {"fixedline": 5000000}, "upload": {"fixedline": 5000000}}},
            {"type": "AVAILABLE_FIBER", "displayStatus": "AVAILABLE", "hybrid": True,
             "speed": {"download": {"fixedline": 5000000}, "upload": {"fixedline": 5000000}}},
        ]}
        self.assertEqual(api._tmap_fiber_rates(products), (2000000, 1000000))
        ace = api.parse_availability({
            "maxDownstream": 250000, "maxUpstream": 40000,
            "empfehlungen": {"empfehlung": [{"quelle": "tmagic", "maxDownloadKabel": 1000000,
                                             "maxUploadKabel": 500000}]},
        })
        result = api._merge_tmap(ace, api._tmap_fiber_rates(products))
        self.assertEqual(result.preferred_mbps("downstream"), 2000)
        self.assertEqual(result.preferred_mbps("upstream"), 1000)
        self.assertEqual(result.fiber_source, "tmap")
        self.assertEqual(result.tmap_status, "ok")

    def test_tmap_does_not_infer_fiber_from_maxspeed_or_unavailable_offer(self):
        no_offer = {"maxSpeed": {"available": 2000000}, "products": [
            {"type": "AVAILABLE_FIBER", "displayStatus": "UNAVAILABLE",
             "speed": {"download": {"fixedline": 2000000}, "upload": {"fixedline": 1000000}}}
        ]}
        self.assertIsNone(api._tmap_fiber_rates(no_offer))
        data = api.parse_availability({"maxDownstream": 100000, "maxUpstream": 20000})
        self.assertEqual(api._merge_tmap(data, None).preferred_mbps("downstream"), 100)

    def test_tmap_2g_missing_upload_no_cross_tariff_mix(self):
        ace = api.parse_availability({
            "maxDownstream": 250000, "maxUpstream": 40000,
            "empfehlungen": {"empfehlung": [{"quelle": "tmagic", "maxDownloadKabel": 1000000,
                                             "maxUploadKabel": 500000}]},
        })
        result = api._merge_tmap(ace, (2000000, None))
        self.assertEqual(result.preferred_mbps("downstream"), 2000)
        self.assertIsNone(result.preferred_mbps("upstream"))

    def test_tmap_lower_speed_does_not_replace_ace(self):
        ace = api.parse_availability({"maxDownstream": 0, "maxUpstream": 0,
            "empfehlungen": {"empfehlung": [{"quelle": "tmagic", "maxDownloadKabel": 2000000,
                                             "maxUploadKabel": 1000000}]}})
        result = api._merge_tmap(ace, (1000000, 500000))
        self.assertEqual(result.preferred_mbps("downstream"), 2000)
        self.assertEqual(result.fiber_source, "ace")

    def test_known_planned_phase(self):
        result = api.parse_availability({"maxDownstream": 50000, "maxUpstream": 10000,
            "tmagic": {"status": "planned"},
            "empfehlungen": {"empfehlung": [{"quelle": "tmagic", "maxDownloadKabel": 1000000}]}})
        self.assertEqual(result.fiber_status, "planning")
        self.assertEqual(result.preferred_technology, "fixed_line")

    def test_regio_recommendations_take_precedence_over_slower_dsl(self):
        result = api.parse_availability({
            "maxDownstream": 16000, "maxUpstream": 2400,
            "fiberBandbreite": 0, "wholebuyBandBreite": 100000,
            "empfehlungen": {"empfehlung": [
                {"quelle": "hpac", "produktName": "MagentaZuhause S", "maxDownloadKabel": 16000, "maxUploadKabel": 2400},
                {"quelle": "wholebuy", "produktName": "MagentaZuhause M Regio", "maxDownloadKabel": 50000, "maxUploadKabel": 10000},
                {"quelle": "wholebuy", "produktName": "MagentaZuhause L Regio", "maxDownloadKabel": 100000, "maxUploadKabel": 40000,
                 "carrier": {"name": "EWE TEL GmbH"}, "isRegioPreis": False},
            ]},
        })
        self.assertEqual(result.preferred_technology, "regio")
        self.assertEqual(result.preferred_mbps("downstream"), 100)
        self.assertEqual(result.preferred_mbps("upstream"), 40)
        self.assertEqual(result.regio_tariff, "MagentaZuhause L Regio")
        self.assertEqual(result.regio_carrier, "EWE TEL GmbH")
        self.assertTrue(result.regio_offered)
        self.assertFalse(result.fiber_offered)

    def test_regio_missing_upload_never_mixes_other_tariff(self):
        data = api.parse_availability({
            "maxDownstream": 100000, "maxUpstream": 40000,
            "wholebuyBandBreite": 250000,
            "empfehlungen": {"empfehlung": [
                {"quelle": "wholebuy", "produktName": "MagentaZuhause L Regio", "maxDownloadKabel": 100000, "maxUploadKabel": 40000},
                {"quelle": "wholebuy", "produktName": "MagentaZuhause XL Regio", "maxDownloadKabel": 250000},
            ]},
        })
        self.assertEqual(data.preferred_mbps("downstream"), 250)
        self.assertIsNone(data.preferred_mbps("upstream"))

    def test_wholebuy_bandwidth_without_tariff_is_not_guessed(self):
        data = api.parse_availability({"maxDownstream": 0, "maxUpstream": 0, "wholebuyBandBreite": 50000})
        self.assertEqual(data.preferred_technology, "regio")
        self.assertEqual(data.preferred_mbps("downstream"), 50)
        self.assertIsNone(data.preferred_mbps("upstream"))
        self.assertIsNone(data.regio_tariff)

    def test_regional_price_does_not_imply_regio(self):
        data = api.parse_availability({"maxDownstream": 250000, "maxUpstream": 40000,
            "wholebuyBandBreite": 0, "empfehlungen": {"empfehlung": [
                {"quelle": "hpac", "produktName": "MagentaZuhause XL", "isRegioPreis": True},
            ]}})
        self.assertFalse(data.regio_offered)
        self.assertEqual(data.preferred_technology, "fixed_line")

    def test_fiber_priority_and_faster_dsl(self):
        for tech, downstream, fiber in (("fiber", 16000, 1000000), ("fixed_line", 250000, 0), ("fixed_line", 100000, 0)):
            data = api.parse_availability({
                "maxDownstream": downstream, "maxUpstream": 40000, "fiberBandbreite": fiber,
                "wholebuyBandBreite": 100000, "empfehlungen": {"empfehlung": [
                    {"quelle": "wholebuy", "produktName": "MagentaZuhause L Regio", "maxDownloadKabel": 100000, "maxUploadKabel": 40000},
                ]},
            })
            self.assertEqual(data.preferred_technology, tech)
            self.assertTrue(data.regio_offered)

    def test_tmap_regio_only_explicitly_available_nonhybrid(self):
        products = {"products": [
            {"type": "AVAILABLE_COPPER", "displayStatus": "AVAILABLE", "name": "MagentaZuhause L (Regio)", "hybrid": False,
             "speed": {"download": {"fixedline": 100000}, "upload": {"fixedline": 40000}}},
            {"type": "AVAILABLE_COPPER", "displayStatus": "AVAILABLE", "name": "MagentaZuhause XL", "speed": {"download": {"fixedline": 250000}}},
            {"type": "AVAILABLE_COPPER", "displayStatus": "PLANNED", "name": "MagentaZuhause XL Regio", "speed": {"download": {"fixedline": 250000}}},
            {"type": "AVAILABLE_COPPER", "displayStatus": "AVAILABLE", "name": "MagentaZuhause Regio Hybrid", "hybrid": True, "speed": {"download": {"fixedline": 500000}}},
        ]}
        offer = api._tmap_regio_offer(products)
        self.assertEqual(offer, (100000, 40000, "MagentaZuhause L (Regio)"))
        ace = api.parse_availability({"maxDownstream": 16000, "maxUpstream": 2400})
        result = api._merge_tmap_regio(api._merge_tmap(ace, None), offer)
        self.assertEqual(result.preferred_technology, "regio")
        self.assertEqual(result.regio_source, "tmap")
        self.assertEqual(result.tmap_status, "regio_ok")
        self.assertEqual(result.preferred_mbps("upstream"), 40)
        self.assertTrue(result.tmap_regio_available)

    def test_tmap_regio_equal_preserves_carrier_and_faster_no_mix(self):
        ace = api.parse_availability({"maxDownstream": 16000, "maxUpstream": 2400,
            "empfehlungen": {"empfehlung": [{"quelle": "wholebuy", "produktName": "MagentaZuhause L Regio",
                "maxDownloadKabel": 100000, "maxUploadKabel": 40000, "carrier": {"name": "Testnetz"}}]}})
        same = api._merge_tmap_regio(ace, (100000, 40000, "MagentaZuhause L (Regio)"))
        self.assertEqual(same.regio_carrier, "Testnetz")
        self.assertEqual(same.regio_source, "ace")
        faster = api._merge_tmap_regio(ace, (250000, None, "MagentaZuhause XL (Regio)"))
        self.assertEqual(faster.preferred_mbps("downstream"), 250)
        self.assertIsNone(faster.preferred_mbps("upstream"))
        self.assertIsNone(faster.regio_carrier)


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


class MultiSession(Session):
    def __init__(self, search_response, products_response):
        super().__init__(Response(200, "false"), Response(200, {
            "klsid": 123, "maxDownstream": 250000, "maxUpstream": 40000,
            "empfehlungen": {"empfehlung": [{"quelle": "tmagic", "maxDownloadKabel": 1000000,
                                             "maxUploadKabel": 500000}]},
        }))
        self.search_response = search_response
        self.products_response = products_response
        self.product_params = None

    def get(self, url, **kwargs):
        if url.endswith("search/"):
            return self.search_response
        if url.endswith("hpac/"):
            self.product_params = kwargs["params"]
            return self.products_response
        return super().get(url, **kwargs)


class TestFullTmapRequest(unittest.IsolatedAsyncioTestCase):
    ADDRESS = api.Address("01234", "Testort", "Teststraße", "1")
    SEARCH = {"features": [{"properties": {"id": "123"},
                            "geometry": {"type": "Point", "coordinates": [7, 51]}}]}
    PRODUCTS = {"products": [{"type": "AVAILABLE_FIBER", "displayStatus": "AVAILABLE",
                               "speed": {"download": {"fixedline": 2000000},
                                         "upload": {"fixedline": 1000000}}}]}

    async def test_complete_regio_lookup(self):
        session = MultiSession(Response(200, self.SEARCH), Response(200, {"products": [
            {"type": "AVAILABLE_COPPER", "displayStatus": "AVAILABLE", "name": "MagentaZuhause L (Regio)",
             "speed": {"download": {"fixedline": 100000}, "upload": {"fixedline": 40000}}}
        ]}))
        session.second = Response(200, {"klsid": 123, "maxDownstream": 16000, "maxUpstream": 2400})
        with patch.object(api.aiohttp, "ClientSession", return_value=session):
            result = await api.async_check(self.ADDRESS)
        self.assertEqual(result.preferred_technology, "regio")
        self.assertEqual(result.preferred_mbps("downstream"), 100)
        self.assertEqual(result.preferred_mbps("upstream"), 40)
        self.assertEqual(session.product_params["klsId"], "123")

    async def test_complete_2g_lookup(self):
        session = MultiSession(Response(200, self.SEARCH), Response(200, self.PRODUCTS))
        with patch.object(api.aiohttp, "ClientSession", return_value=session):
            result = await api.async_check(self.ADDRESS)
        self.assertEqual(result.preferred_mbps("downstream"), 2000)
        self.assertEqual(result.preferred_mbps("upstream"), 1000)
        self.assertEqual(session.product_params["klsId"], "123")

    async def test_different_address_never_used(self):
        session = MultiSession(Response(200, {"features": [{"properties": {"id": "999"},
                               "geometry": {"type": "Point", "coordinates": [7, 51]}}]}),
                               Response(200, self.PRODUCTS))
        with patch.object(api.aiohttp, "ClientSession", return_value=session):
            result = await api.async_check(self.ADDRESS)
        self.assertEqual(result.preferred_mbps("downstream"), 1000)
        self.assertEqual(result.tmap_status, "no_exact_address")
        self.assertIsNone(session.product_params)

    async def test_tmap_http_error_retains_ace(self):
        session = MultiSession(Response(200, self.SEARCH), Response(503))
        with patch.object(api.aiohttp, "ClientSession", return_value=session):
            result = await api.async_check(self.ADDRESS)
        self.assertEqual(result.preferred_mbps("downstream"), 1000)
        self.assertEqual(result.tmap_status, "products_http_503")


if __name__ == "__main__":
    unittest.main()
