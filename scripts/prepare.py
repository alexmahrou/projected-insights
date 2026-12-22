"""Build reproducible data snapshots and vendored web dependencies from public sources."""
from pathlib import Path
import base64, gzip, hashlib, io, json, tempfile, urllib.request, urllib.parse
import laspy
import numpy as np
import pyarrow.parquet as pq
ROOT=Path(__file__).resolve().parents[1]
BASE='https://arpa-i-insights.s3.us-west-2.amazonaws.com/'
INDEX=BASE+'labels/manual-semantic/v1/index/manual-semantic-labels-index.geoparquet'
IDS=['DRCOG_X169_Y037','I70H_X018_Y049']
CLASSES={0:'Unclassified',10:'Rail',11:'Road',14:'Power line',17:'Bridge',64:'Traffic signal',65:'Light pole',66:'Utility box',67:'Misc. infrastructure',68:'Guardrail',69:'Other barrier',70:'Trail',71:'Sidewalk',72:'Driveway',73:'Other vehicular surface'}

def read(url,cap):
    with urllib.request.urlopen(url,timeout=60) as res:
        data=res.read(cap+1)
    if len(data)>cap: raise RuntimeError('Public asset exceeds byte limit')
    return data

def header(url,expected):
    req=urllib.request.Request(url,headers={'Range':'bytes=0-262143'})
    with urllib.request.urlopen(req,timeout=30) as res: b=res.read(262144)
    with laspy.open(io.BytesIO(b),read_evlrs=False) as f:
        if f.header.point_count != expected: raise ValueError('Source point count mismatch')
        wkt=next(str(v.string) for v in f.header.vlrs if v.record_id==2112)
    return wkt

def build():
    target=ROOT/'fixtures';target.mkdir(exist_ok=True)
    rows=pq.read_table(io.BytesIO(read(INDEX,2*1024*1024))).to_pylist(); cats=[]
    for i,id in enumerate(IDS):
        r=next(x for x in rows if x['id']==id); data=laspy.read(io.BytesIO(read(r['https_path'],64*1024*1024)))
        cls=np.asarray(data.classification,dtype=np.uint8); counts=np.bincount(cls,minlength=256); n=len(cls)
        if n != r['pc:count']: raise ValueError('Label point count mismatch')
        rare=np.isin(cls,[10,14,17,64,65,66,67,68,69,70,71,72,73]); ri=np.flatnonzero(rare); common=np.flatnonzero(~rare); cap=500000 if i==0 else 120000; rng=np.random.default_rng(20261222)
        sel=np.concatenate((ri,rng.choice(common,min(len(common),cap-len(ri)),replace=False))); rng.shuffle(sel)
        scale=float(r['norm:scale']); origin=[float(r['norm:offset_'+a]) for a in 'xyz']; xyz=np.column_stack((np.asarray(data.x)[sel],np.asarray(data.z)[sel],-np.asarray(data.y)[sel]))*scale; packed=np.column_stack((xyz,cls[sel])).astype('<f4')
        wkt=header(r['source_lidar_https_path'],n); vert='NAVD88 height (EPSG:6360), US survey ft' if '6360' in wkt else 'See original WKT'
        meta={'id':id,'sortie':r['sortie'],'epsg':r['proj:epsg'],'origin':origin,'scale':scale,'qc_tier':r['qc_tier'],'unit':'US survey foot','vertical_frame':vert,'canonical_wkt':wkt,'point_count':n,'display_count':len(sel),'source':r['https_path'],'raw_source':r['source_lidar_https_path'],'counts':{str(c):int(n) for c,n in enumerate(counts) if n},'classes':CLASSES,'bounds':[packed[:,:3].min(axis=0).tolist(),packed[:,:3].max(axis=0).tolist()],'snapshot':True}
        (target/f'{i}.json').write_text(json.dumps(meta,indent=2));(target/f'{i}.bin.gz').write_bytes(gzip.compress(packed.tobytes(),compresslevel=6)); cats.append({'id':id,'sortie':r['sortie'],'proj:epsg':r['proj:epsg'],'pc:count':n,'label:n_classes_present':int(sum(c!=0 and ct>0 for c,ct in enumerate(counts))),'fixture':True});print('snapshot',id,n,len(sel))
    from incident_baselines import build_incidents
    build_incidents(target,read,cats)
    from pecos import build_pecos
    build_pecos(target,read,cats)
    try:
        from skyline import prepare_skyline
        prepare_skyline(target,read)
    except Exception as e:
        print("Skyline context unavailable; replay unaffected:",type(e).__name__,str(e)[:150],flush=True)
        (target/"skyline.json").write_text(json.dumps({"available":False,"message":"Archived camera source temporarily unavailable"}))
    try:
        from radar_loop import prepare_radar
        prepare_radar(target,read)
    except Exception as e:
        print("Radar context unavailable; replay unaffected:",type(e).__name__,str(e)[:150],flush=True)
        (target/"radar.json").write_text(json.dumps({"available":False,"message":"Archived radar source temporarily unavailable"}))
    from imagery import prepare_imagery
    prepare_imagery(target,read)
    from regional_imagery import prepare_regional_imagery
    prepare_regional_imagery(target,read)
    try:
        from context import build_context
        build_context(target,read)
    except Exception as e:
        print("Regional context unavailable; measured twin unaffected:",type(e).__name__,str(e)[:160],flush=True)
        (target/"weather-context.json").write_text(json.dumps({"available":False,"message":"Regional context temporarily unavailable"}))
    (target/'catalog.json').write_text(json.dumps(cats,indent=2))
    vendor=ROOT/'static'/'vendor';vendor.mkdir(exist_ok=True)
    for name,sub,sha in [('three.module.js','build/three.module.js','0a3368c165eea773490aec7b77c22de70e3eac288503409256fdbf4d12578416'),('OrbitControls.js','examples/jsm/controls/OrbitControls.js','80efaadea4f8a636a65fb0bd08bfef62f3d93a0bb94e2e7500f23176c5c07f4e'),('THREE-LICENSE.txt','LICENSE','4c40a1ef62450b857c3b2aaf294936304cd552d965fbcd9d32d4c5bcf4ba4454')]:
        b=read('https://cdn.jsdelivr.net/npm/three@0.169.0/'+sub,4*1024*1024)
        if hashlib.sha256(b).hexdigest()!=sha: raise ValueError('Vendor SHA mismatch: '+name)
        (vendor/name).write_bytes(b)

if __name__=='__main__':build()


