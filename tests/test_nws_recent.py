import io,json,sys,tempfile,unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import ingest_nws_recent as nws

def payload(observed):
    identity=nws.STATION_URL+'/observations/'+observed.isoformat()
    props={'@id':identity,'station':nws.STATION_URL,'stationId':'KNYC','stationName':'Central Park',
           'timestamp':observed.isoformat(),'textDescription':'Cloudy'}
    for field,(_,unit,low,high) in nws.MEASUREMENTS.items():
        props[field]={'value':None if field=='windDirection' else (low+high)/2,'unitCode':unit,'qualityControl':'Z' if field=='windDirection' else 'V'}
    return {'id':identity,'type':'Feature','properties':props,'geometry':{'type':'Point','coordinates':[-73.98,40.77]}}

class NWSRecentTests(unittest.TestCase):
    def test_missing_wind_direction_remains_null(self):
        now=datetime.now(timezone.utc);row=nws.normalize(payload(now),now)[0]
        self.assertIsNone(row['wind_direction_deg']);self.assertEqual(row['wind_direction_deg_quality'],'Z')
    def test_wrong_units_and_nonfinite_values_rejected(self):
        now=datetime.now(timezone.utc)
        p=payload(now);p['properties']['windSpeed']['unitCode']='wmoUnit:m_s-1'
        with self.assertRaises(ValueError):nws.normalize(p,now)
        p=payload(now);p['properties']['temperature']['value']=float('nan')
        with self.assertRaises(ValueError):nws.normalize(p,now)
    def test_stale_future_and_wrong_station_rejected(self):
        now=datetime.now(timezone.utc)
        for delta in (-timedelta(hours=4),timedelta(minutes=2)):
            with self.assertRaises(ValueError):nws.normalize(payload(now+delta),now)
        p=payload(now);p['properties']['stationId']='KJFK'
        with self.assertRaises(ValueError):nws.normalize(p,now)
    def test_all_core_measurements_missing_is_unusable(self):
        now=datetime.now(timezone.utc);p=payload(now)
        for quantity in nws.MEASUREMENTS:p['properties'][quantity]['value']=None
        with self.assertRaises(ValueError):nws.normalize(p,now)
    def test_raw_and_normalized_files_reconcile_and_detect_tamper(self):
        raw=json.dumps(payload(datetime.now(timezone.utc)-timedelta(minutes=10))).encode()
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);nws.fetch(folder,lambda *a,**k:io.BytesIO(raw))
            loaded=nws.load(folder);self.assertEqual(len(loaded['records']),1)
            (folder/loaded['metadata']['raw_snapshot']).write_text('{}')
            with self.assertRaises(ValueError):nws.load(folder)

if __name__=='__main__':unittest.main()
