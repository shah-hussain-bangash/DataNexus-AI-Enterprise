import unittest
from scripts.powerbi_recent_panel import build


class RecentSnapshotPanelTests(unittest.TestCase):
    def test_missing_inputs_are_blank_and_visible(self):
        payload = {
            key: [] for key in (
                "seismic_recent_snapshot", "weather_recent", "coastal_recent",
                "river_recent", "energy_recent",
            )
        }
        rows = build(payload)
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(row["Reading"] is None and row["Status"] == "No snapshot" for row in rows))

    def test_published_reading_preserves_utc_time_and_units(self):
        payload = {
            "seismic_recent_snapshot": [], "weather_recent": [],
            "coastal_recent": [], "river_recent": [],
            "energy_recent": [
                {"demand_mw": 88072, "hour_ending_utc": "2026-11-29T05:00:00+00:00"},
            ],
        }
        row = build(payload)[-1]
        self.assertEqual(row, {
            "Domain": "Energy", "Reading": "88,072 MW",
            "Source UTC": "2026-11-29 05:00", "Status": "Published hourly CSV",
        })
