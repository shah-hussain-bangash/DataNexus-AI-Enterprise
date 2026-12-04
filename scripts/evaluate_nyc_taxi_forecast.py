"""Evaluate fixed-origin NYC taxi trip-count baselines on an existing local reporting snapshot."""

import argparse
from calendar import monthrange
from datetime import date, timedelta
import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


HORIZON = 7
HOLDOUT_WEEK_COUNTS = (1, 2, 3)
MODEL_NAMES = ("seasonal_naive_7_day", "last_observation")
MAX_SNAPSHOT_BYTES = 128 * 1024


def load_daily(snapshot_path):
    with snapshot_path.open("rb") as stream:
        raw = stream.read(MAX_SNAPSHOT_BYTES + 1)
    if len(raw) > MAX_SNAPSHOT_BYTES:
        raise ValueError("Reporting snapshot exceeds the bounded input size")
    snapshot = json.loads(raw)
    if not isinstance(snapshot, dict) or (
        snapshot.get("source") != "nyc_tlc_yellow_taxi"
        or snapshot.get("stage") != "local_historical_reporting_preview"
    ):
        raise ValueError("Expected an existing local NYC TLC Yellow Taxi reporting snapshot")
    month = snapshot.get("source_month")
    if not isinstance(month, str) or len(month) != 7:
        raise ValueError("Invalid source month")
    first_day = date.fromisoformat(month + "-01")
    month_days = monthrange(first_day.year, first_day.month)[1]
    expected = {first_day.replace(day=i) for i in range(1, month_days + 1)}

    rows = snapshot.get("daily")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 400:
        raise ValueError("Invalid daily reporting rows")
    by_date = {}
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("date"), str):
            raise ValueError("Invalid daily reporting date")
        day = date.fromisoformat(row["date"])
        if day in seen:
            raise ValueError("Duplicate daily reporting date")
        seen.add(day)
        count = row.get("trip_count")
        if type(count) is not int or count < 0:
            raise ValueError("Expected nonnegative whole trip counts")
        in_scope = day in expected
        if row.get("within_source_month") is not in_scope:
            raise ValueError("Date disagrees with the source-month flag")
        if in_scope:
            by_date[day] = count
    if set(by_date) != expected:
        raise ValueError("Forecasting requires a complete source month with one observation per day")
    if snapshot.get("in_month_days") != month_days or snapshot.get("in_month_trip_count") != sum(by_date.values()):
        raise ValueError("Daily observations do not reconcile with the source-month reporting totals")
    return sorted(by_date.items()), hashlib.sha256(raw).hexdigest(), month


def metrics(actuals, forecasts):
    errors = [prediction - actual for actual, prediction in zip(actuals, forecasts, strict=True)]
    absolute_error = sum(abs(error) for error in errors)
    actual_total = sum(actuals)
    return {
        "mae_trips": round(absolute_error / len(errors), 2),
        "wape_percent": round(100 * absolute_error / actual_total, 2) if actual_total else None,
        "bias_trips": round(sum(errors) / len(errors), 2),
    }


def score_window(train, holdout):
    same_weekday = [count for _, count in train[-HORIZON:]]
    last_day = [train[-1][1]] * HORIZON
    rows = [
        {"date": day.isoformat(), "actual": count, "seasonal_naive_7_day": seasonal, "last_observation": naive}
        for (day, count), seasonal, naive in zip(holdout, same_weekday, last_day, strict=True)
    ]
    return {
        "training": {"start": train[0][0].isoformat(), "end": train[-1][0].isoformat(), "days": len(train)},
        "holdout": {"start": holdout[0][0].isoformat(), "end": holdout[-1][0].isoformat(), "days": len(holdout)},
        "models": score_rows(rows),
        "holdout_rows": rows,
    }


def score_rows(rows):
    actuals = [row["actual"] for row in rows]
    return {model: metrics(actuals, [row[model] for row in rows]) for model in MODEL_NAMES}


