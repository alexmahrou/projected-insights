"""Bounded 2D rainfall-runoff replay. US survey feet, seconds, cubic feet.
Archive forcing from NOAA MRMS; current Denver inventory is context, not verified
2025 operational drainage. No event observations are used for parameter selection.
"""
from pathlib import Path
import json, hashlib, time, gzip, base64
import numpy as np
from pyproj import Transformer
ROOT=Path(__file__).resolve().parents[1]
DX=10.; X0=0.; Y0=-220.; NX=160; NY=92
ORIGIN=np.array([3138000.,1164000.,5220.])
KNOTS=np.arange(0,1601,200)
CENTER=np.array([323,301,278,268,264,284,316,351,382])
SCENARIOS={'blocked':0.,'limited':.5,'open':2.}
AREA=DX*DX
TRANS=Transformer.from_crs(4326,6430,always_xy=True)
INV=Transformer.from_crs(6430,4326,always_xy=True)
DRAIN_SOURCES={
 'inlets':('ODC_UTIL_STMINLET_P',287,'OBJECTID,assetid,installdate,unitkind,inletcount,inletshape,ground_elevation,invert_1,invert_2,invert_3,lifecyclestatus'),
 'mains':('ODC_UTIL_STMMAIN_L',288,'OBJECTID,assetid,installdate,material,pipeshape,width,height,slope,upelev,downelev,measuredlength,upstream_nodeid,downstream_nodeid,lifecyclestatus'),
 'subbasins':('ODC_UTIL_STMCOLSYSSUBBASIN_A',411,'OBJECTID,SUBBASIN_ID,BASIN_ID,AREA_AC,IMPERVIOUS')}
def drainage(read):
 import urllib.parse
 out={}
 for name,(path,layer,fields) in DRAIN_SOURCES.items():
  url=f'https://services1.arcgis.com/zdB7qR0BtYrg0Xpl/ArcGIS/rest/services/{path}/FeatureServer/{layer}/query?'+urllib.parse.urlencode(dict(where='1=1',geometry='-105.012,39.78,-105.001,39.787',geometryType='esriGeometryEnvelope',inSR=4326,outSR=4326,spatialRel='esriSpatialRelIntersects',outFields=fields,returnGeometry='true',f='geojson'))
  d=json.loads(read(url,4*1024*1024)); assert d['type']=='FeatureCollection' and d['features']
  out[name]={'source':url,'features':d['features']}
 return out
def transform(coords):
 a=np.asarray(coords);x,y=TRANS.transform(a[...,0],a[...,1]);return np.column_stack((x-ORIGIN[0],y-ORIGIN[1])).round(2)
