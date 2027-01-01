from dataclasses import replace
import unittest
from test_api import api


class TestTariffs(unittest.TestCase):
    def test_explicit_ace_offers_no_invented_rates(self):
        data = api.parse_availability({
            "maxDownstream": 100000, "maxUpstream": 40000,
            "empfehlungen": {"empfehlung": [
                {"quelle": "hpac", "produktName": "MagentaZuhause L", "maxDownloadKabel": 100000, "maxUploadKabel": 40000},
                {"quelle": "wholebuy", "produktName": "Regio L", "maxDownloadKabel": 100000, "carrier": {"name": "Partner"}},
                {"quelle": "tmagic", "produktName": "Glasfaser 1.000", "maxDownloadKabel": 1000000, "maxUploadKabel": 500000},
                {"quelle": "interessenten", "produktName": "Glasfaser 2.000"},
                {"quelle": "hpac", "produktName": "Hybrid"},
            ]},
        })
        self.assertEqual(len(data.tariffs), 3)
        self.assertTrue(data.tariff_list_reported)
        self.assertEqual(data.availability_status, "offer_reported")
        regio = next(t for t in data.tariffs if t.technology == "regio")
        self.assertEqual(regio.attributes()["download_mbit_s"], 100)
        self.assertIsNone(regio.attributes()["upload_mbit_s"])
        self.assertEqual(regio.carrier, "Partner")

    def test_tmap_explicit_offer_and_dedup(self):
        data = api.parse_availability({
            "maxDownstream": 0, "maxUpstream": 0,
            "empfehlungen": {"empfehlung": [{"quelle": "tmagic", "produktName": "Glasfaser 1.000",
                                             "maxDownloadKabel": 1000000, "maxUploadKabel": 500000}]},
        })
        def product(name, status, down, up):
            return {"name":name, "type":"AVAILABLE_FIBER", "displayStatus":status,
                    "speed":{"download":{"fixedline":down}, "upload":{"fixedline":up}}}
        payload = {"products": [
            product("Glasfaser 1.000","AVAILABLE",1000000,500000),
            product("Glasfaser 2.000","AVAILABLE",2000000,1000000),
            product("Glasfaser 5.000","INTEREST",5000000,1000000),
        ]}
        merged = api._merge_tmap(data, api._tmap_fiber_rates(payload))
        merged = replace(merged, tariffs=api._combine_tariffs(merged.tariffs, api._tmap_tariffs(payload)))
        self.assertEqual(merged.availability_status, "available_reported")
        self.assertEqual(merged.fiber_availability_status, "available_reported")
        self.assertEqual([t.attributes()["download_mbit_s"] for t in merged.tariffs], [2000,1000])
        self.assertTrue(all(t.status == "available_reported" for t in merged.tariffs))

    def test_planning_separate_from_dsl(self):
        data = api.parse_availability({"maxDownstream": 250000, "maxUpstream": 40000,
                                       "tmagic":{"status":"vvmOngoing"}})
        self.assertEqual(data.preferred_technology, "fixed_line")
        self.assertEqual(data.availability_status, "offer_reported")
        self.assertEqual(data.fiber_availability_status, "pre_marketing")
        self.assertFalse(data.tariff_list_reported)
        self.assertEqual(data.tariffs, ())

    def test_bad_tariffs_ignored(self):
        self.assertEqual(api._tmap_tariffs({"products":[None, {}, {"name":"Fake","type":"INTEREST","displayStatus":"AVAILABLE"}]}), [])
        self.assertEqual(api._ace_tariffs([None, {}, {"quelle":"unknown","produktName":"Random"}]), ())
