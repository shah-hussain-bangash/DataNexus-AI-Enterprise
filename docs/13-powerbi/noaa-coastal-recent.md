# Power BI recent NOAA water level at The Battery

The NOAA CO-OPS latest water-level product supplies one observation at station
8518750. The collector requests metres relative to Mean Lower Low Water and
UTC. It retains the quality status and flags, including preliminary status.

```powershell
$coastal = Join-Path $PWD "data/dev/noaa_coastal_recent"
python -m scripts.ingest_noaa_coastal_recent --execute --output-dir "$coastal"
python dashboards/powerbi/Update_DataNexus_Overview.py --repo "$root" --output "$overview" --coastal-recent-dir "$coastal" --require-chart-inputs
```

Set `$root` and `$overview` as shown in the [Power BI source setup](data-connection-first.md).
Use a separate overview output path for a trial run.

CoastalRecent imports the observation, provider quality fields, and its age
at export. The historical chart on All data continues to use CoastalHourly.
Acquisition is on demand for one station.
