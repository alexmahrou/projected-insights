"""Original donor-limited Manning FV algorithm, matched closed 10-ft control."""
from pathlib import Path
import json,hashlib,time,numpy as np,rasterio
root=Path(__file__).resolve().parent; cfg=json.loads((root/'controlled_forcing.json').read_text());tif=root/cfg['native_terrain_file']
assert hashlib.sha256(tif.read_bytes()).hexdigest()==cfg['native_terrain_sha256']
with rasterio.open(tif) as f:z=f.read(1)[4:-4,4:-4].astype(float)
with rasterio.open(root/'package/native/Pecos_mainline_mask.tif') as f:main=f.read(1)==1
assert z.shape==main.shape==(92,160) and np.all(z>0)
dt=.125;dx=10.;area=100.;n=cfg['roughness_n'];h=np.zeros_like(z)
ss=[];fields=[];received=0.;begin=time.perf_counter();depths=np.array(cfg['depths_mm'])
for k,mm in enumerate(depths):
 added=mm/304.8006096/(120/dt); received+=added*area*z.size*(120/dt)
 for _ in range(int(120/dt)):
  if added==0 and not h.any():break
  h+=added;s=z+h
  dd=s[:,:-1]-s[:,1:];v=np.where(dd>=0,h[:,:-1],h[:,1:]);qx=1.486*dx/n*v**(5/3)*np.sqrt(np.abs(dd)/dx)*np.sign(dd)*dt/area
  qx=np.sign(qx)*np.minimum(np.abs(qx),np.abs(dd)/8)
  dd=s[:-1]-s[1:];v=np.where(dd>=0,h[:-1],h[1:]);qy=1.486*dx/n*v**(5/3)*np.sqrt(np.abs(dd)/dx)*np.sign(dd)*dt/area
  qy=np.sign(qy)*np.minimum(np.abs(qy),np.abs(dd)/8)
  out=np.zeros_like(h);out[:,:-1]+=np.maximum(qx,0);out[:,1:]+=np.maximum(-qx,0);out[:-1]+=np.maximum(qy,0);out[1:]+=np.maximum(-qy,0)
  scale=np.minimum(1,np.divide(h,out,out=np.ones_like(h),where=out>1e-15));qx*=np.where(qx>=0,scale[:,:-1],scale[:,1:]);qy*=np.where(qy>=0,scale[:-1],scale[1:])
  h[:,:-1]-=qx;h[:,1:]+=qx;h[:-1]-=qy;h[1:]+=qy;h=np.maximum(h,0)
 stored=float(h.sum()*area);ss.append(dict(road_max_ft=float(h[main].max()),road_p95_ft=float(np.quantile(h[main],.95)),road_area_over_1ft=int((h[main]>=1).sum()*area),stored_ft3=stored,received_ft3=received,error_ft3=received-stored));fields.append(h.astype('float32'))
 if k%10==9:print(k+1,ss[-1],flush=True)
assert abs(received-stored)<1e-3
out={'solver':'Projected FV Manning diffusive control','spacing_ft':10,'dt_s':dt,'closed_control':True,'terrain_sha256':cfg['native_terrain_sha256'],'rain_mm':sum(depths),'stats':ss,'elapsed_s':time.perf_counter()-begin,'event_depth_ft':ss[29]['road_max_ft'],'peak_depth_ft':max(x['road_max_ft'] for x in ss)}
np.savez_compressed(root/'fv-control10-fields.npz',depth=np.array(fields),terrain=z,main=main);(root/'fv-control10.json').write_text(json.dumps(out,indent=2));print({k:v for k,v in out.items() if k!='stats'})
