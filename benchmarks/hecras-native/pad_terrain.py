from pathlib import Path
import rasterio, numpy as np, json, pyproj
from rasterio.transform import from_origin
root=Path(__file__).resolve().parent; ft=1200/3937; shift=np.array(json.loads((root/'package/audit/registration.json').read_text())['shift_m_utm'])
to=pyproj.Transformer.from_crs(6430,6342,always_xy=True)
for mode in ['native','candidate']:
 d=root/f'inputs_{mode}_rect';p=root/f'inputs_{mode}_padded_rect';p.mkdir(exist_ok=True)
 with rasterio.open(d/'terrain_hybrid.tif') as f:
  a=f.read(1);pr=f.profile.copy();b=f.bounds
 pad=4; z=np.pad(a,pad,constant_values=-9999); t=from_origin(b.left-40,b.top+40,10,10);missing=z==-9999;r,c=np.where(missing);x=t.c+t.a*(c+.5);y=t.f+t.e*(r+.5);u,v=to.transform(x,y)
 if mode=='native':u+=shift[0];v+=shift[1]
 with rasterio.open(root/'USGS_2020_pre_event_dem.tif') as ref:
  rt=ref.transform;ci=np.floor((u-rt.c)/rt.a).astype(int);ri=np.floor((v-rt.f)/rt.e).astype(int)
  win=rasterio.windows.Window(int(ci.min()),int(ri.min()),int(ci.max()-ci.min()+1),int(ri.max()-ri.min()+1));vals=ref.read(1,window=win)[ri-ri.min(),ci-ci.min()].astype(float)/ft
 if mode=='native':vals-=shift[2]/ft
 assert np.all(vals>0);z[missing]=vals
 pr.update(width=z.shape[1],height=z.shape[0],transform=t)
 with rasterio.open(p/'terrain_hybrid.tif','w',**pr) as f:
  f.write(z,1);f.update_tags(VERTICAL_DATUM='NAVD88 GEOID18 ftUS',GUARD='40ft outside model extent; archived 2020 elevations only')
 (p/'perimeter.geojson').write_text((d/'perimeter.geojson').read_text())
 print(mode,'padded',z.shape,missing.sum(),flush=True)

