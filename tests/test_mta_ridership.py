import contextlib,copy,io,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import ingest_mta_ridership as mta

def record(**changes):
    row={'transit_timestamp':'2024-01-01T00:00:00.000','station_complex_id':'1',
         'station_complex':'Example station','borough':'Queens','transit_mode':'subway',
         'ridership':'10.0','transfers':'2.0','source_rows':'6'}
    row.update(changes);return row

class MtaRidershipTests(unittest.TestCase):
    def test_local_hour_and_transfer_subset(self):
        row=mta.normalize([record()])[0]
        self.assertEqual(row['transit_timestamp'],'2024-01-01T00:00:00')
        self.assertEqual(mta.totals([row]),{'source_rows':6,'ridership':'10.0','transfers':'2.0'})
        with self.assertRaises(ValueError):mta.normalize([record(transfers='11')])
    def test_invalid_dates_identity_and_measurements(self):
        for changes in ({'transit_timestamp':'2024-02-01T00:00:00'},
                        {'transit_timestamp':'2024-01-01T00:30:00'},
                        {'transit_timestamp':'2024-01-01T00:00:00Z'},
                        {'ridership':'NaN'},{'ridership':'-1'},{'ridership':None},
                        {'source_rows':'1.5'},{'station_complex_id':'../1'}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):mta.normalize([record(**changes)])
        with self.assertRaises(ValueError):mta.normalize([record(),record()])
    def test_station_modes_stay_separate(self):
        rows=mta.normalize([record(),record(transit_mode='tram')])
        stations=mta.station_dimension(rows)
        self.assertEqual(len(stations),2)
        self.assertEqual({x['station_key'] for x in stations},{'subway:1','tram:1'})
        with self.assertRaises(ValueError):mta.station_dimension(mta.normalize([record(),record(transit_timestamp='2024-01-02T00:00:00',borough='Brooklyn')]))
    def test_query_is_bounded_and_deterministic(self):
        self.assertIn('%24offset=50000',mta.url_for(50000))
        self.assertIn('2024-02-01',mta.url_for())
        with self.assertRaises(ValueError):mta.url_for(-1)
    def fake_download(self,url):
        if url==mta.CATALOG:return {'id':'wujg-7c2s','attribution':'Metropolitan Transportation Authority','rowsUpdatedAt':1},'a'*64
        if url==mta.url_for():return [{'source_rows':'6','ridership':'10.0','transfers':'2.0'}],'b'*64
        return [record()],'c'*64
    def test_fetch_load_and_tamper(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(mta,'download',side_effect=self.fake_download),contextlib.redirect_stdout(io.StringIO()):
            root=Path(tmp);result=mta.fetch(root)
            self.assertEqual(result['station_hours'],1)
            self.assertEqual(mta.load(root)['metadata']['totals']['source_rows'],6)
            with self.assertRaises(FileExistsError):mta.fetch(root)
            path=root/(mta.STEM+'.json');rows=json.loads(path.read_text());rows[0]['ridership']=20;path.write_text(json.dumps(rows))
            with self.assertRaises(ValueError):mta.load(root)
    def test_incomplete_page_fails_before_publishing(self):
        def truncated(url):
            value,sha=self.fake_download(url)
            if url!=mta.CATALOG and url!=mta.url_for():value=[]
            return value,sha
        with tempfile.TemporaryDirectory() as tmp,patch.object(mta,'download',side_effect=truncated),contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(ValueError):mta.fetch(Path(tmp))
            self.assertFalse((Path(tmp)/(mta.STEM+'.manifest.json')).exists())
    def test_dataset_revision_during_fetch_is_rejected(self):
        calls=0
        def revision(url):
            nonlocal calls
            value,sha=self.fake_download(url)
            if url==mta.CATALOG:
                calls+=1;value['rowsUpdatedAt']=calls
            return value,sha
        with tempfile.TemporaryDirectory() as tmp,patch.object(mta,'download',side_effect=revision),contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(ValueError):mta.fetch(Path(tmp))

if __name__=='__main__':unittest.main()
