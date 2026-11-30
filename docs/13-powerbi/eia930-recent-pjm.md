# Power BI recent published PJM demand

Download the current six-month BALANCE CSV from the EIA Hourly Electric Grid
Monitor. Keep its official filename. The importer selects the latest 24
consecutive hours with reported PJM demand in the file, validates UTC
timestamps and units, then stores the source and record checksums.

```powershell
$energy = Join-Path $PWD "data/dev/eia_energy_recent"
python -m scripts.ingest_eia930_recent --csv "$publishedBalanceCsv" --output-dir "$energy"
python dashboards/powerbi/Update_DataNexus_Overview.py --repo "$root" --output "$overview" --energy-recent-dir "$energy" --require-chart-inputs
```

Set `$root` and `$overview` as shown in the [Power BI source setup](data-connection-first.md).
Use a separate overview path for a trial run.

EnergyRecent imports the published hourly demand in MW and the source
hour-ending time. The historical chart on All data uses EnergyHourly.
Publication can lag current demand. Review the provider timestamp before using
the snapshot for operational decisions.
