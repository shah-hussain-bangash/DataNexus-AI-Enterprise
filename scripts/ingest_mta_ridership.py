"""Bounded official MTA station-hour history, January 2024, for local import.

Fare-medium and fare-class observations are summed by local hour, mode and
station complex. Transfers remain separate from ridership. No live feed,
taxi-zone crosswalk, or enterprise licensing approval is inferred.
"""
import argparse
import hashlib
import json
import math
import re
import tempfile
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

ENDPOINT = 'https://data.ny.gov/resource/wujg-7c2s.json'
CATALOG = 'https://data.ny.gov/api/views/wujg-7c2s.json'
SOURCE_PAGE = 'https://data.ny.gov/Transportation/MTA-Subway-Hourly-Ridership-2020-2024/wujg-7c2s'
TERMS = 'https://data.ny.gov/download/77gx-ii52/application/pdf'
START, END = '2024-01-01T00:00:00', '2024-02-01T00:00:00'
STEM = 'mta-station-hourly-2024-01'
ROOT = Path('data/dev/mta_ridership')
PAGE_SIZE = 50000
MAX_ROWS = 400000
MODES = {'subway', 'staten_island_railway', 'tram'}
BOROUGHS = {'Manhattan', 'Brooklyn', 'Queens', 'Bronx', 'Staten Island'}
GROUP = 'transit_timestamp,station_complex_id,station_complex,borough,transit_mode'
WHERE = f"transit_timestamp >= '{START}' AND transit_timestamp < '{END}'"

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()

def url_for(offset=None):
    if offset is None:
        params = {'$select': 'count(*) as source_rows,sum(ridership) as ridership,sum(transfers) as transfers', '$where': WHERE}
    else:
        if type(offset) is not int or offset < 0 or offset > MAX_ROWS or offset % PAGE_SIZE:
            raise ValueError('Invalid bounded page offset')
        params = {'$select': GROUP + ',sum(ridership) as ridership,sum(transfers) as transfers,count(*) as source_rows',
                  '$where': WHERE, '$group': GROUP, '$order': GROUP,
                  '$limit': PAGE_SIZE, '$offset': offset}
    return ENDPOINT + '?' + urllib.parse.urlencode(params)

def download(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'DataNexus-AI-Enterprise/0.1', 'Accept': 'application/json'})
    with urllib.request.urlopen(request, timeout=120) as response:
        raw = response.read(25_000_001)
    if len(raw) > 25_000_000:
        raise ValueError('MTA response exceeds bounded page size')
    return json.loads(raw), hashlib.sha256(raw).hexdigest()

