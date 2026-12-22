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
  assert frames.shape==(150,92,160) and len(d['stats'])==150 and z.size==p.size==14720
  assert np.all(z>0) and (p==4).sum()>0 and d['stats'][29]['utc']=='2025-06-26T02:00:00Z'
  assert d['stats'][29]['road_max_ft']==rec['event_depth_ft']
  assert abs(d['mass_balance_error_pct'])<1 and d['benchmark']
 assert c.post('/api/internal/verified-runtime/0',data=b'garbage').status_code==404
 assert c.post('/api/internal/verified-runtime/0',headers={'Authorization':'Bearer not-authorized'},data=b'garbage').status_code==404
def test_corrected_terrain_and_flow():
 from scripts.benchmark_api import ROOT
 series=json.loads((ROOT/'static/model-control.json').read_text()); assert len(series['times'])==150 and len(series['curves'])==2
 assert series['times'][-1]=='2025-06-26T06:00:00Z'
 audit=json.loads(gzip.decompress((ROOT/'static/flow-audit.json.gz').read_bytes()))
 for curve in series['curves']:
  replay=load_benchmark(curve['id']); flow=audit['cases'][curve['id']]
  assert replay['extra']['terrain_revision']=='bridge-v2' and replay['extra']['cloud_replay_requalification']=='pending'
  assert curve['depth_ft']==[r['road_max_ft'] for r in replay['stats']]
  assert all(x['rate_sample_utc'] is None and x['mmh']==0 for x in replay['stats'][61:])
  assert flow['hdf_sha256']==replay['extra']['native_hdf_sha256']
  assert np.asarray(flow['velocity_ft_s']).shape==(150,100)
  assert np.asarray(flow['boundary_q_stage']).shape==(150,64,2)
  assert all(len(e[2])==151 for e in flow['edges'])
  assert np.all(np.asarray(flow['boundary_q_stage'])[:,:,0]>=0)
 assert abs(load_benchmark('hec-native-open')['stats'][29]['road_max_ft']-load_benchmark('hec-candidate-open')['stats'][29]['road_max_ft'])<.05
