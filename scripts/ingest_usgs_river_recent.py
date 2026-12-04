"""Acquire one official instantaneous USGS streamflow observation."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode
from urllib.request import Request, urlopen


SITE = "USGS-01491000"
PARAMETER = "00060"
ROOT = Path("data/dev/usgs_river_recent")
MAX_AGE_SECONDS = 3 * 3600
MAX_RESPONSE_BYTES = 100_000
URL = "https://api.waterdata.usgs.gov/ogcapi/v1/collections/latest-continuous/items?" + urlencode({
    "f": "json", "monitoring_location_id": SITE, "parameter_code": PARAMETER, "limit": 10,
})


def normalize(payload, retrieved):
    if not isinstance(payload, dict) or payload.get("type") != "FeatureCollection":
        raise ValueError("Unexpected USGS response type")
    features = payload.get("features")
    if not isinstance(features, list) or len(features) != 1:
        raise ValueError("Expected exactly one USGS discharge time series")
    for field in ("numberReturned", "numberMatched"):
        if payload.get(field) is not None and (
            type(payload[field]) is not int or payload[field] != len(features)
        ):
            raise ValueError("USGS count does not match the selected series")
    if any(link.get("rel") == "next" for link in payload.get("links", [])):
        raise ValueError("USGS response has another page")
    feature = features[0]
    prop = feature.get("properties") if isinstance(feature, dict) else None
    if not isinstance(prop, dict) or feature.get("type") != "Feature":
        raise ValueError("Missing USGS observation")
    if (prop.get("monitoring_location_id") != SITE or prop.get("parameter_code") != PARAMETER
            or prop.get("statistic_id") != "00011"):
        raise ValueError("Unexpected USGS site, parameter, or statistic")

    try:
        observed = datetime.fromisoformat(prop["time"])
        raw = prop["value"]
        if isinstance(raw, bool):
            raise ValueError("Unexpected boolean discharge")
        discharge = float(raw)
    except (KeyError, ValueError, TypeError) as exc:
        raise ValueError("Invalid USGS time or discharge") from exc
    if retrieved.tzinfo is None or observed.tzinfo is None:
        raise ValueError("USGS timestamps must carry a timezone")
    age = (retrieved - observed).total_seconds()
    if not -60 <= age <= MAX_AGE_SECONDS:
        raise ValueError("USGS reading is stale or future-dated")
    if not math.isfinite(discharge) or not 0 <= discharge <= 1e9:
        raise ValueError("USGS discharge outside supported bounds")
    if prop.get("unit_of_measure") not in ("ft3/s", "ft^3/s", "ft³/s", "ft3 s-1"):
        raise ValueError("Unexpected USGS discharge units")
    series = prop.get("time_series_id")
    status = prop.get("approval_status")
    qualifier = prop.get("qualifier")
    if not isinstance(series, str) or not series or len(series) > 128:
        raise ValueError("Missing USGS time series identifier")
    if status not in ("Provisional", "Approved"):
        raise ValueError("Unknown USGS approval status")
    if qualifier is not None and (not isinstance(qualifier, str) or len(qualifier) > 200):
        raise ValueError("Invalid USGS qualifier")
    return {
        "station_id": SITE, "time_series_id": series,
        "time_utc": observed.astimezone(timezone.utc).isoformat(),
        "discharge_cfs": discharge, "unit": "cfs", "parameter_code": PARAMETER,
        "approval_status": status, "qualifier": qualifier,
    }


def fetch(folder=ROOT, opener=urlopen):
    request = Request(URL, headers={"User-Agent": "DataNexus-AI-Enterprise/0.1", "Accept": "application/json"})
    with opener(request, timeout=25) as response:
        raw = response.read(MAX_RESPONSE_BYTES + 1)
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ValueError("USGS response too large")
    retrieved = datetime.now(timezone.utc)
    raw_text = raw.decode("utf-8")
    result = {
        "url": URL, "retrieved_at_utc": retrieved.isoformat(),
        "raw_sha256": hashlib.sha256(raw).hexdigest(), "raw": raw_text,
        "observation": normalize(json.loads(raw_text), retrieved), "continuous": False,
    }
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    output = folder / ("river-latest-" + retrieved.strftime("%Y%m%dT%H%M%S%fZ") + ".json")
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, prefix=".river-", delete=False) as stream:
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
    records = map(load_snapshot, Path(folder).glob("river-latest-*.json"))
    return max(records, key=lambda item: (datetime.fromisoformat(item["observation"]["time_utc"]),
                                          datetime.fromisoformat(item["retrieved_at_utc"])), default=None)


def load_snapshot(path):
    if path.is_symlink() or path.stat().st_size > 100_000:
        raise ValueError("Unsafe USGS snapshot file")
    result = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(result, dict) or result.get("url") != URL or result.get("continuous") is not False:
        raise ValueError("Unexpected USGS snapshot provenance")
    raw = result["raw"].encode("utf-8")
    if len(raw) > MAX_RESPONSE_BYTES or hashlib.sha256(raw).hexdigest() != result["raw_sha256"]:
        raise ValueError("USGS source checksum does not match")
    checked = normalize(json.loads(raw), datetime.fromisoformat(result["retrieved_at_utc"]))
    if checked != result.get("observation"):
        raise ValueError("Stored USGS observation does not match the source")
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
