from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.ingest_usgs_river_recent import fetch, load, normalize


def payload(stamp):
    return {
        "type": "FeatureCollection", "numberReturned": 1,
        "features": [{"type": "Feature", "properties": {
            "monitoring_location_id": "USGS-01491000", "parameter_code": "00060",
            "statistic_id": "00011", "time_series_id": "series1", "time": stamp.isoformat(),
            "value": "121", "unit_of_measure": "ft^3/s",
            "approval_status": "Provisional", "qualifier": None,
        }}],
    }


class RecentUSGSRiverTests(unittest.TestCase):
    def test_round_trips_provider_status_and_rejects_altered_reading(self):
        with TemporaryDirectory() as folder:
            result = fetch(folder, opener=lambda *args, **kwargs: io.BytesIO(
                json.dumps(payload(datetime.now(timezone.utc))).encode()
            ))
            self.assertEqual(result["observation"]["discharge_cfs"], 121)
            self.assertEqual(result["observation"]["approval_status"], "Provisional")
            self.assertEqual(load(folder), result)
            path = next(Path(folder).glob("river-latest-*.json"))
            result["observation"]["discharge_cfs"] = 140
            path.write_text(json.dumps(result), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "does not match"):
                load(folder)

    def test_rejects_stale_readings_and_multiple_series(self):
        now = datetime.now(timezone.utc)
        with self.assertRaisesRegex(ValueError, "stale"):
            normalize(payload(now - timedelta(hours=4)), now)
        response = payload(now)
        response["features"] *= 2
        with self.assertRaisesRegex(ValueError, "exactly one"):
            normalize(response, now)
