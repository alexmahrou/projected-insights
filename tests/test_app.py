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
class SkylineTests(unittest.TestCase):
    def test_skyline_alignment(self):
        import hashlib,io
        from PIL import Image
        c=app.app.test_client()
        m=c.get('/api/weather/skyline-info').get_json()
        if not m.get('available'): self.skipTest('Optional camera source unavailable')
        self.assertEqual(len(m['frames']),61)
        self.assertEqual(m['frames'][0]['source_frame'],434)
        self.assertEqual(m['frames'][29]['model_utc'],'2025-06-26T02:00:00Z')
        self.assertEqual(m['frames'][29]['camera_mdt_minute'],'20:00')
        self.assertEqual(m['frames'][-1]['source_frame'],494)
        r=c.get('/api/weather/skyline')
        self.assertEqual(r.status_code,200)
        self.assertEqual(hashlib.sha256(r.data).hexdigest(),m['sprite_sha256'])
        self.assertEqual(Image.open(io.BytesIO(r.data)).size,(3200,2408))
        run=c.get('/api/weather/run/limited').get_json()
        self.assertEqual([f['model_utc'] for f in m['frames']],[f['utc'] for f in run['stats']])
class RadarLoopTests(unittest.TestCase):
    def test_radar_sampling(self):
        import hashlib,io
        from datetime import datetime
        from PIL import Image
        c=app.app.test_client()
        m=c.get('/api/weather/radar-info').get_json()
        if not m.get('available'): self.skipTest('Optional radar source unavailable')
        frames=m['frames']
        self.assertEqual(len(frames),25)
        self.assertEqual(len({x['sha256'] for x in frames}),25)
        self.assertEqual(frames[0]['utc'],'2025-06-26T01:00:00Z')
        self.assertEqual(frames[12]['utc'],'2025-06-26T02:00:00Z')
        self.assertEqual(frames[-1]['utc'],'2025-06-26T03:00:00Z')
        r=c.get('/api/weather/radar')
        self.assertEqual(r.status_code,200)
        self.assertEqual(hashlib.sha256(r.data).hexdigest(),m['sprite_sha256'])
        self.assertEqual(Image.open(io.BytesIO(r.data)).size,(2400,1800))
        run=c.get('/api/weather/run/limited').get_json()
        for stat in run['stats']:
            f=max(x['utc'] for x in frames if x['utc']<=stat['utc'])
            lag=(datetime.fromisoformat(stat['utc'])-datetime.fromisoformat(f)).total_seconds()
            self.assertGreaterEqual(lag,0)
            self.assertLess(lag,300)
class DecisionEndpointTests(unittest.TestCase):
    def test_persisted_comparison(self):
        c=app.app.test_client()
        q=c.get('/api/weather/decision')
        self.assertEqual(q.status_code,200,q.get_json())
        d=q.get_json()
        self.assertEqual(d['event_index'],29)
        self.assertEqual(d['scenario_order'],['blocked','limited','open'])
        self.assertGreater(len(d['shortlist']['features']),0)
        self.assertEqual(d['shortlist']['features'][0]['properties']['rank'],1)
        for feat in d['shortlist']['features']:
            lon,lat=feat['geometry']['coordinates']
            self.assertTrue(-105.02<lon<-105.0 and 39.77<lat<39.80)
            p=feat['properties']
            self.assertLessEqual(p['inferred_exposed_cells'],p['exposed_cells_any_scenario'])
            self.assertEqual(len(p['limited']['frame_depth_ft']),61)
class RegionalContextTests(unittest.TestCase):
    def test_context_contract(self):
        import base64
        c=app.app.test_client()
        with c.get('/api/weather/context') as response:
            self.assertEqual(response.status_code,200)
            q=response.json
            if not q.get('available'):self.skipTest('Optional regional source unavailable')
            self.assertEqual(q['crs'],6430)
            self.assertEqual(q['display_resolution_ft'],40)
            self.assertGreater(q['building_counts']['roofparts_rendered'],5000)
            self.assertGreater(q['road_features'],400)
            for k in ['terrain','roof_mesh','wall_mesh','roads']:
                a=np.frombuffer(gzip.decompress(base64.b64decode(q[k]['positions_gzip_b64'])),dtype='<f4').reshape(-1,3)
                self.assertEqual(len(a),q[k]['vertices'])
                self.assertTrue(np.isfinite(a).all())
class RwisTests(unittest.TestCase):
    def test_independent_road_sensor(self):
        c=app.app.test_client()
        with c.get('/api/weather/rwis') as r:
            self.assertEqual(r.status_code,200)
            q=r.json
            self.assertEqual(q['station'],'CO220')
            samples={x['utc']:x for x in q['observations']}
            self.assertEqual(samples['2025-06-26T01:50:00Z']['pavement_status'],'Dry')
            self.assertEqual(samples['2025-06-26T02:10:00Z']['pavement_status'],'Wet')
            self.assertNotIn('2025-06-26T02:00:00Z',samples)
class ImageryTests(unittest.TestCase):
    def test_regional_orthophoto_contract(self):
        import hashlib
        from PIL import Image
        import io
        c=app.app.test_client()
        with c.get('/api/weather/regional-ortho-info') as r:
            self.assertEqual(r.status_code,200)
            m=r.json
            if not m.get('available'):self.skipTest('Optional regional orthophoto unavailable')
            self.assertEqual(m['epsg'],6430)
            self.assertEqual(m['bbox'],[3135000,1160900,3142600,1167500])
            self.assertEqual(m['coverage_fraction'],1.0)
            self.assertEqual(m['pixel_size_ft_us'],4)
        with c.get('/api/weather/regional-ortho') as r:
            self.assertEqual(r.status_code,200)
            self.assertEqual(hashlib.sha256(r.data).hexdigest(),m['jpeg_sha256'])
            self.assertEqual(Image.open(io.BytesIO(r.data)).size,(1900,1650))
    def test_orthophoto_contract(self):
        import hashlib
        c=app.app.test_client()
        with c.get('/api/weather/ortho-info') as r:
            self.assertEqual(r.status_code,200)
            m=r.json
            self.assertEqual(m['epsg'],6430)
            self.assertEqual(m['bbox'],[3138000,1163780,3139600,1164700])
            self.assertEqual(m['acquired'],'2023-09-25')
        if m['available']:
            with c.get('/api/weather/ortho') as r:
                self.assertEqual(r.status_code,200)
                self.assertEqual(hashlib.sha256(r.data).hexdigest(),m['jpeg_sha256'])
        with c.get('/methods') as r:
            self.assertEqual(r.status_code,200)
            self.assertIn(b'0.125 s',r.data)
            self.assertIn(b'NAIP',r.data)
if __name__=='__main__': unittest.main()



