"""Independent ANUGA 4.2.0 benchmark for the Pecos rainfall-runoff lab.
Run after preparing fixtures using the same input grid and rainfall fingerprints.
Terrain is piecewise constant across two equal-area triangles per source cell. This
comparison intentionally does not improve missing survey data or drainage physics.
ANUGA copyright its contributors; Apache-2.0. https://github.com/anuga-community/anuga_core
"""
from pathlib import Path
import argparse, json, hashlib, time, sys
import numpy as np
import anuga
import weather
T=Path('fixtures')
ALGORITHM="DE0"
MAX_DT=None
FT=1200/3937

def make_domain(z,valid,n,dx):
 ny,nx=z.shape; yy,xx=np.meshgrid(np.arange(ny+1)*dx,np.arange(nx+1)*dx,indexing='ij'); points=np.column_stack((xx.ravel(),yy.ravel())); j,i=np.where(valid); a=j*(nx+1)+i; b=a+1;c=a+nx+1;d=c+1
 tris=np.stack([np.column_stack([a,b,d]),np.column_stack([a,d,c])],axis=1).reshape(-1,3); u,inv=np.unique(tris,return_inverse=True); tris=inv.reshape(-1,3)
 domain=anuga.Domain(points[u],tris);domain.set_store(False);domain.set_flow_algorithm(ALGORITHM);
 if MAX_DT is not None: domain.set_evolve_max_timestep(MAX_DT)
 domain.set_boundary({'exterior':anuga.Reflective_boundary(domain)})
 # Cell-centred terrain is held identical to the original 10-ft grid; two equal-area triangles per cell.
 bed=np.repeat(z[j,i],2);rough=np.repeat(n[j,i],2)
 domain.set_quantity('elevation',bed,location='centroids');domain.set_quantity('stage',bed,location='centroids');domain.set_quantity('friction',rough,location='centroids')
 return domain,j,i,bed,rough

def analytic():
 dom,*_=make_domain(np.zeros((3,4)),np.ones((3,4),bool),np.full((3,4),.03),3.)
 op=anuga.Rate_operator(dom,rate=36/3.6e6)
 for tt in dom.evolve(yieldstep=100,finaltime=100): pass
 h=dom.quantities['stage'].centroid_values;err=float(np.max(np.abs(h-.001)));print('analytic rain 36 mm/hr ×100 s = 1 mm; max error m',err,'inflow',op.cumulative_influx,flush=True);assert err<1e-9

def run(scenario):
 g=np.load(T/'weather-grid.npz'); valid=g['valid'];z=g['z'];main=g['main']&valid; n=.035-.02*g['cover']; runoff=.45+.5*g['cover']; rain_path=T/'weather-rain.json'
 if not rain_path.exists(): rain_path=T/'rain.json'
 rr=json.loads(rain_path.read_text())
 original_path=T/f'weather-{scenario}.json'
 if not original_path.exists(): original_path=T/f'{scenario}.json'
 original=json.loads(original_path.read_text()); expected=original['grid_sha256']; actual=hashlib.sha256((T/'weather-grid.npz').read_bytes()).hexdigest(); assert expected==actual,(actual,expected)
 assert hashlib.sha256(json.dumps(rr,sort_keys=True).encode()).hexdigest()==original['rain_sha256']
 dx=weather.DX*FT;dom,j,i,bed,rough=make_domain((z-5220)*FT,valid,n,dx)
 area=dom.areas;assert np.allclose(area,dx*dx/2)
 xx,yy=np.meshgrid(weather.X0+(np.arange(weather.NX)+.5)*weather.DX,weather.Y0+(np.arange(weather.NY)+.5)*weather.DX);lon,lat=weather.INV.transform(xx+weather.ORIGIN[0],yy+weather.ORIGIN[1]);col=np.clip(np.floor((lon+105.02)/.01).astype(int),0,2);row=np.clip(np.floor((39.80-lat)/.01).astype(int),0,2);rc=row*3+col
 edge=np.zeros_like(valid);edge[:,0]=valid[:,0];edge[:,-1]=valid[:,-1];edge[0]=valid[0];edge[-1]=valid[-1]
 # Express original edge sink as metric Manning-normal-depth extraction, each edge cell counted once.
 edge_tri=np.repeat(edge[j,i],2); drain=np.repeat(g['inlet'][j,i]*weather.SCENARIOS[scenario]*FT**3/(dx*dx),2)
 stage=dom.quantities['stage'].centroid_values; elev=dom.quantities['elevation'].centroid_values
 def loss_rate(x,y,t):
  h=np.maximum(stage-elev,0);return -(drain+edge_tri*(.1/(rough*dx))*h**(5/3))
 def rain_rate(k):return np.repeat(np.asarray(rr['frames'][k]['grid'])[rc[j,i]]*runoff[j,i]/3.6e6,2)
 rainop=anuga.Rate_operator(dom,rate=rain_rate(0)); lossop=anuga.Rate_operator(dom,rate=loss_rate)
 steps=[];frames=[];start=time.monotonic()
 for tt in dom.evolve(yieldstep=120,finaltime=len(rr['frames'])*120):
  k=round(tt/120)
  if k>0:
   ht=np.maximum(stage-elev,0); avg=ht.reshape(-1,2).mean(axis=1)/FT; h=np.zeros(z.shape);h[j,i]=avg
   volume=float((ht*area).sum());received=rainop.cumulative_influx;removed=-lossop.cumulative_influx;old=original['stats'][k-1];assert abs(received-old['received_ft3']*FT**3)<.001, 'rain forcing mismatch'
   assert abs(received-removed-volume)<max(.001,received*1e-6), 'water balance check failed'
   info={'utc':old['utc'],'time':tt,'max_ft':float(h[main].max()),'p95_ft':float(np.quantile(h[main],.95)),'area_over_1ft':int((main&(h>=1)).sum())*100,'volume_m3':volume,'rain_m3':received,'loss_m3':removed,'residual_m3':received-removed-volume,'original_max_ft':old['road_max_ft'],'original_area_over_1ft':old['road_area_over_1ft']};steps.append(info);frames.append(np.where(valid,h,np.nan));print(k,info,'elapsed',round(time.monotonic()-start,1),flush=True)
  if k<len(rr['frames']):rainop.set_rate(rain_rate(k))
 (T/f'anuga-{ALGORITHM.lower()}-{scenario}.json').write_text(json.dumps({'engine':'ANUGA '+anuga.__version__,'algorithm':ALGORITHM,'max_timestep_seconds':MAX_DT,'scenario':scenario,'grid_sha256':actual,'rain_sha256':original['rain_sha256'],'triangles':dom.number_of_triangles,'stats':steps},indent=2));np.savez_compressed(T/f'anuga-{ALGORITHM.lower()}-{scenario}.npz',frames=np.asarray(frames));print('done',time.monotonic()-start,flush=True)
if __name__=='__main__':
 parser=argparse.ArgumentParser(description='Independent ANUGA full shallow-water comparator; no deployment or calibration.')
 parser.add_argument('--fixtures',type=Path,default=Path('fixtures'))
 parser.add_argument('--scenario',choices=weather.SCENARIOS)
 parser.add_argument('--algorithm',choices=['DE0','DE1'],default='DE0')
 parser.add_argument('--max-dt',type=float)
 args=parser.parse_args(); T=args.fixtures; ALGORITHM=args.algorithm; MAX_DT=args.max_dt
 if ALGORITHM=='DE1' and MAX_DT is None: parser.error('DE1 requires a tested maximum timestep; uncapped run failed conservation')
 analytic()
 if args.scenario: run(args.scenario)