def evaluate(snapshot_path, holdout_weeks=1):
    if type(holdout_weeks) is not int or holdout_weeks not in HOLDOUT_WEEK_COUNTS:
        raise ValueError("Expected one, two, or three holdout weeks")
    daily, fingerprint, month = load_daily(snapshot_path)
    result = {
        "status": "local_historical_baseline",
        "source": "nyc_tlc_yellow_taxi",
        "source_month": month,
        "reporting_snapshot_sha256": fingerprint,
        "target": "accepted daily pickup trips within the source month",
    }
    release_flags = {"live_forecast": False, "production_approved": False}
    first_origin = len(daily) - holdout_weeks * HORIZON
    folds = [
        score_window(daily[:origin], daily[origin:origin + HORIZON])
        for origin in range(first_origin, len(daily), HORIZON)
    ]
    if holdout_weeks == 1:
        return {**result, **folds[0], **release_flags}

    rows = [row for fold in folds for row in fold["holdout_rows"]]
    return {
        **result,
        "evaluation": "expanding_training_windows",
        "holdout_weeks": holdout_weeks,
        "scored_days": len(rows),
        "folds": folds,
        "models": score_rows(rows),
        **release_flags,
    }


def evaluate_months(snapshot_paths, holdout_weeks):
    months = sorted(
        (evaluate(path, holdout_weeks) for path in snapshot_paths),
        key=lambda report: report["source_month"],
    )
    if len({month["source_month"] for month in months}) != len(months):
        raise ValueError("Provide only one reporting snapshot per source month")
    rows = [
        row
        for month in months
        for fold in month.get("folds", [month])
        for row in fold["holdout_rows"]
    ]
    return {
        "status": "local_historical_baseline",
        "evaluation": "independent_source_months",
        "holdout_weeks_per_month": holdout_weeks,
        "scored_days": len(rows),
        "months": months,
        "models": score_rows(rows),
        "live_forecast": False,
        "production_approved": False,
    }


def evaluate_next_month(training_snapshot, holdout_snapshot):
    train, training_hash, training_month = load_daily(training_snapshot)
    next_month, holdout_hash, holdout_month = load_daily(holdout_snapshot)
    if train[-1][0] + timedelta(days=1) != next_month[0][0]:
        raise ValueError("Holdout month must immediately follow the training month")
    return {
        "status": "local_historical_baseline",
        "evaluation": "next_month_holdout",
        "source": "nyc_tlc_yellow_taxi",
        "target": "accepted daily pickup trips within each source month",
        "training_source_month": training_month,
        "training_snapshot_sha256": training_hash,
        "holdout_source_month": holdout_month,
        "holdout_snapshot_sha256": holdout_hash,
        **score_window(train, next_month[:HORIZON]),
        "live_forecast": False,
        "production_approved": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, action="append", required=True,
                        help="Local reporting snapshot. Repeat for distinct source months.")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--holdout-weeks", type=int, choices=HOLDOUT_WEEK_COUNTS, default=1)
    parser.add_argument("--next-month-holdout", action="store_true",
                        help="Train on the first snapshot and score the first week of the next month.")
    args = parser.parse_args()
    if args.output.resolve() in {path.resolve() for path in args.snapshot}:
        parser.error("The output must be separate from the source snapshot")
    if args.next_month_holdout:
        if len(args.snapshot) != 2 or args.holdout_weeks != 1:
            parser.error("Next-month evaluation requires two snapshots and a one-week holdout")
        result = evaluate_next_month(*args.snapshot)
        summary_fields = ("training", "holdout", "models")
    elif len(args.snapshot) == 1:
        result = evaluate(args.snapshot[0], args.holdout_weeks)
        summary_fields = ("training", "holdout", "models") if args.holdout_weeks == 1 else (
            "holdout_weeks", "scored_days", "models"
        )
    else:
        result = evaluate_months(args.snapshot, args.holdout_weeks)
        summary_fields = ("holdout_weeks_per_month", "scored_days", "models")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", suffix=".json", dir=args.output.parent, delete=False,
        ) as stream:
            temp = Path(stream.name)
            json.dump(result, stream, indent=2)
            stream.write("\n")
        os.replace(temp, args.output)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    print(json.dumps({field: result[field] for field in summary_fields}, indent=2))


if __name__ == "__main__":
    main()
