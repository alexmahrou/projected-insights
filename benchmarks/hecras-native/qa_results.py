from pathlib import Path
import numpy as np, h5py, rasterio, json, sys
from scipy.spatial import cKDTree
from pyproj import Transformer
root=Path(__file__).resolve().parent
mode=sys.argv[1] if len(sys.argv)>1 else 'native'
p=root/'runs'/f'Pecos_{mode}_padded_rect_20ft'; f=next(p.glob('*.p01.hdf'))
with h5py.File(f,'r') as h:
 msg=h['Results/Summary/Compute Messages (text)'][0].decode()
 assert 'Finished Unsteady Flow Simulation' in msg
 textpath=p/'verified_compute_messages.txt';textpath.write_text(msg)
 g=h['Geometry/2D Flow Areas/Pecos']; centers=g['Cells Center Coordinate'][:]; areas=g['Cells Surface Area'][:]; real=areas>0
 base=h['Results/Unsteady/Output/Output Blocks/Base Output/Unsteady Time Series']; t=[x.decode() for x in base['Time Date Stamp'][:]]
 a=base['2D Flow Areas/Pecos'];wse=a['Water Surface'][:]; rain=a['Cell Cumulative Precipitation Depth'][:];zmin=g['Cells Minimum Elevation'][:]
 assert len(t)==62 and sum(real)==3680 and np.all(np.isfinite(wse[:,real]))
 assert np.max(rain[-1,real])>1.1 and np.min(rain[-1,real])>1.1
 with rasterio.open(root/f'inputs_{mode}_rect/terrain_hybrid.tif') as r:
  z=r.read(1);tr=r.transform;ridx,cidx=np.indices(z.shape);x=tr.c+tr.a*(cidx+.5);y=tr.f+tr.e*(ridx+.5)
 with rasterio.open(root/f'package/{mode}/Pecos_mainline_mask.tif') as r: main=r.read(1)==1
 with rasterio.open(root/f'inputs_{mode}_rect/terrain_provenance.tif') as r: provenance=r.read(1)
 tree=cKDTree(centers[real]);idx=np.flatnonzero(real)[tree.query(np.column_stack((x.ravel(),y.ravel())))[1]].reshape(z.shape)
 # piecewise cell WSE, raster elevation; not RAS Mapper's native depth raster interpolation.
 w=wse[:,idx]; depth=np.maximum(w-z[None,:,:],0);depth[(w<=zmin[idx][None,:,:]+.001)|(w<-9000)]=0
 series=np.max(depth[:,main],axis=1)
 event=t.index('26JUN2025 02:00:00');peak=int(np.argmax(series));end=len(t)-1
 trf=Transformer.from_crs(6430,4326,always_xy=True)
 def point(i):
  v=np.where(main,depth[i],-1); rr,cc=np.unravel_index(np.argmax(v),v.shape);lon,lat=trf.transform(float(x[rr,cc]),float(y[rr,cc]));return {'utc':t[i],'max_mainline_depth_ft':float(v[rr,cc]),'lon':lon,'lat':lat,'provenance_class':int(provenance[rr,cc]),'cell_wse_ft':float(w[i,rr,cc]),'terrain_ft':float(z[rr,cc]),'mainline_area_ge_1ft_sqft':int(np.sum((depth[i]>=1)&main)*100)}
 import re
 vol=re.search(r'Overall Volume Accounting Error as percentage:\s*([\-\d.]+)',msg)
 result={'mode':mode,'engine':'HEC-RAS 7.0.2','actual_cells':int(sum(real)),'ghost_cells':int(sum(~real)),'frames':len(t),'final_native_rain_inches_minmax':[float(np.min(rain[-1,real])),float(np.max(rain[-1,real]))],'volume_error_pct':float(vol.group(1)) if vol else None,'event':point(event),'peak':point(peak),'final':point(end),'method':'Native cell water-surface elevations sampled on the 10-ft terrain, subtract ground, clip dry cells; nearest computational cell, not HEC native subgrid depth map. Raw rain, uniform n=.025, no infiltration/drains; not calibrated.'}
 (p/'verified_summary.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
 np.savez_compressed(p/'derived_depth_10ft.npz',depth=depth.astype('float32'),times=np.array(t),main=main,provenance=provenance)

