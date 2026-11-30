# Power BI recent USGS river discharge

The USGS latest-continuous endpoint supplies one instantaneous discharge
reading for USGS-01491000. The collector verifies the station, series, time,
units, and approval status, then stores the source and its SHA-256 checksum.

```powershell
$river = Join-Path $PWD "data/dev/usgs_river_recent"
python -m scripts.ingest_usgs_river_recent --execute --output-dir "$river"
python dashboards/powerbi/Update_DataNexus_Overview.py --repo "$root" --output "$overview" --river-recent-dir "$river" --require-chart-inputs
```

Set `$root` and `$overview` as shown in the [Power BI source setup](data-connection-first.md).
Use a separate output path for a trial run.

RiverRecent imports the on-demand reading, its provisional or approved
status, and its age at export. RiverDaily remains the source of the daily
mean chart on All data. The connector runs once per invocation.
