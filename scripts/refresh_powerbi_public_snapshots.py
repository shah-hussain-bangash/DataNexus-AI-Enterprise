"""Fetch four public snapshots and build a verified local Power BI export."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
PUBLIC_FEEDS = (
    ("usgs", "ingest_usgs_recent.py", "--usgs-recent-dir"),
    ("weather", "ingest_nws_recent.py", "--nws-recent-dir"),
    ("coastal", "ingest_noaa_coastal_recent.py", "--coastal-recent-dir"),
    ("river", "ingest_usgs_river_recent.py", "--river-recent-dir"),
)


def recent_timestamps(path):
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    return {row["Domain"]: row["Source UTC"] for row in payload.get("recent_snapshots", [])}


def refresh(repo, output, energy_recent_dir):
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".powerbi-public-", dir=output.parent) as scratch:
        staging = Path(scratch)
        candidate = staging / "DataNexus_Overview_Data.json"
        overrides = []
        for name, script, option in PUBLIC_FEEDS:
            directory = staging / name
            subprocess.run([sys.executable, str(ROOT / "scripts" / script), "--execute",
                            "--output-dir", str(directory)], check=True)
            overrides.extend((option, str(directory)))

        subprocess.run([
            sys.executable, str(ROOT / "dashboards/powerbi/Update_DataNexus_Overview.py"),
            "--repo", str(repo.resolve()), "--output", str(candidate), "--require-chart-inputs",
            "--energy-recent-dir", str(energy_recent_dir.resolve()), *overrides,
        ], check=True)

        if output.exists():
            previous = recent_timestamps(output)
            incoming = recent_timestamps(candidate)
            older = sorted(domain for domain, stamp in previous.items() if incoming.get(domain, "") < stamp)
            if older:
                raise ValueError("The new export lacks a current reading for " + ", ".join(older))
        os.replace(candidate, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True, help="DataNexus checkout containing validated local history.")
    parser.add_argument("--output", type=Path, required=True, help="Local overview JSON file to update after verification.")
    parser.add_argument("--energy-recent-dir", type=Path, required=True,
                        help="Directory of validated recent EIA snapshots from ingest_eia930_recent.py.")
    args = parser.parse_args()
    try:
        refresh(args.repo, args.output, args.energy_recent_dir)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Power BI snapshot refresh rejected: {exc}\n")
    print("Verified overview written:", args.output)


if __name__ == "__main__":
    main()
