import pathlib,gzip,base64,json,hashlib,numpy as np
p=pathlib.Path(__file__).resolve().parent;d=p/'app-stage/data/benchmark'
def read(k):return json.load(gzip.open(d/(k+'.json.gz'),'rt'))
a=read('hec-control10'); b=read('anuga-control10');c=json.loads((p/'fv-control10.json').read_text());arr=np.load(p/'fv-control10-fields.npz');terrain=np.frombuffer(gzip.decompress(base64.b64decode(b['grid_b64'])),dtype='<i4').reshape(92,160)
assert np.array_equal(terrain,np.round(arr['terrain'][::-1]*304.8006096).astype('<i4'))
s=[]
for r,t in zip(c['stats'],a['stats']):
 s.append(dict(utc=t['utc'],rate_sample_utc=t['rate_sample_utc'],mmh=t['mmh'],road_max_ft=round(r['road_max_ft'],4),road_p95_ft=round(r['road_p95_ft'],4),road_area_over_1ft=r['road_area_over_1ft'],received_ft3=round(r['received_ft3'],2),stored_ft3=round(r['stored_ft3'],2),drained_ft3=0,boundary_ft3=0,error_ft3=round(r['error_ft3'],8)))
out={k:b[k] for k in ['shape','format','grid_b64','provenance_b64','terrain_provenance_counts']}
out.update(scenario='fv-control10',label='Projected FV Manning · closed control / 10 ft grid',benchmark=True,closed_control=True,solver_version=c['solver'],runner='Verified JellyBean Python CLI',seconds=c['elapsed_s'],stats=s,max_road_depth_ft=max(v['road_max_ft'] for v in s),mass_balance_error_pct=abs(c['stats'][-1]['error_ft3']/c['stats'][-1]['received_ft3']*100),frames_b64=base64.b64encode(gzip.compress(np.clip(np.round(arr['depth'][:,::-1,:]*304.8006096),0,65534).astype('<u2').tobytes(),mtime=0)).decode(),method='Original donor-limited Manning diffusive finite-volume algorithm; 10 ft quadrilateral cells, 0.125 s step; closed edges, uniform n=.025, identical historical HEC terrain and delivered rainfall; no drains, infiltration or external inflow. Numerical control, not event prediction.',extra={'terrain_sha256':c['terrain_sha256'],'delivered_rain_mm':c['rain_mm'],'solver_script_sha256':hashlib.sha256((p/'fv_control10.py').read_bytes()).hexdigest()})
(d/'fv-control10.json.gz').write_bytes(gzip.compress(json.dumps(out,separators=(',',':')).encode(),mtime=0))
cat=json.loads((d/'catalog.json').read_text());cat['results']=[r for r in cat['results'] if r['id']!='fv-control10'];cat['results'].append({'id':out['scenario'],'label':out['label'],'solver':out['solver_version'],'closed_control':True,'event_depth_ft':s[29]['road_max_ft'],'peak_depth_ft':out['max_road_depth_ft'],'volume_error_pct':out['mass_balance_error_pct'],'seconds':out['seconds']});(d/'catalog.json').write_text(json.dumps(cat,indent=2))
comparison={'note':'Matched 10-ft closed-domain numerical controls only; identical terrain and delivered rainfall, dry start, n=.025; no boundary flux, infiltration or drains. Different numerical methods/subgrid representations. Not field forecast.','times':[t['utc'] for t in s],'curves':[
{'id':'fv-control10','name':'Projected FV','color':'#81d4fa','depth_ft':[t['road_max_ft'] for t in s]},
{'id':'hec-control10','name':'HEC-RAS','color':'#ffd079','depth_ft':[t['road_max_ft'] for t in a['stats']]},
{'id':'anuga-control10','name':'ANUGA','color':'#ce9aff','depth_ft':[t['road_max_ft'] for t in b['stats']]}]}
(p/'app-stage/static/model-control.json').write_text(json.dumps(comparison,separators=(',',':')))
print('FV',len(s),s[29]['road_max_ft'],out['max_road_depth_ft'],out['mass_balance_error_pct'])

