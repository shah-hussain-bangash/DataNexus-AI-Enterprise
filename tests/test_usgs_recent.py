import io,json,sys,tempfile,unittest
from datetime import datetime,timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import ingest_usgs_recent as recent

def payload(ms):
    return {'type':'FeatureCollection','metadata':{'url':recent.URL,'status':200,'generated':ms,'count':1},
            'features':[{'type':'Feature','id':'event1','geometry':{'type':'Point','coordinates':[-117,35,5]},
             'properties':{'mag':2.9,'time':ms-60000,'updated':ms-30000,'place':'Example','status':'automatic','type':'earthquake'}}]}

class RecentSeismicTests(unittest.TestCase):
    def test_reconcile_event_count_and_coordinates(self):
        p=payload(1795783588000);rows,stamp=recent.normalize(p,1795783589000)
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]['latitude'],35)
        p['metadata']['count']=2
        with self.assertRaises(ValueError):recent.normalize(p,stamp+1000)
    def test_reject_stale_future_duplicate_and_bad_measurement(self):
        ms=1795783588000
        for elapsed in (recent.MAX_AGE_MS+1,-60001):
            with self.assertRaises(ValueError):recent.normalize(payload(ms),ms+elapsed)
        p=payload(ms);p['features']*=2;p['metadata']['count']=2
        with self.assertRaises(ValueError):recent.normalize(p,ms)
        p=payload(ms);p['features'][0]['properties']['mag']=None
        with self.assertRaises(ValueError):recent.normalize(p,ms)
        p=payload(ms);p['features'][0]['properties']['time']=ms-26*3600000
        with self.assertRaises(ValueError):recent.normalize(p,ms)
    def test_valid_zero_event_feed_is_not_a_failure(self):
        p=payload(1795783588000);p['features']=[];p['metadata']['count']=0
        self.assertEqual(recent.normalize(p,1795783589000)[0],[])
    def test_fetch_load_dedup_and_tamper(self):
        ms=int(datetime.now(timezone.utc).timestamp()*1000)-1000
        raw=json.dumps(payload(ms)).encode()
        def opener(*args,**kwargs):return io.BytesIO(raw)
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);recent.fetch(folder,opener)
            loaded=recent.load(folder);self.assertEqual(len(loaded['records']),1)
            self.assertFalse(loaded['metadata']['continuous'])
            self.assertEqual(recent.fetch(folder,opener)['status'],'same_provider_snapshot_already_present')
            p=folder/loaded['metadata']['snapshot'];p.write_text('[]')
            with self.assertRaises(ValueError):recent.load(folder)
    def test_old_snapshot_loads_without_claiming_freshness(self):
        ms=int(datetime.now(timezone.utc).timestamp()*1000)-1000
        raw=json.dumps(payload(ms)).encode()
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);recent.fetch(folder,lambda *a,**k:io.BytesIO(raw))
            self.assertIn('provider_generated_utc',recent.load(folder)['metadata'])

if __name__=='__main__':unittest.main()