def prepare_grid(ground,road,drains,target):
 # 20th-percentile elevation per cell, rejecting overpasses on mainline
 x,y,z,c=ground.T
 ix=np.floor((x-X0)/DX).astype(int); iy=np.floor((y-Y0)/DX).astype(int)
 ok=(ix>=0)&(ix<NX)&(iy>=0)&(iy<NY)
 ind=iy[ok]*NX+ix[ok]; zz=z[ok]; cl=c[ok]
 order=np.lexsort((zz,ind)); ind=ind[order];zz=zz[order];cl=cl[order]
 u,st,count=np.unique(ind,return_index=True,return_counts=True)
 elev=np.full(NX*NY,np.nan);elev[u]=zz[st+np.floor((count-1)*.2).astype(int)]
 cover=np.zeros(NX*NY);rc=np.bincount(ind,weights=np.isin(cl,[11,64,65]),minlength=NX*NY);cover[u]=rc[u]/count
 elev=elev.reshape(NY,NX); cover=cover.reshape(NY,NX)
 xx,yy=np.meshgrid(X0+(np.arange(NX)+.5)*DX,Y0+(np.arange(NY)+.5)*DX)
 main=np.abs(yy-np.interp(xx,KNOTS,CENTER))<42
 over=main&(xx>=675)&(xx<725)
 # The elevated deck is not the lower mainline. Bracket missing pavement using
 # medians on either side; mark interpolated cells separately in output.
 rx,ry,rz=road.T
 def edge(lo,hi):
  q=(rx>=lo)&(rx<hi)&(np.abs(ry-np.interp(rx,KNOTS,CENTER))<42)
  return np.median(rz[q])
 left,right=edge(650,675),edge(725,750)
 elev[over]=left+(right-left)*(xx[over]-675)/50;cover[over]=1
 # No-data is retained as uncertainty. Fill only small 1-cell holes with >=3 neighbors.
 measured=np.isfinite(elev)&~over;filled=over.copy()
 for _ in range(2):
  pad=np.pad(elev,1,constant_values=np.nan)
  neighbors=np.stack([pad[:-2,1:-1],pad[2:,1:-1],pad[1:-1,:-2],pad[1:-1,2:]])
  n=np.isfinite(neighbors).sum(0);mask=~np.isfinite(elev)&(n>=3)
  elev[mask]=np.nansum(neighbors,axis=0)[mask]/n[mask];cover[mask]=.5;filled|=mask
 valid=np.isfinite(elev)
 inlet=np.zeros_like(elev);point_features=[];pipe_features=[];basin_features=[]
 for f in drains['inlets']['features']:
  q=transform([f['geometry']['coordinates']])[0];i,j=np.floor((q-[X0,Y0])/DX).astype(int)
  if 0<=i<NX and 0<=j<NY and valid[j,i]:
   inlet[j,i]+=1;point_features.append([float(q[0]),float(q[1]),float(elev[j,i]),f['properties'].get('assetid')])
 for f in drains['mains']['features']:
  geo=f['geometry']; coords=geo['coordinates']; paths=[coords] if geo['type']=='LineString' else coords if geo['type']=='MultiLineString' else []
  for p in paths:
   q=transform(p);s=[]
   for a,b in q:
    i,j=np.floor(([a,b]-np.array([X0,Y0]))/DX).astype(int)
    if 0<=i<NX and 0<=j<NY and valid[j,i]:s.append([float(a),float(b),float(elev[j,i])])
   if len(s)>=2:pipe_features.append({'points':s,'id':f['properties'].get('assetid'),'width':f['properties'].get('width'),'height':f['properties'].get('height')})
 for f in drains['subbasins']['features']:
  geo=f['geometry'];ps=[geo['coordinates']] if geo['type']=='Polygon' else geo['coordinates'] if geo['type']=='MultiPolygon' else []
  for poly in ps:
   if poly:basin_features.append({'points':transform(poly[0]).tolist(),'id':f['properties'].get('SUBBASIN_ID'),'area_ac':f['properties'].get('AREA_AC'),'impervious':f['properties'].get('IMPERVIOUS')})
 np.savez_compressed(target/'weather-grid.npz',z=np.nan_to_num(elev,nan=0),valid=valid,cover=cover,inlet=inlet,main=main,filled=filled,measured=measured)
 meta={'dx':DX,'x0':X0,'y0':Y0,'nx':NX,'ny':NY,'origin':ORIGIN.tolist(),'valid_cells':int(valid.sum()),'measured_cells':int(measured.sum()),'estimated_cells':int(filled.sum()),'inlets_in_grid':int(inlet.sum()),'inlets':point_features,'pipes':pipe_features,'basins':basin_features,'drainage_sources':{k:v['source'] for k,v in drains.items()},'drainage_credit':'City of Denver Open Data Catalog · CC BY 3.0 · current inventory; operation/2025 status unverified','grid_source':'INSIGHTS GIS surface ground/road/sidewalk/driveway, 10 ft cells, 20th percentile; bridge lower road interpolated; small isolated gaps filled, remaining no-data barriers','bridge_edge_z':[float(left),float(right)]}
 (target/'weather-grid.json').write_text(json.dumps(meta,separators=(',',':')))
 return meta

