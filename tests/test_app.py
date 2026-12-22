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

if __name__=='__main__': unittest.main()
