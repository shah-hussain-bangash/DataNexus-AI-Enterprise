# Power BI recent USGS seismic snapshot

The USGS M2.5+ past-day GeoJSON feed supplies an optional on-demand dataset.
The collector validates the provider timestamp, event count, coordinates,
and record digest. It stores the acquisition time alongside the provider time.

```powershell
$recent = Join-Path $PWD "data/dev/usgs_recent"
python -m scripts.ingest_usgs_recent --execute --output-dir "$recent"
python dashboards/powerbi/Update_DataNexus_Overview.py --repo "$root" --output "$overview" --usgs-recent-dir "$recent" --require-chart-inputs
```

Set `$root` and `$overview` as shown in the [Power BI source setup](data-connection-first.md).
A separate output directory lets you verify the connection before replacing
your current Power BI snapshot.

The Power BI model imports the event rows in SeismicRecent and the provider
timestamp, retrieval time, and age at export in SeismicFeedSnapshot. The
historical seismic chart on All data continues to use SeismicEvents. Age at
export describes that one export. Continuous collection and scheduled Power BI
refresh require separate deployment.
