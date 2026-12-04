"""One-shot official USGS past-day summary; never claims continuous collection."""
import argparse,hashlib,json,math
import os
import tempfile
import urllib.request
from datetime import datetime,timezone
from pathlib import Path

URL='https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson'
ROOT=Path('data/dev/usgs_recent')
MAX_EVENTS=1000
MAX_AGE_MS=15*60*1000

def digest(rows):
    return hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def utc(ms):
    return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat()

def normalize(payload,retrieved_ms):
    if not isinstance(payload,dict) or payload.get('type')!='FeatureCollection' or not isinstance(payload.get('features'),list) or not isinstance(payload.get('metadata'),dict):
        raise ValueError('Invalid USGS recent GeoJSON')
    meta=payload['metadata'];features=payload['features'];generated=meta.get('generated')
    if meta.get('url')!=URL or meta.get('status')!=200 or type(generated)is not int or type(meta.get('count'))is not int or meta['count']!=len(features) or len(features)>MAX_EVENTS:
        raise ValueError('USGS feed metadata or count mismatch')
    if not -60_000<=retrieved_ms-generated<=MAX_AGE_MS:
        raise ValueError('USGS feed is stale or future-dated at acquisition')
    seen=set();rows=[]
    for feature in features:
        if not isinstance(feature,dict) or feature.get('type')!='Feature':raise ValueError('Invalid USGS feature')
        identity=feature.get('id');props=feature.get('properties');geometry=feature.get('geometry')
        if not isinstance(identity,str) or not identity or len(identity)>100 or identity in seen or not isinstance(props,dict) or not isinstance(geometry,dict) or geometry.get('type')!='Point':
            raise ValueError('Invalid or duplicate USGS event')
        seen.add(identity);xyz=geometry.get('coordinates')
        if not isinstance(xyz,list) or len(xyz)!=3:raise ValueError('Invalid USGS coordinates')
        lon,lat,depth=xyz;mag=props.get('mag');stamp=props.get('time');updated=props.get('updated')
        if any(type(v) not in (int,float) or not math.isfinite(v) for v in (lon,lat,depth,mag)) or type(stamp)is not int or type(updated)is not int:
            raise ValueError('Invalid USGS measurement or timestamp')
        if not (-180<=lon<=180 and -90<=lat<=90 and -100<=depth<=1000 and -2<=mag<=10 and generated-24*3600*1000-60_000<=stamp<=generated+60_000 and stamp<=updated<=retrieved_ms+60_000):
            raise ValueError('Out-of-range USGS event')
        status=props.get('status');kind=props.get('type')
        if not isinstance(status,str) or not isinstance(kind,str) or not status or not kind or len(status)>100 or len(kind)>100:
            raise ValueError('Missing USGS event classification')
        place=str(props.get('place') or 'Unknown')[:200]
        rows.append({'event_id':identity,'date':utc(stamp)[:10],'event_utc':utc(stamp),'updated_utc':utc(updated),
                     'magnitude':mag,'latitude':lat,'longitude':lon,'depth_km':depth,'place':place,
                     'provider_status':status,'event_type':kind})
    return sorted(rows,key=lambda r:(r['event_utc'],r['event_id'])),generated


