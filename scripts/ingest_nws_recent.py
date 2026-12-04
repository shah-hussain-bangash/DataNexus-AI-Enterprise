"""One-shot latest KNYC NWS observation, with explicit units and source QC."""
import argparse,hashlib,json,math
import os
from tempfile import TemporaryDirectory
import urllib.request
from datetime import datetime,timezone
from pathlib import Path

STATION='KNYC'
STATION_URL='https://api.weather.gov/stations/KNYC'
URL=STATION_URL+'/observations/latest'
ROOT=Path('data/dev/nws_recent')
MAX_AGE_SECONDS=3*3600
# No implicit conversion. Changed units must receive an explicit review.
MEASUREMENTS={
    'temperature':('temperature_c','wmoUnit:degC',-100,65),
    'relativeHumidity':('relative_humidity_pct','wmoUnit:percent',0,100),
    'windSpeed':('wind_speed_kmh','wmoUnit:km_h-1',0,600),
    'windDirection':('wind_direction_deg','wmoUnit:degree_(angle)',0,360),
    'barometricPressure':('pressure_pa','wmoUnit:Pa',50000,120000),
    'precipitationLastHour':('precipitation_hour_mm','wmoUnit:mm',0,2000),
}

def sha(raw):return hashlib.sha256(raw).hexdigest()
def digest(rows):return sha(json.dumps(rows,sort_keys=True,separators=(',',':'),allow_nan=False).encode())


def publish_snapshot(folder, raw_path, snapshot, manifest, raw, rows, metadata):
    # The manifest is the commit marker. No reader can see a partial observation.
    with TemporaryDirectory(prefix='.nws-', dir=folder) as directory:
        staged = Path(directory)
        for target, content in ((raw_path, raw), (snapshot, json.dumps(rows, allow_nan=False).encode()),
                                (manifest, json.dumps(metadata, indent=2).encode())):
            path = staged / target.name
            with path.open('xb') as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            os.link(path, target)


def normalize(payload,retrieved):
    if not isinstance(payload,dict) or payload.get('type')!='Feature' or not isinstance(payload.get('properties'),dict):
        raise ValueError('Invalid NWS observation structure')
    prop=payload['properties'];geometry=payload.get('geometry')
    if prop.get('station')!=STATION_URL or prop.get('stationId')!=STATION:
        raise ValueError('Unexpected NWS station')
    stamp=prop.get('timestamp')
    if not isinstance(stamp,str):raise ValueError('Missing NWS observation timestamp')
    observed=datetime.fromisoformat(stamp)
    if observed.tzinfo is None or retrieved.tzinfo is None:raise ValueError('NWS timestamps require timezone')
    observed=observed.astimezone(timezone.utc)
    age=(retrieved-observed).total_seconds()
    if not -60<=age<=MAX_AGE_SECONDS:raise ValueError('NWS observation stale or future-dated at acquisition')
    identity=prop.get('@id');root_id=payload.get('id')
    if not isinstance(identity,str) or root_id!=identity or not identity.startswith(STATION_URL+'/observations/'):
        raise ValueError('NWS observation identifier mismatch')
    if datetime.fromisoformat(identity.rsplit('/',1)[-1])!=observed:raise ValueError('NWS observation identifier timestamp mismatch')
    if not isinstance(geometry,dict) or geometry.get('type')!='Point':raise ValueError('Missing NWS station coordinates')
    xy=geometry.get('coordinates')
    if not isinstance(xy,list) or len(xy)!=2 or any(type(v)not in(int,float) or not math.isfinite(v) for v in xy):
        raise ValueError('Invalid NWS station coordinates')
    lon,lat=xy
    if not(-74.2<=lon<=-73.7 and 40.5<=lat<=41.0):raise ValueError('NWS coordinates do not match Central Park area')
    name=prop.get('stationName');description=prop.get('textDescription')
    if not isinstance(name,str) or not name or len(name)>150:raise ValueError('Missing NWS station name')
    row={'station_id':STATION,'station_name':name,'observation_id':identity,
         'observed_utc':observed.isoformat(),'latitude':lat,'longitude':lon,
         'description':str(description or 'Unavailable')[:200]}
    for field,(column,unit,low,high) in MEASUREMENTS.items():
        quantity=prop.get(field)
        if not isinstance(quantity,dict) or quantity.get('unitCode')!=unit or 'value'not in quantity:
            raise ValueError('NWS measurement unit/schema mismatch: '+field)
        value=quantity['value']
        if value is not None and (type(value)not in(int,float) or not math.isfinite(value) or not low<=value<=high):
            raise ValueError('Invalid NWS measurement: '+field)
        qc=quantity.get('qualityControl','Unknown')
        if not isinstance(qc,str) or not qc or len(qc)>20:raise ValueError('Invalid NWS quality-control code')
        row[column]=value
        row[column+'_quality']=qc
    if all(row[k]is None for k in ('temperature_c','relative_humidity_pct','wind_speed_kmh','pressure_pa')):
        raise ValueError('NWS observation has no core measurements')
    return [row]

