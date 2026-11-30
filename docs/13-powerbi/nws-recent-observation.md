# Power BI recent Central Park weather observation

The National Weather Service supplies the latest Central Park observation
through the KNYC station endpoint. Acquisition checks the station, timestamp,
measurement units, quality-control codes, and raw and normalized file digests.
Missing measurements remain blank in Power BI.

```powershell
$nws = Join-Path $PWD "data/dev/nws_recent"
python -m scripts.ingest_nws_recent --execute --output-dir "$nws"
python dashboards/powerbi/Update_DataNexus_Overview.py --repo "$root" --output "$overview" --nws-recent-dir "$nws" --require-chart-inputs
```

Set `$root` and `$overview` as shown in the [Power BI source setup](data-connection-first.md).
Use a separate output path to test the connection before replacing the active
overview snapshot.

WeatherRecent imports the single station observation and its quality codes.
WeatherFeedSnapshot records the provider observation time, retrieval time,
and age at export. The historical NOAA weather chart on All data continues to
use WeatherDaily. This is an on-demand snapshot for one station.
