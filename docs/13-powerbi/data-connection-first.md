# DataNexus Power BI source snapshots

The **All data** page has nine charts across eight domains. Urban Mobility
uses the January 2024 NYC Yellow Taxi reporting snapshot and stored MTA service
observations. Aviation uses a small local event sample. Seismic, Weather,
Coastal Water Levels, River Discharge, and Energy use bounded historical
snapshots. Dubai Property uses an operator-supplied CSV sample for internal
review while source and licensing verification remain pending.

## Prepare the local inputs

Run from the repository root in PowerShell. The required local taxi and
domain artifacts must already be available to the exporter.

```powershell
$root = (Resolve-Path .).Path
$dataOut = Join-Path $HOME "DataNexus-PowerBI-Local"
New-Item -ItemType Directory -Force -Path $dataOut | Out-Null
$overview = Join-Path $dataOut "DataNexus_Overview_Data.json"
$taxi = Join-Path $root "data/dev/nyc_tlc/silver_gold_2024_01/reporting_preview.json"

python dashboards/powerbi/Update_DataNexus_Overview.py --repo "$root" --output "$overview" --require-chart-inputs
python -m scripts.verify_powerbi_snapshot --overview "$overview" --taxi-preview "$taxi"
```

The guarded export replaces the overview only after all nine chart inputs
pass verification. If a chart input fails, it keeps the previous overview.
For a trial export, pass an overview path outside the folder Power BI reads.
The verifier checks that each chart has a source value and that the taxi
counts reconcile to the snapshot total. The taxi chart uses the source-month
flag. The output reports chart totals and out-of-month trips separately. It
prints dates and row counts and
exits with a nonzero status if an input check fails.

## Refresh the report

Open `dashboards/powerbi/DataNexus_EndToEnd.pbip` in Power BI Desktop. Set
`DataNexusRoot` to the repository folder and `PowerBIDataRoot` to the folder
containing the validated overview file. Click **Home → Refresh**. After the
import completes, verify that all nine charts have values and review their
individual date ranges.

The exporter rebuilds JSON from existing local artifacts. New provider data
requires separate ingestion. Scheduled Power BI Service refresh and
production approval remain deployment work.
