import base64,gzip,json,os
import numpy as np
from flask import Flask
from scripts.benchmark_api import register_benchmark_routes,load_benchmark,CATALOG,MANIFEST
def test_replay_schema(monkeypatch):
 monkeypatch.delenv('DATABASE_URL',raising=False)
 app=Flask(__name__);register_benchmark_routes(app);c=app.test_client()
 assert c.get('/api/weather/benchmark/catalog').status_code==200
 assert c.get('/api/weather/benchmark/run/bogus').status_code==404
 for rec in CATALOG['results']:
  r=c.get('/api/weather/benchmark/run/'+rec['id']);assert r.status_code==200;d=r.get_json()
  frames=np.frombuffer(gzip.decompress(base64.b64decode(d['frames_b64'])),dtype='<u2').reshape(d['shape'])
  z=np.frombuffer(gzip.decompress(base64.b64decode(d['grid_b64'])),dtype='<i4')
  p=np.frombuffer(gzip.decompress(base64.b64decode(d['provenance_b64'])),dtype='u1')
  assert frames.shape==(61,92,160) and len(d['stats'])==61 and z.size==p.size==14720
  assert np.all(z>0) and (p==4).sum()>0 and d['stats'][29]['utc']=='2025-06-26T02:00:00Z'
  assert d['stats'][29]['road_max_ft']==rec['event_depth_ft']
  assert abs(d['mass_balance_error_pct'])<1 and d['benchmark']
 assert c.post('/api/internal/verified-runtime/0',data=b'garbage').status_code==404
 assert c.post('/api/internal/verified-runtime/0',headers={'Authorization':'Bearer not-authorized'},data=b'garbage').status_code==404
def test_correct_model_comparison():
 a=load_benchmark('hec-control10');b=load_benchmark('anuga-control10')
 assert a['closed_control'] and b['closed_control']
 assert abs(a['extra']['delivered_rain_mm']-b['extra']['delivered_rain_mm'])<1e-5
 assert abs(a['stats'][29]['road_max_ft']-b['stats'][29]['road_max_ft'])>0.5
 assert MANIFEST['bytes']==sum(x['size'] for x in MANIFEST['chunks'])
 assert len(MANIFEST['expected_wse_sha256'])==64


def test_three_way_control_and_native_flux():
 from pathlib import Path
 from scripts.benchmark_api import ROOT
 c=json.loads((ROOT/'static/model-control.json').read_text())
 assert len(c['times'])==61 and c['times'][29]=='2025-06-26T02:00:00Z'
 assert len(c['curves'])==3 and len(c['applied_rain_mm_h'])==61
 assert abs(sum(c['applied_rain_mm_h'])/30-29.22269847393)<1e-4
 for curve in c['curves']:
  replay=load_benchmark(curve['id'])
  assert replay['closed_control']
  assert np.array_equal(curve['depth_ft'],[r['road_max_ft'] for r in replay['stats']])
  assert abs(replay['extra']['delivered_rain_mm']-29.22269847393)<1e-5
  assert abs(replay['stats'][-1]['received_ft3']-141128)<1.0
  assert replay['stats'][-1]['boundary_ft3']==0
 a=json.loads(gzip.decompress((ROOT/'static/flow-audit.json.gz').read_bytes()))
 for key,f in a['cases'].items():
  replay=load_benchmark(key)
  assert f['hdf_sha256']==replay['extra']['native_hdf_sha256']
  assert np.asarray(f['velocity_ft_s']).shape==(61,100)
  assert np.asarray(f['velocity_wse_local_ft']).shape==(61,100)
  assert np.asarray(f['boundary_q_stage']).shape==(61,64,2)
  assert np.all(np.asarray(f['boundary_q_stage'])[:,:,0]>=0)
  normals=np.asarray(f['velocity_faces'])[:,2:4]
  assert np.allclose(np.linalg.norm(normals,axis=1),1,atol=1e-4)
  assert len(f['edges'])==4 and all(len(e[2])==62 for e in f['edges'])
  assert sum(e[2][30] for e in f['edges'])>0
