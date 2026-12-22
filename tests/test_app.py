import gzip, unittest
import numpy as np
from unittest.mock import patch
import app

class SnapshotTests(unittest.TestCase):
    def test_catalog_and_evidence(self):
        app.catalog.cache_clear(); app.tile_data.cache_clear()
        with patch.object(app,'get_file',side_effect=OSError('offline test')):
            c=app.app.test_client()
            assert c.get('/healthz').status_code==200
            assert c.get('/api/catalog').status_code==200
            cases=[(0,2065672,500000),(1,270764,120000)]
            for i,n,display in cases:
                m=c.get(f'/api/tile/{i}').json
                self.assertEqual(m['point_count'],n)
                self.assertEqual(m['display_count'],display)
                a=np.frombuffer(gzip.decompress(c.get(f'/api/tile/{i}/points').data),dtype='<f4').reshape(-1,4)
                self.assertEqual(len(a),display)
                if i==0:
                    self.assertEqual(int((a[:,3]==65).sum()),236)
                    self.assertEqual(int((a[:,3]==66).sum()),990)
                else: self.assertEqual(set(a[:,3]),{0.0})
            self.assertEqual(c.get('/api/tile/99').status_code,404)
        app.catalog.cache_clear(); app.tile_data.cache_clear()

class WeatherTests(unittest.TestCase):
    def test_replay_contract(self):
        c=app.app.test_client()
        g=c.get('/api/weather/grid').json
        self.assertGreater(g['measured_cells'],10000)
        self.assertGreater(g['inlets_in_grid'],0)
        self.assertEqual(c.get('/api/weather/run/nope').status_code,404)
        import base64
        for scenario in ('blocked','limited','open'):
            r=c.get('/api/weather/run/'+scenario).json
            self.assertEqual(len(r['stats']),61)
            self.assertLess(abs(r['mass_balance_residual_ft3']),0.001)
            self.assertEqual(len(gzip.decompress(base64.b64decode(r['frames_b64']))),61*g['nx']*g['ny']*2)
            self.assertTrue(all(v['stored_ft3']>=0 for v in r['stats']))
            event=next(v for v in r['stats'] if v['utc']=='2025-06-26T02:00:00Z')
            self.assertGreater(event['road_max_ft'],0)
if __name__=='__main__': unittest.main()
