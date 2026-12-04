from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import ingest_eia930_recent as energy


class RecentEnergyTests(unittest.TestCase):
    def test_late_import_of_older_file_and_failed_publish_preserve_newer_hours(self):
        latest = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) - timedelta(hours=1)
        with TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = folder / "EIA930_BALANCE_2026_Jul_Dec.csv"
            snapshots = folder / "snapshots"
            for end in (latest, latest - timedelta(days=1)):
                hours = [end - timedelta(hours=offset) for offset in range(23, -1, -1)]
                source.write_text("Balancing Authority,UTC Time at End of Hour,Demand (MW)\n" + "\n".join(
                    f"PJM,{hour:%m/%d/%Y %I:%M:%S %p},90000" for hour in hours), encoding="utf-8")
                energy.import_csv(source, snapshots)
            expected = energy.load(snapshots)
            self.assertEqual(expected["records"][-1]["hour_ending_utc"], latest.isoformat())
            before = {path.name: path.read_bytes() for path in snapshots.iterdir()}
            with patch.object(energy.os, "link", side_effect=OSError("synthetic interrupted publish")):
                with self.assertRaisesRegex(OSError, "interrupted publish"):
                    energy.import_csv(source, snapshots)
            self.assertEqual({path.name: path.read_bytes() for path in snapshots.iterdir()}, before)
            self.assertEqual(energy.load(snapshots), expected)
