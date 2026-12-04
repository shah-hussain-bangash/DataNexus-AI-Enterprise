from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import ingest_noaa_coastal_recent as coastal
import ingest_usgs_river_recent as river


def coastal_payload(stamp):
    return {"metadata": {"id": coastal.STATION}, "data": [
        {"t": stamp.strftime("%Y-%m-%d %H:%M"), "v": "1.2", "s": "0.02", "q": "p", "f": "1,0,0,0"}
    ]}


def river_payload(stamp):
    return {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {
        "monitoring_location_id": river.SITE, "parameter_code": river.PARAMETER, "statistic_id": "00011",
        "time": stamp.isoformat(), "value": "58.8", "unit_of_measure": "ft3/s", "time_series_id": "synthetic-series",
        "approval_status": "Provisional", "qualifier": None,
    }}]}


class RecentWaterSnapshots(unittest.TestCase):
    def test_older_provider_response_and_failed_updates_keep_the_newest_snapshot(self):
        now = datetime.now(timezone.utc)
        newer = now.replace(minute=now.minute - now.minute % 6, second=0, microsecond=0) - timedelta(minutes=6)
        older = newer - timedelta(minutes=6)

        def network_failure(*args, **kwargs):
            raise URLError("synthetic outage")

        for collector, provider in ((coastal, coastal_payload), (river, river_payload)):
            with self.subTest(collector=collector.__name__), tempfile.TemporaryDirectory() as temporary:
                folder = Path(temporary)
                for stamp in (newer, older):
                    raw = json.dumps(provider(stamp)).encode()
                    collector.fetch(folder, opener=lambda *args, **kwargs: io.BytesIO(raw))
                saved = {item.name: item.read_bytes() for item in folder.iterdir()}
                self.assertEqual(collector.load(folder)["observation"]["time_utc"], newer.isoformat())

                with self.assertRaises(URLError):
                    collector.fetch(folder, opener=network_failure)
                with patch.object(collector.os, "link", side_effect=OSError("synthetic interrupted publish")):
                    with self.assertRaisesRegex(OSError, "interrupted publish"):
                        collector.fetch(folder, opener=lambda *args, **kwargs: io.BytesIO(raw))
                self.assertEqual({item.name: item.read_bytes() for item in folder.iterdir()}, saved)
                self.assertEqual(collector.load(folder)["observation"]["time_utc"], newer.isoformat())
