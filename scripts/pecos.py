"""Retrospective sag screening at I-70/Pecos. No hydraulic model or actual flood footprint."""
import io,json,gzip
import laspy,numpy as np,pyarrow.parquet as pq
GIS='https://arpa-i-insights.s3.us-west-2.amazonaws.com/labels/gis-surface/v1/index/gis-surface-labels-index.geoparquet'
NOAA='https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/StormEvents_details-ftp_v1.0_d2025_c20261119.csv.gz'
HANDBOOK='https://old.mhfd.org/wp-content/uploads/2019/12/Denver_Flood_Protection_Handbook.pdf#page=10'
NAMES={110:'Below 5227 ft',111:'5227–5230 ft',112:'5230–5235 ft',113:'5235–5240 ft',114:'5240–5245 ft',115:'5245–5250 ft',116:'5250+ ft'}
ORIGIN=[3138000.,1164000.,5220.]
KNOTS=[0,200,400,600,800,1000,1200,1400,1600]
CENTER=[323,301,278,268,264,284,316,351,382]

def build_pecos(target,read,cats):
 ids={f'DRCOG_X{x:03d}_Y{y:03d}' for x in [88,89] for y in [42,43,44,45]}
 rows=[r for r in pq.read_table(io.BytesIO(read(GIS,20*1024*1024))).to_pylist() if r['id'] in ids]
 if len(rows)!=8: raise ValueError('Missing Pecos GIS tiles')
 road=[];ground=[];context=[];source_count=0;sources=[];wkt=''
 for r in sorted(rows,key=lambda r:r['id']):
  d=laspy.read(io.BytesIO(read(r['https_path'],64*1024*1024))); assert len(d.points)==r['pc:count'];source_count+=len(d.points)
  assert r['proj:epsg']==6430 and str(r['datetime']).startswith('2025-06-13')
  cwkt=next(str(v.string) for v in d.header.vlrs if v.record_id==2112);assert '6430' in cwkt and '6360' in cwkt;wkt=cwkt
  cls=np.asarray(d.classification); c=cls==11
  pts=np.column_stack((np.asarray(d.x)-ORIGIN[0],np.asarray(d.y)-ORIGIN[1],np.asarray(d.z),cls))
  ground.append(pts[np.isin(cls,[2,11,64,65])].astype(np.float32))
  rng0=np.random.default_rng(int(r['id'][-3:])+int(r['id'][7:10]) if r['id'][7:10].isdigit() else len(sources)+123)
  bg=np.flatnonzero(~c); ids0=rng0.choice(bg,min(len(bg),45000),replace=False);context.append(pts[ids0].astype(np.float32))
  road.append(np.column_stack((np.asarray(d.x)[c],np.asarray(d.y)[c],np.asarray(d.z)[c])));sources.append({'id':r['id'],'url':r['https_path'],'source_points':len(d.points),'road_points':int(c.sum())})
 a=np.concatenate(road); del road; n=len(a);x=a[:,0]-ORIGIN[0];y=a[:,1]-ORIGIN[1];z=a[:,2]; mid=np.interp(x,KNOTS,CENTER)
 # Manually traced plan-view mainline (42 ft half-width); no elevation threshold for selecting road alignment.
 main=(np.abs(y-mid)<42)&(x>=0)&(x<=1600)
 p=[]
 for lo in range(0,1600,25):
  zz=z[main&(x>=lo)&(x<lo+25)]
  # Overpass deck occupies 675–725ft. Lower pavement is occluded; mask rather than treating deck as highway.
  if 675<=lo<725 or len(zz)<50:p.append({'station':lo+12.5,'median':None});continue
  p.append({'station':lo+12.5,'median':float(np.median(zz)),'p10':float(np.quantile(zz,.1)),'p90':float(np.quantile(zz,.9)),'count':len(zz)})
 low=min((r for r in p if r['median'] is not None),key=lambda r:r['median'])
 def med(lo,hi):return float(np.median(z[main&(x>=lo)&(x<hi)]))
 west=med(100,200);east=med(1400,1500);rng=np.random.default_rng(20261222);sel=rng.choice(n,550000,replace=False);bands=np.digitize(z,[5227,5230,5235,5240,5245,5250])+110;counts=np.bincount(bands,minlength=256);xyz=np.column_stack((x[sel],z[sel]-ORIGIN[2],-y[sel],bands[sel])).astype('<f4');idx=len(cats)
 # Threshold scenario uses observed low-bin median as reference, not measured event water-surface elevation.
 ctx=np.concatenate(context);ctx_xyz=np.column_stack((ctx[:,0],ctx[:,2]-ORIGIN[2],-ctx[:,1],np.where(ctx[:,3]==1,120,np.where(ctx[:,3]==2,121,np.where(ctx[:,3]==64,122,123))))).astype('<f4');xyz=np.concatenate([xyz,ctx_xyz]);NAMES.update({120:'Other scene returns',121:'Ground',122:'Sidewalk',123:'Driveway'});counts2=np.bincount(xyz[:,3].astype(int),minlength=256);
 meta={'id':'DRCOG_PECOS_8_TILE_SCREEN','sortie':'DRCOG','epsg':6430,'origin':ORIGIN,'scale':1,'qc_tier':None,'unit':'US survey foot','vertical_frame':'NAVD88 height (EPSG:6360), US survey ft','canonical_wkt':wkt,'point_count':n,'source_all_points':source_count,'display_count':len(xyz),'source':GIS,'raw_source':sources[0]['url'],'sources':sources,'counts':{str(k):int(v) for k,v in enumerate(counts2) if v},'counts_are_sampled':True,'classes':NAMES,'bounds':[xyz[:,:3].min(axis=0).tolist(),xyz[:,:3].max(axis=0).tolist()],'snapshot':True,'mode':'weather_twin','anchor_local':[low['station'],low['median']-ORIGIN[2],-float(np.interp(low['station'],KNOTS,CENTER))],'profile':p,'profile_knots':KNOTS,'profile_center':CENTER,'low':low,'west':west,'east':east,'story':{'title':'I-70 / Pecos · June 25, 2025','date':'2025-06-25','source_date':'2025-06-13','description':'NOAA Storm Events ID 1257160 reports flooding near the Pecos Street interchange, about 1–2 ft standing water and most lanes impassable. The pre-event LiDAR shows a low mainline roadway below both approaches. Denver identified this underpass as flood-prone in 2003. This case rediscovers a known susceptibility; exact flooded lanes and depths are not mapped.','source_name':'NOAA Storm Events 2025, event 1257160','news':NOAA,'location_source':'https://www.fhwa.dot.gov/hfl/projects/co_bridge_replacement_i70.pdf#page=14','anchor_name':'Lowest observed mainline profile bin (not incident location)','history':HANDBOOK}}
 (target/f'{idx}.json').write_text(json.dumps(meta,indent=2));(target/f'{idx}.bin.gz').write_bytes(gzip.compress(xyz.tobytes(),compresslevel=6));cats.append({'id':meta['id'],'sortie':'DRCOG','proj:epsg':6430,'pc:count':n,'label:n_classes_present':0,'fixture':True,'mode':'weather_twin','title':meta['story']['title']});print('Pecos roads',n,'all points',source_count,'low',low['median'],'approaches',west,east,flush=True)
 from weather import prepare_grid,drainage,ROOT
 ground=np.concatenate(ground)
 prepare_grid(ground,np.column_stack((x,y,z)),drainage(read),target)
 del ground
 rain=json.loads((ROOT/'data'/'rain.json').read_text());(target/'weather-rain.json').write_text(json.dumps(rain))
 # Legacy v1 solver results are retired. Corrected native snapshots are versioned in data/benchmark.
