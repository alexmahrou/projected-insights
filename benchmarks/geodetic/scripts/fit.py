import numpy as np, rasterio, pyproj, scipy.ndimage as ndi, scipy.optimize as opt, json, hashlib, gzip, base64
from pathlib import Path
T=Path('/tmp/anchor'); FT=1200/3937; O=np.array([3138000.,1164000.]); KNOTS=np.arange(0,1601,200); CENTER=np.array([323,301,278,268,264,284,316,351,382]);
# Use June 13 ground-classified raw returns, not the hydraulically rasterized lower-tail cells.
pts=np.concatenate([np.load(f)['ground'] for f in sorted(T.glob('DRCOG*.npz'))]);print('ground returns',pts.shape,flush=True)
sel=(pts[:,0]>=O[0]-250)&(pts[:,0]<=O[0]+1850)&(pts[:,1]>=O[1]-500)&(pts[:,1]<=O[1]+1000);p=pts[sel]; del pts
# Work in observed 2025 native CRS and aggregate into 1m bins at measured XY centroid.
ix=np.floor((p[:,0]-O[0])*FT).astype(int);iy=np.floor((p[:,1]-O[1])*FT).astype(int);j=(iy+3000)*10000+(ix+3000);order=np.lexsort((p[:,2],j));q=p[order];j=j[order];uni,st,n=np.unique(j,return_index=True,return_counts=True);keep=n>=8;st=st[keep];n=n[keep];mid=q[st+(n-1)//2,2];ilo=q[st+np.floor((n-1)*.1).astype(int),2];ihi=q[st+np.floor((n-1)*.9).astype(int),2];x=np.add.reduceat(q[:,0],np.unique(j,return_index=True)[1])[keep]/n;y=np.add.reduceat(q[:,1],np.unique(j,return_index=True)[1])[keep]/n
# compute majority label using median point classification only conservatively for fit; classes 11,64,65 are weak 2024 GIS labels; group spatial exclusion of I70 corridor.
width=(ihi-ilo)*FT; z=mid*FT; del q,p
tr=pyproj.Transformer.from_crs(6430,6342,always_xy=True);u,v=tr.transform(x,y)
print('cell count',len(z),'UTM bounds',u.min(),v.min(),u.max(),v.max(),flush=True)
# Read small window from exact project-specific DEMs; both published before flood.
from rasterio.windows import from_bounds
class Raster:
 def __init__(self,f):
  with rasterio.open(f) as r:
   win=from_bounds(u.min()-20,v.min()-20,u.max()+20,v.max()+20,r.transform).round_offsets().round_lengths();self.arr=r.read(1,window=win).astype(float); self.tf=r.window_transform(win);self.arr[(self.arr<0)|(self.arr>4000)]=np.nan
  self.gy,self.gx=np.gradient(self.arr,-self.tf.e,self.tf.a);self.gy*=-1
 def sample(self,uu,vv,arr=None):
  c,r=(~self.tf)*(uu,vv);return ndi.map_coordinates(self.arr if arr is None else arr,[r-.5,c-.5],order=1,mode='constant',cval=np.nan,prefilter=False)
a=Raster(T/'dem2020.tif');b=Raster(T/'dem2013.tif');ref=a.sample(u,v);old=b.sample(u,v);sl=np.hypot(a.sample(u,v,a.gx),a.sample(u,v,a.gy));locx=x-O[0];locy=y-O[1]
# Exclude bridge, mainline, major highway construction corridor; require consistency between two historic surveys and low within-bin vertical scatter.
# Split in spatial 40m blocks, leave a reproducible checkerboard holdout. All fits on pre-event terrain only; no flood depths.
outside=np.abs(locy-np.interp(locx,KNOTS,CENTER))>100; good=outside&(width<.18)&np.isfinite(ref)&np.isfinite(old)&(np.abs(ref-old)<.25)&(sl<.24)&(np.abs(z-ref)<2.2)
block=(np.floor((u-u.min())/40).astype(int)+2*np.floor((v-v.min())/40).astype(int))%4; train=good&(block!=0);test=good&(block==0);flat=sl<.035;print('stable/train/test',int(good.sum()),int(train.sum()),int(test.sum()),'flat train/test',int((train&flat).sum()),int((test&flat).sum()),flush=True)
# robust 3D local translation. Positive dx/dy/dz moves INSIGHTS onto historic reference coordinate frame. Bound is based on documented source accuracy not flood target.
# Hold-out never enters fit. Weak slopes use elevation offset, diverse slope orientations constrain horizontal translation.
idx=np.flatnonzero(train);print('train median vertical ref-INSIGHTS ft',np.median(ref[train&flat]-z[train&flat])/FT,flush=True)
def resid(t,selidx):
 dx,dy,dz=t; return z[selidx]+dz-a.sample(u[selidx]+dx,v[selidx]+dy)
fit=opt.least_squares(lambda t: resid(t,idx),[1.2,-.6,.6],bounds=([-3,-3,-2],[3,3,2]),loss='soft_l1',f_scale=.15,xtol=1e-10);t=fit.x;print('fit meters dx dy dz',t,'feet',t/FT,'success',fit.success,flush=True)
def metrics(rr):
 rr=rr[np.isfinite(rr)];return {'n':len(rr),'median_m':float(np.median(rr)),'nmad_m':float(1.4826*np.median(np.abs(rr-np.median(rr)))),'rmse_m':float(np.sqrt(np.mean(rr**2))),'mae_m':float(np.mean(abs(rr))),'p95_abs_m':float(np.quantile(abs(rr),.95))}
summary={'shift_m_utm':t.tolist(),'shift_ft_utm':(t/FT).tolist(),'fit_status':fit.message,'stable_filter':'Outside I70 100ft halfwidth; historical 2013/2020 DEM agreement <0.25m; 2025 return p90-p10 <0.18m; slope <0.24; residual <2.2m; independent spatial holdout blocks.'}
for label,mask in [('train',train),('holdout',test),('flat_train',train&flat),('flat_holdout',test&flat),('highway_excluded',~outside&(width<.18)&np.isfinite(ref))]:
 k=np.flatnonzero(mask);un=z[k]-ref[k];new=resid(t,k);oldref=z[k]+t[2]-b.sample(u[k]+t[0],v[k]+t[1]);info={'before_2020':metrics(un),'after_2020':metrics(new),'after_2013':metrics(oldref)};summary[label]=info;print(label,info,flush=True)
# Use actual observed roadway coverage; do not accidentally fill a swath gap. Rebuild coordinate-aligned native 2025 sample grid for terrain export only after QC.
(T/'registration.json').write_text(json.dumps(summary,indent=2));np.savez_compressed(T/'registration_cells.npz',x=x,y=y,z_m=z,u=u,v=v,ref=ref,old=old,train=train,test=test,flat=flat,good=good)
