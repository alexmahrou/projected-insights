"""Bounded pre-incident raw LiDAR snapshots; do not infer incident damage from prior scans."""
from pathlib import Path
import numpy as np,json,gzip,io,laspy
from pyproj import Transformer
INCIDENTS=[
 {'id':'SLC_X053_Y014','sortie':'SLC','epsg':6626,'count':3114732,'anchor':[-111.924753045608,40.7584610406907],'url':'https://arpa-i-insights.s3.amazonaws.com/lidar/v1/data/SLC/Dissemination/L3_laz/253504S0621810W_PHC_SLC_20250616_045353182826_000_007_01_PC3_X053_Y014.copc.laz','title':'Before the flood · Salt Lake City','date':'2026-08-16','source_date':'2025-06-16','description':'A water-main break near 500 South and Emery Street during bridge utility work flooded homes and left a street sinkhole. This survey predates the incident. The marker identifies the official road-centerline junction, not the surveyed break location.','source_name':'Salt Lake City council recap, Oct 6, 2026','news':'https://www.slc.gov/council/october-6-2026-meeting-recap/','location_source':'https://gis.utah.gov/products/sgid/transportation/road-centerlines/','anchor_name':'500 S / Emery St junction (location proxy)'},
 {'id':'I80P1_X046_Y039','sortie':'I80P1','epsg':6626,'count':1600440,'anchor':[-111.742812,40.739382],'url':'https://arpa-i-insights.s3.amazonaws.com/lidar/v1/data/I80P1/Dissemination/L3_laz/265027S0600256W_PHC_I80P1_20250616_06315490777_000_004_01_PC3_X046_Y039.copc.laz','title':'Before the closure · Parleys Canyon','date':'2026-09-03','source_date':'2025-06-16','description':'A sinkhole near I-80 Exit 132 restricted lanes in both directions. This June 2025 survey is a prior corridor baseline. The marker is the UDOT Ranch Exit Overpass center, a location proxy, not the exact hole. Cause and precise defect coordinates were not verified.','source_name':'KPCW Sep 3, 2026, reporting UDOT statement','news':'https://www.kpcw.org/summit-county/2026-09-03/sinkhole-reduces-i-80-lanes-through-parleys-canyon-cause-under-investigation','location_source':'https://services.arcgis.com/pA2nEVnB6tquxgOW/arcgis/rest/services/UDOT_Routes_ALRS/FeatureServer/0/query?where=ROUTE_ID%3D%270080PR13205%27&outFields=*&returnGeometry=true&returnM=true&outSR=4326&f=json','anchor_name':'Exit 132 overpass-center proxy'}]

BANDS={100:'Intensity 0–1,999',101:'Intensity 2,000–2,999',102:'Intensity 3,000–3,999',103:'Intensity 4,000–5,999',104:'Intensity 6,000–7,999',105:'Intensity 8,000+'}
def build_incidents(target,read,cats):
 for i,r in enumerate(INCIDENTS,start=len(cats)):
  data=laspy.read(io.BytesIO(read(r['url'],64*1024*1024)))
  n=len(data.points); assert n==r['count'], 'Raw point count mismatch'
  wkt=next(str(v.string) for v in data.header.vlrs if v.record_id==2112)
  origin=np.asarray((data.header.mins+data.header.maxs)/2,dtype=float)
  x=np.asarray(data.x); y=np.asarray(data.y); z=np.asarray(data.z)
  band=np.digitize(np.asarray(data.intensity),[2000,3000,4000,6000,8000])+100; counts=np.bincount(band,minlength=256)
  e,north=Transformer.from_crs(4326,r['epsg'],always_xy=True).transform(*r['anchor'])
  dist2=(x-e)**2+(y-north)**2; near=dist2<15**2
  if not np.any(near): raise ValueError('Incident-location proxy has no nearby raw returns in tile')
  anchor_z=float(np.median(z[near])); print('raw',r['id'],len(x),'proxy 15ft points',int(np.sum(near)),flush=True)
  # Uniform sample over tile, preserve immediate anchor neighborhood for visual evidence.
  rng=np.random.default_rng(20261222); detailed=np.flatnonzero(dist2<45**2); remaining=np.flatnonzero(dist2>=45**2); cap=550000
  if len(detailed)>cap: sel=rng.choice(detailed,cap,replace=False)
  else: sel=np.concatenate((detailed,rng.choice(remaining,min(len(remaining),cap-len(detailed)),replace=False)))
  rng.shuffle(sel); packed=np.column_stack((x[sel]-origin[0],z[sel]-origin[2],-(y[sel]-origin[1]),band[sel])).astype('<f4')
  meta={'id':r['id'],'sortie':r['sortie'],'epsg':r['epsg'],'origin':origin.tolist(),'scale':1,'qc_tier':None,'unit':'US survey foot','vertical_frame':'NAVD88 (EPSG:6360), ftUS' if '6360' in wkt else 'See original WKT','canonical_wkt':wkt,'point_count':n,'display_count':len(sel),'source':r['url'],'raw_source':r['url'],'counts':{str(k):int(v) for k,v in enumerate(counts) if v},'classes':BANDS,'bounds':[packed[:,:3].min(axis=0).tolist(),packed[:,:3].max(axis=0).tolist()],'snapshot':True,'mode':'incident_baseline','story':{k:r[k] for k in ['title','date','source_date','description','source_name','news','location_source','anchor_name']},'anchor_local':[float(e-origin[0]),float(anchor_z-origin[2]),float(-(north-origin[1]))]}
  (target/f'{i}.json').write_text(json.dumps(meta,indent=2)); (target/f'{i}.bin.gz').write_bytes(gzip.compress(packed.tobytes(),compresslevel=6));cats.append({'id':r['id'],'sortie':r['sortie'],'proj:epsg':r['epsg'],'pc:count':n,'label:n_classes_present':0,'fixture':True,'mode':'incident_baseline','title':r['title']})
