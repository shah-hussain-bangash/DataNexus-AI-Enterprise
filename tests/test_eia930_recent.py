from datetime import datetime, timedelta, timezone
from io import StringIO
import unittest

from scripts.ingest_eia930_recent import read_rows


NOW = datetime(2026, 11, 30, 8, tzinfo=timezone.utc)


def csv_fixture(missing=None):
    data = ["Balancing Authority,UTC Time at End of Hour,Demand (MW),Demand (MW) (Imputed)"]
    for hour in range(25, 0, -1):
        stamp = (NOW - timedelta(hours=hour)).strftime("%m/%d/%Y %I:%M:%S %p")
        raw = "" if hour == missing else str(80_000 + hour)
        data.append(f"PJM,{stamp},{raw},99999")
    return StringIO("\n".join(data))


class RecentEIA930Tests(unittest.TestCase):
    def test_uses_latest_24_reported_hours(self):
        rows = read_rows(csv_fixture(), NOW)
        self.assertEqual(len(rows), 24)
        self.assertEqual(rows[-1]["demand_mw"], 80_001)
        self.assertEqual(rows[-1]["hour_ending_utc"], "2026-11-30T07:00:00+00:00")

    def test_internal_gap_is_not_filled_from_imputation(self):
        with self.assertRaisesRegex(ValueError, "missing or duplicate"):
            read_rows(csv_fixture(missing=6), NOW)
