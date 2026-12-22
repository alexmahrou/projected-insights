import urllib.request,io,json,concurrent.futures,hashlib
import pyarrow.parquet as pq,laspy,numpy as np
from pathlib import Path
T=Path('/tmp/anchor');B='https://arpa-i-insights.s3.us-west-2.amazonaws.com/';ids={f'DRCOG_X{x:03d}_Y{y:03d}' for x in [88,89] for y in [42,43,44,45]}
def read(url):
 with urllib.request.urlopen(url,timeout=90) as r:return r.read()
index=B+'labels/gis-surface/v1/index/gis-surface-labels-index.geoparquet';rows=[r for r in pq.read_table(io.BytesIO(read(index))).to_pylist() if r['id'] in ids];assert len(rows)==8
print('index fields',rows[0].keys(),flush=True); print('first',{k:str(v)[:300] for k,v in rows[0].items() if 'path' in k or k in ['datetime','proj:epsg','pc:count','id']},flush=True)
def get(r):
 raw=read(r['https_path']);d=laspy.read(io.BytesIO(raw));cls=np.asarray(d.classification);print(r['id'],len(cls),str(r['datetime']),d.header.scales,hashlib.sha256(raw).hexdigest(),flush=True); assert len(cls)==r['pc:count'];assert r['proj:epsg']==6430 and str(r['datetime']).startswith('2025-06-13');wkt=next(v.string for v in d.header.vlrs if v.record_id==2112);assert '6430' in wkt and '6360' in wkt
 pts=np.column_stack((np.asarray(d.x),np.asarray(d.y),np.asarray(d.z),cls)); np.savez_compressed(T/(r['id']+'.npz'),ground=pts[np.isin(cls,[2,11,64,65])]);
 return dict(id=r['id'],source=r['https_path'],sha256=hashlib.sha256(raw).hexdigest(),date=str(r['datetime']),wkt=wkt,count=len(cls),class_counts={str(c):int(n) for c,n in zip(*np.unique(cls,return_counts=True))})
with concurrent.futures.ThreadPoolExecutor(4) as p:meta=list(p.map(get,sorted(rows,key=lambda r:r['id'])))
(T/'insights_sources.json').write_text(json.dumps(meta,indent=2))