SOLVER_VERSION="fv-manning-monotone-0.125s-v2"
def replay(target,rain,scenario,dt=.125):
 start=time.monotonic();g=np.load(target/'weather-grid.npz');z=g['z'];valid=g['valid'];main=g['main']&valid
 # Rainfall runoff fraction on mixed surface (0.45) / paved (0.95); fixed screening assumptions
 runoff=.45+.5*g['cover']; drain=g['inlet']*SCENARIOS[scenario]; h=np.zeros_like(z)
 hmax=np.zeros_like(z);input_v=removed=boundary=0.;frames=[];stats=[]
 # 10ft finite-volume grid, diffusive Manning sheet flow; donor-limited flux
 east=valid[:,:-1]&valid[:,1:];north=valid[:-1]&valid[1:];edge=np.zeros_like(valid)
 edge[:,0]=valid[:,0];edge[:,-1]=valid[:,-1];edge[0]=valid[0];edge[-1]=valid[-1]
 n=.035-.02*g['cover']
 series=rain['frames']
 xx,yy=np.meshgrid(X0+(np.arange(NX)+.5)*DX,Y0+(np.arange(NY)+.5)*DX)
 lon,lat=INV.transform(xx+ORIGIN[0],yy+ORIGIN[1]);col=np.clip(np.floor((lon+105.02)/.01).astype(int),0,2);row=np.clip(np.floor((39.80-lat)/.01).astype(int),0,2);rain_cell=row*3+col
 for step,rf in enumerate(series):
  rate=float(rf['mmh']); field=np.asarray(rf['grid'])[rain_cell]; sub=int(120/dt)
  for _ in range(sub if (np.any(field>0) or np.any(h>0)) else 0):
   added=field/304.8006096/3600*runoff*dt*valid;h+=added;input_v+=float(added.sum()*AREA)
   loss=np.minimum(h,drain*dt/AREA);h-=loss;removed+=float(loss.sum()*AREA)
   s=z+h; dd=s[:,:-1]-s[:,1:]; v=np.where(dd>=0,h[:,:-1],h[:,1:])
   qx=1.486*DX/((n[:,:-1]+n[:,1:])/2)*v**(5/3)*np.sqrt(np.abs(dd)/DX)*np.sign(dd)*east*dt/AREA
   qx=np.sign(qx)*np.minimum(np.abs(qx),np.abs(dd)/8)
   dd=s[:-1]-s[1:];v=np.where(dd>=0,h[:-1],h[1:])
   qy=1.486*DX/((n[:-1]+n[1:])/2)*v**(5/3)*np.sqrt(np.abs(dd)/DX)*np.sign(dd)*north*dt/AREA
   qy=np.sign(qy)*np.minimum(np.abs(qy),np.abs(dd)/8)
   outgoing=np.zeros_like(h);outgoing[:,:-1]+=np.maximum(qx,0);outgoing[:,1:]+=np.maximum(-qx,0);outgoing[:-1]+=np.maximum(qy,0);outgoing[1:]+=np.maximum(-qy,0)
   # Free outflow on surveyed domain edges (assumed 1% slope). No incoming off-domain catchment.
   qe=1.486*DX/n*h**(5/3)*.1*edge*dt/AREA;outgoing+=qe
   scale=np.minimum(1,np.divide(h,outgoing,out=np.ones_like(h),where=outgoing>1e-15));qx*=np.where(qx>=0,scale[:,:-1],scale[:,1:]);qy*=np.where(qy>=0,scale[:-1],scale[1:]);qe*=scale
   h[:,:-1]-=qx;h[:,1:]+=qx;h[:-1]-=qy;h[1:]+=qy;h-=qe;h=np.maximum(h,0);boundary+=float(qe.sum()*AREA);hmax=np.maximum(hmax,h)
  stored=float(h.sum()*AREA);error=input_v-removed-boundary-stored
  from datetime import datetime,timedelta
  valid_utc=(datetime.fromisoformat(rf['utc'].replace('Z','+00:00'))+timedelta(seconds=120)).isoformat().replace('+00:00','Z')
  stats.append({'utc':valid_utc,'rate_sample_utc':rf['utc'],'mmh':rate,'road_max_ft':round(float(h[main].max()),4),'road_p95_ft':round(float(np.quantile(h[main],.95)),4),'road_area_over_1ft':round(float((main&(h>=1)).sum()*AREA),1),'received_ft3':round(input_v,2),'drained_ft3':round(removed,2),'boundary_ft3':round(boundary,2),'stored_ft3':round(stored,2),'error_ft3':round(error,6)})
  # uint16 mm of modeled depth; no-data encoded 65535. UI reads binary frames by index.
  frames.append(np.where(valid,np.minimum(np.round(h*304.8006096),65534),65535).astype('<u2'))
 assert abs(error)<max(.001,input_v*1e-7),f'mass balance error {error}'
 arr=np.stack(frames)
 grid_mm=np.where(valid,np.round(z*304.8006096),-2147483648).astype('<i4')
 # absolute ft converted to mm within int32
 result={'solver_version':SOLVER_VERSION,'timestep_seconds':dt,'grid_sha256':hashlib.sha256((target/'weather-grid.npz').read_bytes()).hexdigest(),'rain_sha256':hashlib.sha256(json.dumps(rain,sort_keys=True).encode()).hexdigest(),'scenario':scenario,'capacity_cfs_per_inlet':SCENARIOS[scenario],'stats':stats,'max_road_depth_ft':round(float(hmax[main].max()),4),'mass_balance_residual_ft3':round(error,7),'seconds':round(time.monotonic()-start,2),'shape':[len(frames),NY,NX],'format':'uint16 little-endian mm; 65535 missing','grid_b64':base64.b64encode(gzip.compress(grid_mm.tobytes(),mtime=0)).decode(),'frames_b64':base64.b64encode(gzip.compress(arr.tobytes(),mtime=0)).decode(),'method':'2D mass-conserving donor-limited diffusive Manning flow, 0.125s default timestep, face head equalization limiter and donor caps; nearest MRMS 0.01-degree grid cell radar forcing; no external inflow; current mapped inlets capped, no pipe/pump hydraulic model'}
 return result
def save_runs(target,rain):
 reference=replay(target,rain,'limited',dt=.25)
 for name in SCENARIOS:
  result=replay(target,rain,name)
  if name=='limited':
   coarse=next(v for v in reference['stats'] if v['utc']=='2025-06-26T02:00:00Z');fine=next(v for v in result['stats'] if v['utc']=='2025-06-26T02:00:00Z');result['convergence']={'coarse_dt':.25,'fine_dt':.125,'coarse_event_depth_ft':coarse['road_max_ft'],'fine_event_depth_ft':fine['road_max_ft'],'difference_ft':round(abs(coarse['road_max_ft']-fine['road_max_ft']),4),'note':'One timestep comparison, not mesh or physical validation.'};assert result['convergence']['difference_ft']<.10, 'Time-step refinement exceeds screening tolerance';print(name,result['max_road_depth_ft'],result['mass_balance_residual_ft3'],result['seconds'],flush=True)
  (target/f'weather-{name}.json').write_text(json.dumps(result,separators=(',',':')))
