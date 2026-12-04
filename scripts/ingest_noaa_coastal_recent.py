"""Acquire one NOAA CO-OPS observation at The Battery for local Power BI import."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode
from urllib.request import Request, urlopen


STATION = "8518750"
DATUM = "MLLW"
ROOT = Path("data/dev/noaa_coastal_recent")
MAX_AGE_SECONDS = 3600
MAX_RESPONSE_BYTES = 20_000
URL = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?" + urlencode({
    "date": "latest", "station": STATION, "product": "water_level", "datum": DATUM,
    "time_zone": "gmt", "units": "metric", "application": "DataNexus", "format": "json",
})


def normalize(payload, retrieved):
    if not isinstance(payload, dict) or "error" in payload:
        raise ValueError("NOAA returned an invalid or error response")
    metadata = payload.get("metadata")
    if not isinstance(metadata, dict) or str(metadata.get("id")) != STATION:
        raise ValueError("Unexpected NOAA station")
    rows = payload.get("data")
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        raise ValueError("Expected exactly one NOAA water-level observation")
    row = rows[0]
    if retrieved.tzinfo is None or not isinstance(row.get("t"), str):
        raise ValueError("Missing NOAA UTC timestamps")
    observed = datetime.strptime(row["t"], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
    age = (retrieved - observed).total_seconds()
    if observed.minute % 6 or not -60 <= age <= MAX_AGE_SECONDS:
        raise ValueError("NOAA observation is stale, future-dated, or off cadence")

    try:
        height = float(row["v"])
        sigma = float(row["s"]) if row.get("s") not in (None, "") else None
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Invalid NOAA water-level measurement") from exc
    if not math.isfinite(height) or not -15 <= height <= 25:
        raise ValueError("NOAA height outside supported bounds")
    if sigma is not None and (not math.isfinite(sigma) or sigma < 0):
        raise ValueError("Invalid NOAA sigma")

    quality = {"p": "Preliminary", "v": "Verified"}.get(row.get("q"))
    flags = row.get("f")
    if quality is None or not isinstance(flags, str) or not re.fullmatch(r"[0-9]+,[01],[01],[01]", flags):
        raise ValueError("Invalid NOAA quality code or flags")
    return {
        "station_id": STATION, "time_utc": observed.isoformat(), "height_m": height,
        "sigma_m": sigma, "datum": DATUM, "quality_status": quality, "quality_flags": flags,
    }


def fetch(folder=ROOT, opener=urlopen):
    request = Request(URL, headers={"User-Agent": "DataNexus-AI-Enterprise/0.1", "Accept": "application/json"})
    with opener(request, timeout=25) as response:
        raw = response.read(MAX_RESPONSE_BYTES + 1)
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ValueError("NOAA response too large")
    retrieved = datetime.now(timezone.utc)
    raw_text = raw.decode("utf-8")
    result = {
        "url": URL, "retrieved_at_utc": retrieved.isoformat(),
        "raw_sha256": hashlib.sha256(raw).hexdigest(), "raw": raw_text,
        "observation": normalize(json.loads(raw_text), retrieved), "continuous": False,
    }
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    output = folder / ("coastal-latest-" + retrieved.strftime("%Y%m%dT%H%M%S%fZ") + ".json")
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, prefix=".coastal-", delete=False) as stream:
        staged = Path(stream.name)
        try:
            json.dump(result, stream, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            staged.unlink(missing_ok=True)
            raise
    try:
        os.link(staged, output)
    finally:
        staged.unlink(missing_ok=True)
    return result


def load(folder=ROOT):
    records = map(load_snapshot, Path(folder).glob("coastal-latest-*.json"))
    return max(records, key=lambda item: (datetime.fromisoformat(item["observation"]["time_utc"]),
                                          datetime.fromisoformat(item["retrieved_at_utc"])), default=None)


def load_snapshot(path):
    if path.is_symlink() or path.stat().st_size > 100_000:
        raise ValueError("Unsafe NOAA snapshot file")
    result = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(result, dict) or result.get("url") != URL or result.get("continuous") is not False:
        raise ValueError("Unexpected NOAA snapshot provenance")
    raw = result["raw"].encode("utf-8")
    if len(raw) > MAX_RESPONSE_BYTES or hashlib.sha256(raw).hexdigest() != result["raw_sha256"]:
        raise ValueError("NOAA source checksum does not match")
    checked = normalize(json.loads(raw), datetime.fromisoformat(result["retrieved_at_utc"]))
    if checked != result.get("observation"):
        raise ValueError("Stored NOAA observation does not match the source")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--output-dir", type=Path, default=ROOT)
    args = parser.parse_args()
    if args.execute:
        result = fetch(args.output_dir)
        print(json.dumps(result["observation"], indent=2))
    else:
        print(json.dumps({"mode": "plan", "url": URL, "writes": False}, indent=2))


if __name__ == "__main__":
    main()