def number(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError('Missing MTA measurement')
    try:
        result = float(value)
    except (ValueError, TypeError) as exc:
        raise ValueError('Invalid MTA measurement') from exc
    if not math.isfinite(result) or result < 0 or result > 1e10:
        raise ValueError('Out-of-range MTA measurement')
    return result

def normalize(payload):
    if not isinstance(payload, list) or len(payload) > MAX_ROWS:
        raise ValueError('Invalid MTA records')
    rows, seen = [], set()
    fields = set(GROUP.split(',')) | {'ridership', 'transfers', 'source_rows'}
    for row in payload:
        if not isinstance(row, dict) or set(row) != fields:
            raise ValueError('Unsupported MTA schema')
        stamp = row['transit_timestamp']
        if not isinstance(stamp, str):
            raise ValueError('Invalid local timestamp')
        parsed = datetime.fromisoformat(stamp)
        if parsed.tzinfo is not None or parsed.minute or parsed.second or parsed.microsecond or not START <= stamp < END:
            raise ValueError('MTA local hour outside historical window')
        stamp = parsed.isoformat(timespec='seconds')
        mode, station, name, borough = (row[k] for k in ('transit_mode', 'station_complex_id', 'station_complex', 'borough'))
        if mode not in MODES or not isinstance(station, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,32}', station):
            raise ValueError('Invalid MTA station or mode')
        if not isinstance(name, str) or not name or len(name) > 200 or any(ord(c) < 32 for c in name) or borough not in BOROUGHS:
            raise ValueError('Invalid MTA station dimension')
        identity = (stamp, mode, station)
        if identity in seen:
            raise ValueError('Duplicate MTA station-hour identity')
        seen.add(identity)
        source_rows = number(row['source_rows'])
        if not source_rows.is_integer() or not 1 <= source_rows <= 1000:
            raise ValueError('Invalid MTA source row count')
        riders, transfers = number(row['ridership']), number(row['transfers'])
        if transfers > riders:
            raise ValueError('MTA transfers are a subset of ridership')
        rows.append({'transit_timestamp': stamp, 'station_complex_id': station, 'station_complex': name,
                     'borough': borough, 'transit_mode': mode, 'ridership': riders,
                     'transfers': transfers, 'source_rows': int(source_rows)})
    return sorted(rows, key=lambda x: (x['transit_timestamp'], x['transit_mode'], x['station_complex_id']))

def totals(rows):
    return {'source_rows': sum(x['source_rows'] for x in rows),
            'ridership': str(sum((Decimal(str(x['ridership'])) for x in rows), Decimal(0))),
            'transfers': str(sum((Decimal(str(x['transfers'])) for x in rows), Decimal(0)))}

def control_totals(payload):
    if not isinstance(payload, list) or len(payload) != 1 or set(payload[0]) != {'source_rows', 'ridership', 'transfers'}:
        raise ValueError('Invalid provider control totals')
    row = payload[0]
    count = number(row['source_rows'])
    if not count.is_integer() or count <= 0:
        raise ValueError('Empty or invalid provider source count')
    return {'source_rows': int(count), 'ridership': str(Decimal(str(number(row['ridership'])))),
            'transfers': str(Decimal(str(number(row['transfers']))))}

def station_dimension(rows):
    stations = {}
    for row in rows:
        key = (row['transit_mode'], row['station_complex_id'])
        entry = {k: row[k] for k in ('transit_mode', 'station_complex_id', 'station_complex', 'borough')}
        entry['station_key'] = ':'.join(key)
        if key in stations and stations[key] != entry:
            raise ValueError('Conflicting MTA station dimension')
        stations[key] = entry
    return [stations[k] for k in sorted(stations)]

def fetch(folder=ROOT):
    folder = Path(folder)
    snapshot, manifest = folder/(STEM+'.json'), folder/(STEM+'.manifest.json')
    if snapshot.exists() or manifest.exists():
        raise FileExistsError('Existing MTA history cannot be overwritten')
    metadata, metadata_hash = download(CATALOG)
    if metadata.get('id') != 'wujg-7c2s' or metadata.get('attribution') != 'Metropolitan Transportation Authority':
        raise ValueError('Unexpected MTA catalog identity')
    before, control_hash = download(url_for())
    expected = control_totals(before)
    observations, pages = [], []
    for offset in range(0, MAX_ROWS+1, PAGE_SIZE):
        payload, raw_hash = download(url_for(offset))
        if not isinstance(payload, list) or len(payload) > PAGE_SIZE:
            raise ValueError('Unexpected MTA page')
        observations.extend(payload)
        pages.append({'url': url_for(offset), 'sha256': raw_hash, 'rows': len(payload)})
        print(f'MTA history: {len(observations):,} station-hour groups received', flush=True)
        if len(observations) > MAX_ROWS:
            raise ValueError('MTA historical snapshot exceeds bound')
        if len(payload) < PAGE_SIZE:
            break
    else:
        raise ValueError('MTA pagination did not finish')
    rows = normalize(observations)
    if not rows or totals(rows) != expected:
        raise ValueError('MTA aggregate totals do not reconcile with provider')
    after, after_hash = download(url_for())
    catalog_after, _ = download(CATALOG)
    if control_totals(after) != expected or catalog_after.get('rowsUpdatedAt') != metadata.get('rowsUpdatedAt'):
        raise ValueError('MTA dataset changed during acquisition')
    stations = station_dimension(rows)
    report = {'source': 'MTA Open NY station-hour ridership', 'dataset_id': 'wujg-7c2s', 'source_page': SOURCE_PAGE,
              'start': START, 'end_exclusive': END, 'timezone': 'America/New_York',
              'retrieved_at_utc': datetime.now(timezone.utc).isoformat(),
              'catalog_rows_updated_at': metadata.get('rowsUpdatedAt'), 'catalog_sha256': metadata_hash,
              'control_sha256': control_hash, 'control_after_sha256': after_hash, 'pages': pages,
              'count': len(rows), 'station_count': len(stations), 'totals': expected,
              'records_sha256': digest(rows), 'snapshot': snapshot.name, 'terms_url': TERMS,
              'license_review': 'pending', 'continuous': False, 'production_approved': False}
    folder.mkdir(parents=True, exist_ok=True)
    # Publish only after complete pagination and provider-total reconciliation.
    with tempfile.TemporaryDirectory(prefix='.mta-staging-', dir=folder) as tmp:
        staged = Path(tmp)/snapshot.name
        staged.write_text(json.dumps(rows, separators=(',', ':'), allow_nan=False), encoding='utf-8')
        with snapshot.open('xb') as target, staged.open('rb') as source:
            import shutil
            shutil.copyfileobj(source, target)
        with manifest.open('x', encoding='utf-8') as f:
            json.dump(report, f, indent=2)
    return {'status': 'validated_local_historical_snapshot', 'station_hours': len(rows), 'stations': len(stations), **expected}

def load(folder=ROOT):
    folder = Path(folder)
    manifest = folder/(STEM+'.manifest.json')
    snapshot = folder/(STEM+'.json')
    if not manifest.exists():
        return None
    if manifest.is_symlink() or snapshot.is_symlink() or manifest.stat().st_size > 30000 or not snapshot.is_file() or snapshot.stat().st_size > 160_000_000:
        raise ValueError('Unsafe MTA snapshot')
    meta = json.loads(manifest.read_text(encoding='utf-8'))
    if meta.get('dataset_id') != 'wujg-7c2s' or meta.get('source_page') != SOURCE_PAGE or meta.get('snapshot') != snapshot.name or meta.get('start') != START or meta.get('end_exclusive') != END or meta.get('timezone') != 'America/New_York' or meta.get('continuous') is not False or meta.get('production_approved') is not False or meta.get('license_review') != 'pending':
        raise ValueError('Untrusted MTA provenance')
    rows = json.loads(snapshot.read_text(encoding='utf-8'))
    if type(meta.get('count')) is not int or len(rows) != meta['count'] or digest(rows) != meta.get('records_sha256') or normalize(rows) != rows or totals(rows) != meta.get('totals'):
        raise ValueError('MTA snapshot integrity or reconciliation failure')
    stations = station_dimension(rows)
    if len(stations) != meta.get('station_count'):
        raise ValueError('MTA station count mismatch')
    return {'metadata': meta, 'records': rows, 'stations': stations}

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--output', type=Path, default=ROOT)
    args = parser.parse_args()
    if args.execute:
        print(json.dumps(fetch(args.output), indent=2))
    else:
        print(json.dumps({'mode': 'plan', 'source': SOURCE_PAGE, 'start': START, 'end_exclusive': END,
                          'max_station_hours': MAX_ROWS, 'writes': False, 'continuous': False}, indent=2))
