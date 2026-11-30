import unittest

from scripts.verify_powerbi_snapshot import DOMAINS, OVERVIEW_CHARTS, verify


class PowerBISnapshotVerificationTests(unittest.TestCase):
    def setUp(self):
        self.overview = {
            name: [{axis: "2026-11-01", value: "fixture-id" if value == "event_id" else 1}]
            for name, (axis, value) in OVERVIEW_CHARTS.items()
        }
        self.overview["domain_coverage"] = [
            {"Domain ID": domain, "Continuous Live Verified": False} for domain in DOMAINS
        ]
        self.taxi = {
            "stage": "local_historical_reporting_preview", "silver_rows": 2,
            "daily": [{"date": "2026-11-01", "trip_count": 2, "within_source_month": True}],
        }

    def test_reconciles_nine_chart_inputs(self):
        result = verify(self.overview, self.taxi)
        self.assertEqual((result["domain_count"], result["chart_count"]), (8, 9))
        self.assertEqual(result["charts"]["nyc_taxi"]["trip_count"], 2)
        self.assertEqual(result["continuous_domains_verified"], 0)

    def test_catches_blank_chart_and_unreconciled_taxi_total(self):
        self.taxi["silver_rows"] = 3
        with self.assertRaisesRegex(ValueError, "do not reconcile"):
            verify(self.overview, self.taxi)
        self.taxi["silver_rows"] = 2
        self.overview["weather_daily"][0]["tmax_c"] = None
        with self.assertRaisesRegex(ValueError, "weather_daily.*no values"):
            verify(self.overview, self.taxi)

    def test_distinguishes_numeric_zero_from_missing_data(self):
        self.overview["weather_daily"][0]["tmax_c"] = 0
        self.assertEqual(verify(self.overview, self.taxi)["charts"]["weather_daily"]["rows_with_chart_values"], 1)

    def test_keeps_out_of_month_trips_in_reconciliation_but_excludes_them_from_chart(self):
        self.taxi["silver_rows"] = 3
        self.taxi["daily"].append(
            {"date": "2002-12-31", "trip_count": 1, "within_source_month": False}
        )
        chart = verify(self.overview, self.taxi)["charts"]["nyc_taxi"]
        self.assertEqual((chart["rows"], chart["trip_count"]), (1, 2))
        self.assertEqual((chart["all_imported_trip_count"], chart["excluded_trip_count"]), (3, 1))
        self.assertEqual(chart["first_date"], "2026-11-01")
