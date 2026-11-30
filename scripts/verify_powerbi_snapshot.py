"""Verify that local snapshot files provide data for the nine Power BI charts."""

import argparse
from datetime import date
import json
from math import isfinite
from pathlib import Path


DOMAINS = {"mobility", "aviation", "seismic", "weather", "coastal", "river", "energy", "property"}
OVERVIEW_CHARTS = {
    "mta": ("provider_timestamp_utc", "entities"),
    "aviation_daily": ("date", "events"),
    "seismic_events": ("date", "event_id"),
    "weather_daily": ("date", "tmax_c"),
    "coastal_hourly": ("date", "height_m"),
    "river_daily": ("date", "mean_discharge_cfs"),
    "energy_hourly": ("date", "demand_mwh"),
    "property_daily": ("date", "sales_count"),
}


def numeric(value):
    return type(value) in (int, float) and isfinite(value)


def chart_check(name, rows, axis, value):
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{name}: source rows are missing")
    plotted = []
    for row in rows:
        if not isinstance(row, dict) or axis not in row or value not in row:
            raise ValueError(f"{name}: required chart fields are missing")
        cell = row[value]
        if cell is None:
            continue
        valid = bool(cell.strip()) if value == "event_id" and isinstance(cell, str) else (
            value != "event_id" and numeric(cell)
        )
        if not valid:
            raise ValueError(f"{name}: invalid chart measure value")
        stamp = row[axis]
        if not isinstance(stamp, str):
            raise ValueError(f"{name}: invalid chart date")
        try:
            day = date.fromisoformat(stamp[:10]).isoformat()
        except ValueError as exc:
            raise ValueError(f"{name}: invalid chart date") from exc
        plotted.append(day)
    if not plotted:
        raise ValueError(f"{name}: the chart would have no values")
    return {
        "rows": len(rows), "rows_with_chart_values": len(plotted),
        "first_date": min(plotted), "last_date": max(plotted),
    }


def verify(overview, taxi):
    if not isinstance(overview, dict) or not isinstance(taxi, dict):
        raise ValueError("Expected two snapshot JSON objects")
    coverage = overview.get("domain_coverage")
    if (not isinstance(coverage, list) or len(coverage) != len(DOMAINS)
            or not all(isinstance(row, dict) for row in coverage)
            or {row.get("Domain ID") for row in coverage} != DOMAINS):
        raise ValueError("The overview must identify each of the eight domains exactly once")

    if taxi.get("stage") != "local_historical_reporting_preview":
        raise ValueError("Unexpected taxi preview stage")
    daily = taxi.get("daily")
    chart_check("nyc_taxi", daily, "date", "trip_count")
    counts = [row["trip_count"] for row in daily]
    if (any(type(count) is not int or count < 0 for count in counts)
            or sum(counts) <= 0 or sum(counts) != taxi.get("silver_rows")):
        raise ValueError("Taxi daily trip counts do not reconcile to the snapshot total")
    if any(type(row.get("within_source_month")) is not bool for row in daily):
        raise ValueError("Taxi daily rows must include the source-month flag")
    in_month = [row for row in daily if row["within_source_month"]]
    chart = chart_check("nyc_taxi", in_month, "date", "trip_count")
    in_month_total = sum(row["trip_count"] for row in in_month)
    if in_month_total == 0:
        raise ValueError("Taxi source month has no trips")
    chart.update(
        trip_count=in_month_total, all_imported_rows=len(daily),
        all_imported_trip_count=sum(counts), excluded_trip_count=sum(counts) - in_month_total,
    )
    charts = {"nyc_taxi": chart}
    for name, (axis, value) in OVERVIEW_CHARTS.items():
        charts[name] = chart_check(name, overview.get(name), axis, value)
    return {
        "status": "local_snapshot_verified",
        "domain_count": len(DOMAINS),
        "chart_count": len(charts),
        "continuous_domains_verified": sum(row.get("Continuous Live Verified") is True for row in coverage),
        "charts": charts,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overview", type=Path, required=True)
    parser.add_argument("--taxi-preview", type=Path, required=True)
    args = parser.parse_args()
    try:
        overview = json.loads(args.overview.read_text(encoding="utf-8-sig"))
        taxi = json.loads(args.taxi_preview.read_text(encoding="utf-8-sig"))
        result = verify(overview, taxi)
    except (OSError, ValueError, TypeError, OverflowError) as exc:
        parser.exit(1, f"Snapshot verification failed: {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