def publish_json(path, value):
    """Publish a complete file atomically, leaving any existing file in place."""
    fd, temporary = tempfile.mkstemp(prefix='.usgs-', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(value, stream, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError:
            return False
        return True
    finally:
        Path(temporary).unlink()


def same_snapshot(manifest, generated, rows):
    existing = load_manifest(manifest)
    if existing['metadata']['provider_generated_ms'] != generated or existing['records'] != rows:
        raise FileExistsError('Existing USGS snapshot cannot be overwritten')
    return {'status': 'same_provider_snapshot_already_present', 'events': len(rows),
            'provider_generated_utc': utc(generated), 'continuous': False}


def fetch(folder=ROOT,opener=None):
    req=urllib.request.Request(URL,headers={'User-Agent':'DataNexus-AI-Enterprise/0.1','Accept':'application/geo+json,application/json'})
    with (opener or urllib.request.urlopen)(req,timeout=30) as response:raw=response.read(5_000_001)
    if len(raw)>5_000_000:raise ValueError('USGS feed exceeds size bound')
    retrieved=datetime.now(timezone.utc);rows,generated=normalize(json.loads(raw),int(retrieved.timestamp()*1000))
    folder=Path(folder);stem='usgs-recent-'+str(generated)
    snapshot=folder/(stem+'.json');manifest=folder/(stem+'.manifest.json')
    if manifest.exists() or manifest.is_symlink():
        return same_snapshot(manifest, generated, rows)
    metadata={'source':'USGS recent M2.5+ past-day feed','url':URL,'provider_generated_ms':generated,
              'provider_generated_utc':utc(generated),'retrieved_at_utc':retrieved.isoformat(),
              'retrieved_ms':int(retrieved.timestamp()*1000),'count':len(rows),
              'raw_sha256':hashlib.sha256(raw).hexdigest(),'records_sha256':digest(rows),
              'snapshot':snapshot.name,'continuous':False,'production_approved':False}
    folder.mkdir(parents=True,exist_ok=True)
    if not publish_json(snapshot, rows):
        if (snapshot.is_symlink() or not snapshot.is_file() or snapshot.stat().st_size > 5_000_000
                or digest(json.loads(snapshot.read_text(encoding='utf-8'))) != metadata['records_sha256']):
            raise FileExistsError('Existing USGS snapshot does not match the validated feed')
    # Readers consider only manifests. A retry can finish publishing a matching orphan snapshot.
    if not publish_json(manifest, metadata):
        return same_snapshot(manifest, generated, rows)
    return {'status':'validated_recent_snapshot','events':len(rows),'provider_generated_utc':utc(generated),'continuous':False}

def load(folder=ROOT):
    folder=Path(folder)
    manifests=sorted(folder.glob('usgs-recent-*.manifest.json'),reverse=True) if folder.is_dir() else []
    return load_manifest(manifests[0]) if manifests else None


def load_manifest(p):
    folder = p.parent
    if p.is_symlink() or p.stat().st_size>12000:raise ValueError('Unsafe recent-feed manifest')
    meta=json.loads(p.read_text(encoding='utf-8'));generated=meta.get('provider_generated_ms')
    if type(generated)is not int or type(meta.get('retrieved_ms'))is not int or meta.get('url')!=URL or meta.get('source')!='USGS recent M2.5+ past-day feed' or meta.get('continuous')is not False or meta.get('production_approved')is not False:
        raise ValueError('Untrusted recent-feed provenance')
    name='usgs-recent-'+str(generated)+'.json'
    retrieved_stamp=meta.get('retrieved_at_utc')
    if not isinstance(retrieved_stamp,str):raise ValueError('Missing retrieval timestamp')
    retrieved_date=datetime.fromisoformat(retrieved_stamp)
    if retrieved_date.tzinfo is None or abs(retrieved_date.timestamp()*1000-meta['retrieved_ms'])>=1 or p.name!='usgs-recent-'+str(generated)+'.manifest.json' or meta.get('snapshot')!=name or meta.get('provider_generated_utc')!=utc(generated):
        raise ValueError('Unexpected recent-feed snapshot or timestamps')
    snapshot=folder/name
    if snapshot.is_symlink() or not snapshot.is_file() or snapshot.stat().st_size>5_000_000:raise ValueError('Recent-feed snapshot missing')
    rows=json.loads(snapshot.read_text(encoding='utf-8'))
    if not isinstance(rows,list) or type(meta.get('count'))is not int or len(rows)!=meta['count'] or digest(rows)!=meta.get('records_sha256'):
        raise ValueError('Recent-feed snapshot changed')
    fields={'event_id','date','event_utc','updated_utc','magnitude','latitude','longitude','depth_km','place','provider_status','event_type'}
    if any(not isinstance(r,dict) or set(r)!=fields for r in rows):raise ValueError('Invalid stored recent event')
    # Reuse acquisition validation with the original retrieval instant; loading
    # an older stored snapshot does not label it fresh at the present time.
    features=[{'type':'Feature','id':r['event_id'],'geometry':{'type':'Point','coordinates':[r['longitude'],r['latitude'],r['depth_km']]},
               'properties':{'mag':r['magnitude'],'time':round(datetime.fromisoformat(r['event_utc']).timestamp()*1000),
                             'updated':round(datetime.fromisoformat(r['updated_utc']).timestamp()*1000),
                             'place':r['place'],'status':r['provider_status'],'type':r['event_type']}} for r in rows]
    normalized,_=normalize({'type':'FeatureCollection','metadata':{'url':URL,'status':200,'generated':generated,'count':len(rows)},'features':features},meta['retrieved_ms'])
    if normalized!=rows:raise ValueError('Stored recent events failed validation')
    return {'metadata':meta,'records':rows}

if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--output-dir', type=Path, default=ROOT)
    args = parser.parse_args()
    print(json.dumps(fetch(args.output_dir) if args.execute else
                     {'mode': 'plan', 'url': URL, 'writes': False, 'continuous': False}, indent=2))
