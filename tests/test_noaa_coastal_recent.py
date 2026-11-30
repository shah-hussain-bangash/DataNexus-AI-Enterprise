from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.ingest_noaa_coastal_recent import fetch, load, normalize


def payload(stamp):
    return {
        "metadata": {"id": "8518750"},
        "data": [{"t": stamp.strftime("%Y-%m-%d %H:%M"), "v": "1.299", "s": "0.023", "f": "0,0,0,0", "q": "p"}],
    }


class RecentNOAACoastalTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.stamp = self.now.replace(minute=self.now.minute // 6 * 6, second=0, microsecond=0)

    def test_round_trips_observation_and_rejects_changed_record(self):
        with TemporaryDirectory() as folder:
            result = fetch(folder, opener=lambda *args, **kwargs: io.BytesIO(json.dumps(payload(self.stamp)).encode()))
            self.assertEqual(result["observation"]["quality_status"], "Preliminary")
            self.assertEqual(result["observation"]["height_m"], 1.299)
            self.assertEqual(load(folder), result)
            path = next(Path(folder).glob("coastal-latest-*.json"))
            result["observation"]["height_m"] = 9
            path.write_text(json.dumps(result), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "does not match"):
                load(folder)

    def test_rejects_stale_and_invalid_quality(self):
        with self.assertRaisesRegex(ValueError, "stale"):
            normalize(payload(self.stamp - timedelta(hours=2)), self.now)
        data = payload(self.stamp)
        data["data"][0]["f"] = "0,0,9,0"
        with self.assertRaisesRegex(ValueError, "quality"):
            normalize(data, self.now)
