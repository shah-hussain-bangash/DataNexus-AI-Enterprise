"""Verify that the tracked landing page binds all intended Power BI charts."""

from pathlib import Path
import json
import unittest

DASHBOARD = Path(__file__).resolve().parents[1] / "dashboards" / "powerbi"
PAGES = DASHBOARD / "DataNexus_EndToEnd.Report" / "definition" / "pages"
TABLES = DASHBOARD / "DataNexus_EndToEnd.SemanticModel" / "definition" / "tables"
EXPECTED = {
    "DataNexus_Daily_Trips": ("date", "Source Month Trips"),
    "MTA": ("provider_timestamp_utc", "Observed Entities"),
    "AviationDaily": ("date", "Local Aviation Events"),
    "SeismicEvents": ("date", "Seismic Events"),
    "WeatherDaily": ("date", "Average Maximum Celsius"),
    "CoastalHourly": ("date", "Mean Water Height Metres"),
    "RiverDaily": ("date", "Average Discharge CFS"),
    "EnergyHourly": ("date", "Average Hourly Demand MWh"),
    "PropertyDaily": ("date", "Dubai Sales Transactions (Local CSV)"),
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


class PowerBIAllDataPageTests(unittest.TestCase):
    def test_landing_page_uses_existing_date_axes_and_measures(self):
        metadata = read_json(PAGES / "pages.json")
        self.assertEqual(metadata["activePageName"], "allData")
        self.assertEqual(metadata["pageOrder"][0], "allData")
        self.assertEqual(len(metadata["pageOrder"]), len(set(metadata["pageOrder"])))

        all_data = PAGES / "allData"
        self.assertEqual(read_json(all_data / "page.json")["displayName"], "All data")
        bindings = {}
        for path in (all_data / "visuals").glob("*/visual.json"):
            visual = read_json(path)["visual"]
            if visual["visualType"] in {"textbox", "tableEx"}:
                continue
            with self.subTest(visual=path.parent.name):
                self.assertIn(visual["visualType"], {"lineChart", "clusteredColumnChart"})
                state = visual["query"]["queryState"]
                axis = state["Category"]["projections"][0]["field"]["Column"]
                measure = state["Y"]["projections"][0]["field"]["Measure"]
                table = axis["Expression"]["SourceRef"]["Entity"]
                self.assertEqual(measure["Expression"]["SourceRef"]["Entity"], table)
                self.assertNotIn(table, bindings)
                bindings[table] = (axis["Property"], measure["Property"])
                definition = (TABLES / f"{table}.tmdl").read_text(encoding="utf-8-sig")
                self.assertIn(f'column {axis["Property"]}\n', definition)
                self.assertIn(f"measure '{measure['Property']}' =", definition)
        self.assertEqual(bindings, EXPECTED)

    def test_taxi_chart_preserves_source_month_filter(self):
        model = (TABLES / "DataNexus_Daily_Trips.tmdl").read_text(encoding="utf-8-sig")
        self.assertIn(
            "measure 'Source Month Trips' = CALCULATE("
            "[Total Trips], KEEPFILTERS(DataNexus_Daily_Trips[within_source_month] = TRUE()))",
            model,
        )

    def test_recent_snapshot_panel_preserves_chart_layout(self):
        page = PAGES / "allData"
        panel = read_json(page / "visuals/a11da7a00e0000000000/visual.json")
        self.assertEqual(panel["visual"]["visualType"], "tableEx")
        columns = panel["visual"]["query"]["queryState"]["Values"]["projections"]
        self.assertEqual([c["queryRef"] for c in columns], [
            "RecentSnapshots.Domain", "RecentSnapshots.Reading",
            "RecentSnapshots.Source UTC", "RecentSnapshots.Status",
        ])
        height = read_json(page / "page.json")["height"]
        footer = read_json(page / "visuals/a11da7a00d0000000000/visual.json")
        # This minimum table height fits five rows in Power BI's Fit to page view.
        self.assertGreaterEqual(panel["position"]["height"], 305)
        self.assertLessEqual(panel["position"]["y"] + panel["position"]["height"], footer["position"]["y"])
        self.assertLessEqual(footer["position"]["y"] + footer["position"]["height"], height)
        for path in (page / "visuals").glob("*/visual.json"):
            visual = read_json(path)
            if visual["visual"]["visualType"] in {"lineChart", "clusteredColumnChart"}:
                self.assertLessEqual(visual["position"]["y"] + visual["position"]["height"], panel["position"]["y"])