def fetch(folder=ROOT,opener=None):
    request=urllib.request.Request(URL,headers={'User-Agent':'DataNexus-AI-Enterprise local data connectivity','Accept':'application/geo+json'})
    with (opener or urllib.request.urlopen)(request,timeout=35) as response:raw=response.read(250_001)
    if len(raw)>250_000:raise ValueError('NWS response exceeds bound')
    retrieved=datetime.now(timezone.utc);rows=normalize(json.loads(raw),retrieved)
    stem='nws-KNYC-'+retrieved.strftime('%Y%m%dT%H%M%S%fZ');folder=Path(folder)
    snapshot=folder/(stem+'.json');raw_path=folder/(stem+'.raw.json');manifest=folder/(stem+'.manifest.json')
    metadata={'source':'NWS KNYC latest observation','station_id':STATION,'url':URL,
              'observed_utc':rows[0]['observed_utc'],'retrieved_at_utc':retrieved.isoformat(),
              'max_age_seconds_at_acquisition':MAX_AGE_SECONDS,'count':1,
              'snapshot':snapshot.name,'raw_snapshot':raw_path.name,'raw_sha256':sha(raw),
              'records_sha256':digest(rows),'continuous':False,'production_approved':False}
    folder.mkdir(parents=True,exist_ok=True)
    publish_snapshot(folder, raw_path, snapshot, manifest, raw, rows, metadata)
    return {'status':'validated_current_observation_snapshot','station':STATION,'observed_utc':rows[0]['observed_utc'],
            'null_measurements':[k for k,v in rows[0].items() if v is None],'continuous':False}

def manifest_info(p):
    if p.is_symlink() or p.stat().st_size>10000:raise ValueError('Unsafe NWS manifest')
    meta=json.loads(p.read_text(encoding='utf-8'))
    if not isinstance(meta,dict) or meta.get('source')!='NWS KNYC latest observation' or meta.get('station_id')!=STATION or meta.get('url')!=URL or meta.get('continuous')is not False or meta.get('production_approved')is not False or meta.get('count')!=1 or meta.get('max_age_seconds_at_acquisition')!=MAX_AGE_SECONDS:
        raise ValueError('Untrusted NWS provenance')
    if not isinstance(meta.get('observed_utc'),str) or not isinstance(meta.get('retrieved_at_utc'),str):
        raise ValueError('Missing NWS source or retrieval timestamp')
    observed = datetime.fromisoformat(meta['observed_utc'])
    retrieved = datetime.fromisoformat(meta['retrieved_at_utc'])
    if observed.tzinfo is None or retrieved.tzinfo is None or not -60 <= (retrieved - observed).total_seconds() <= MAX_AGE_SECONDS:
        raise ValueError('Invalid NWS observation or retrieval timestamp')
    return observed, retrieved, p, meta


def load(folder=ROOT):
    folder = Path(folder)
    files = folder.glob('nws-KNYC-*.manifest.json') if folder.is_dir() else ()
    # A later retrieval can contain an older observation. Use retrieval order only to break ties.
    latest = max(map(manifest_info, files), key=lambda item: (item[0], item[1], item[2].name), default=None)
    if latest is None:
        return None
    _, retrieved, p, meta = latest
    stem=p.name.removesuffix('.manifest.json')
    if meta.get('snapshot')!=stem+'.json' or meta.get('raw_snapshot')!=stem+'.raw.json':raise ValueError('NWS snapshot name mismatch')
    snapshot=folder/meta['snapshot'];raw_path=folder/meta['raw_snapshot']
    if any(not x.is_file() or x.is_symlink() or x.stat().st_size>250000 for x in (snapshot,raw_path)):
        raise ValueError('Unsafe NWS snapshot file')
    raw=raw_path.read_bytes();rows=json.loads(snapshot.read_text(encoding='utf-8'))
    if sha(raw)!=meta.get('raw_sha256') or digest(rows)!=meta.get('records_sha256'):
        raise ValueError('NWS raw or normalized snapshot changed')
    if normalize(json.loads(raw),retrieved)!=rows or rows[0]['observed_utc']!=meta.get('observed_utc'):
        raise ValueError('NWS observation reconciliation failure')
    return {'metadata':meta,'records':rows}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true')
    p.add_argument('--output-dir',type=Path,default=ROOT);a=p.parse_args()
    print(json.dumps(fetch(a.output_dir) if a.execute else {'mode':'plan','url':URL,'writes':False,'continuous':False},indent=2))
