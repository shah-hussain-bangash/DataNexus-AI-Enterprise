"""Regression coverage for replacing an existing verified Power BI export."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import refresh_powerbi_public_snapshots as refresh


class PowerBIPublicSnapshotTests(unittest.TestCase):
    def write_snapshot(self, path, timestamp):
        path.write_text(json.dumps({"recent_snapshots": [{"Domain": "Weather", "Source UTC": timestamp}]}),
                        encoding="utf-8")

    def test_failed_freshness_check_preserves_the_previous_export(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / "overview.json"
            self.write_snapshot(output, "2026-12-04 12:30")
            original = output.read_bytes()

            def stage_older_export(arguments, *, check):
                if "--require-chart-inputs" in arguments:
                    self.write_snapshot(Path(arguments[arguments.index("--output") + 1]), "2026-12-04 11:30")

            with patch.object(refresh.subprocess, "run", side_effect=stage_older_export):
                with self.assertRaisesRegex(ValueError, "current reading for Weather"):
                    refresh.refresh(Path(directory), output, Path(directory))
            self.assertEqual(output.read_bytes(), original)

    def test_verified_export_replaces_the_destination(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / "overview.json"
            self.write_snapshot(output, "2026-12-04 11:30")

            def stage_newer_export(arguments, *, check):
                if "--require-chart-inputs" in arguments:
                    self.write_snapshot(Path(arguments[arguments.index("--output") + 1]), "2026-12-04 12:30")

            with patch.object(refresh.subprocess, "run", side_effect=stage_newer_export) as run:
                refresh.refresh(Path(directory), output, Path(directory))
            self.assertEqual(run.call_count, 5)
            self.assertEqual(refresh.recent_timestamps(output), {"Weather": "2026-12-04 12:30"})

    def test_eia_csv_is_validated_and_supplied_to_the_strict_export(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "overview.json"
            csv = root / "EIA930_BALANCE_2026_Jul_Dec.csv"

            def stage_export(arguments, *, check):
                if "--require-chart-inputs" in arguments:
                    self.write_snapshot(Path(arguments[arguments.index("--output") + 1]), "2026-12-04 12:30")

            with patch.object(refresh.subprocess, "run", side_effect=stage_export) as run:
                refresh.refresh(root, output, energy_csv=csv)

            self.assertEqual(run.call_count, 6)
            eia_command = run.call_args_list[0].args[0]
            self.assertEqual(Path(eia_command[1]).name, "ingest_eia930_recent.py")
            self.assertEqual(eia_command[eia_command.index("--csv") + 1], str(csv.resolve()))
            staged_eia = eia_command[eia_command.index("--output-dir") + 1]
            exporter = run.call_args_list[-1].args[0]
            self.assertEqual(exporter[exporter.index("--energy-recent-dir") + 1], staged_eia)
