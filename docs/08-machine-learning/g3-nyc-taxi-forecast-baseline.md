# G3 NYC taxi forecasting baseline

This milestone evaluates two interpretable daily trip-count baselines using the
existing local NYC TLC Yellow Taxi Gold reporting snapshot.

```powershell
python scripts/evaluate_nyc_taxi_forecast.py --snapshot data/dev/nyc_tlc/silver_gold_2024_01/reporting_preview.json --output data/dev/nyc_tlc/forecast_baseline.json
```

The evaluator uses accepted pickup trips within the source month and requires
one observation per calendar day. It holds out the last seven days and freezes
both forecasts at the end of the training period. The seasonal forecast repeats
the final seven training days in order. The last-observation forecast repeats
the final training day's count. The held-out actuals are used only to score the
forecasts.

Add `--holdout-weeks 3` to compare the baselines across three separate seven-day
windows. The training period expands before each window, and the predictions for
each window use only observations before it. The output includes scores for each
window and pooled scores calculated over all 21 scored dates.

Repeat `--snapshot` to evaluate several source months in one run. Each month has
its own training dates and holdout windows. The combined output includes each
month's results and scores calculated across all held-out dates. Provide one
snapshot per month, built with the same trip acceptance and aggregation rules.

To test a forecast at a month boundary, pass `--next-month-holdout` with two
consecutive snapshots in order. The evaluator freezes both predictions at the
end of the first month and scores the first seven days of the second. The report
includes both snapshot fingerprints. This is a retrospective benchmark, and
the historical forecast origin uses trip records available in the published file.

The output lists the input SHA-256, dates, actuals and predictions, mean absolute
error (MAE), weighted absolute percentage error (WAPE), and signed mean error
(prediction minus actual). WAPE is undefined when the total actual trip count
is zero.

Keep the source and the evaluation output local. Multiple holdout weeks within a
single month still leave performance across other months unmeasured. Production model selection,
deployment, drift monitoring and acceptance remain separate work.
