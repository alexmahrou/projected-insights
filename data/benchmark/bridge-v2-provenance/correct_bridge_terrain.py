from pathlib import Path
import json,hashlib,shutil
import numpy as np,rasterio,pyproj
root=Path(__file__).resolve().parents[1]; out=root/'bridge-corrected'; source=out/'sources'
pts=np.concatenate([np.load(f)['ground'] for f in sorted(source.glob('DRCOG*.npz'))]); O=np.array([3138000.,1164000.]); knots=np.arange(0,1601,200); center=np.array([323,301,278,268,264,284,316,351,382]); x=pts[:,0]-O[0];y=pts[:,1]-O[1];offset=y-np.interp(x,knots,center);z=pts[:,2];c=pts[:,3];ft=1200/3937
# Road surface returns at the two observed approaches. A 15-ft separation from deck is based on 5225-5228 road versus 5252-5254 deck, never on flood outcomes.
west=(x>=630)&(x<660)&(abs(offset)<42)&np.isin(c,[2,11]);east=(x>=740)&(x<770)&(abs(offset)<42)&np.isin(c,[2,11]); threshold=(max(z[west].max(),z[east].max())+5251)/2
print('approach ranges',[(int(s.sum()),float(z[s].min()),float(z[s].max())) for s in [west,east]],'deck separation',threshold)
# Binned pavement crossfall, preserve transverse profile rather than flattening across lanes.
bins=np.arange(-42,43,6); mid=(bins[:-1]+bins[1:])/2
profiles=[]
for s in (west,east):
 vals=np.array([np.median(z[s&(offset>=a)&(offset<b)]) for a,b in zip(bins[:-1],bins[1:])]); assert np.isfinite(vals).all(); profiles.append(vals)
print('crossfall',profiles)
trans=pyproj.Transformer.from_crs(6430,6342,always_xy=True);back=pyproj.Transformer.from_crs(6342,6430,always_xy=True);shift=np.array(json.loads((root/'package/audit/registration.json').read_text())['shift_m_utm']); reports={}
for mode,d in [('native',np.zeros(3)),('candidate',shift)]:
 src=root/f'inputs_{mode}_rect'; dst=out/f'inputs_{mode}_rect'; dst.mkdir(exist_ok=True); pad_dst=out/f'inputs_{mode}_padded_rect';pad_dst.mkdir(exist_ok=True)
 with rasterio.open(src/'terrain_hybrid.tif') as f:a=f.read(1);pr=f.profile;tf=f.transform
 with rasterio.open(src/'terrain_provenance.tif') as f:prov=f.read(1);mp=f.profile
 with rasterio.open(root/f'package/{mode}/Pecos_mainline_mask.tif') as f: main=f.read(1)==1
 rr,cc=np.indices(a.shape); gx=tf.c+tf.a*(cc+.5);gy=tf.f+tf.e*(rr+.5);u,v=trans.transform(gx,gy);ax,ay=back.transform(u-d[0],v-d[1]); ax-=O[0];ay-=O[1];
 # Normalize only sub-micrometre numerical noise; retain real candidate translation. Bounds expanded by the measured occlusion (670-735 ft, including edge pixels).
 ax=np.round(ax,6); ao=ay-np.interp(ax,knots,center); mask=main&(ax>=665)&(ax<735)
 pu,pv=trans.transform(pts[:,0],pts[:,1]); px,py=back.transform(pu+d[0],pv+d[1]); ix=np.floor((px-tf.c)/tf.a).astype(int);iy=np.floor((py-tf.f)/tf.e).astype(int); ok=(ix>=0)&(ix<a.shape[1])&(iy>=0)&(iy<a.shape[0])&(abs(offset)<45)&(z<threshold)&np.isin(c,[2,11]); inds=iy[ok]*a.shape[1]+ix[ok]; lz=z[ok]+d[2]/ft; order=np.lexsort((lz,inds));inds=inds[order];lz=lz[order]; ids,start,n=np.unique(inds,return_index=True,return_counts=True); counts=np.zeros(a.size,int);counts[ids]=n;counts=counts.reshape(a.shape); lower=np.full(a.size,np.nan);lower[ids]=lz[start+np.floor((n-1)*.2).astype(int)];lower=lower.reshape(a.shape)
 # Existing valid low measured cells remain unchanged; all former estimates or contaminated/missing lower roadway pixels are explicitly rebuilt.
 repair=mask&((prov!=1)|(a>threshold+d[2]/ft)); measured=repair&(counts>=5); assumed=repair&~measured; new=a.copy();m=prov.copy();new[measured]=lower[measured];m[measured]=1
 w=np.clip((ax-645)/(755-645),0,1); l=np.interp(ao,mid,profiles[0]);r=np.interp(ao,mid,profiles[1]); est=l+(r-l)*w+d[2]/ft;new[assumed]=est[assumed];m[assumed]=2
 assert not np.any(new[mask]>threshold+d[2]/ft);assert np.array_equal(new[~mask],a[~mask]);assert np.array_equal(m[~mask],prov[~mask]); assert not np.any(m[mask]==0)
 # Build a separate reproducible correction; original baseline unchanged, pre-event 2020 fill unchanged outside corridor.
 for name,data,profile in [('terrain_hybrid.tif',new,pr),('terrain_provenance.tif',m,mp)]:
  with rasterio.open(dst/name,'w',**profile) as f:f.write(data,1);f.update_tags(BRIDGE_QA='v2 raw 2025 pavement returns + crossfall interpolation; measured/estimated separated',VERTICAL_DATUM='NAVD88 GEOID18 ftUS')
 shutil.copy2(src/'perimeter.geojson',dst/'perimeter.geojson')
 ps=root/f'inputs_{mode}_padded_rect';
 with rasterio.open(ps/'terrain_hybrid.tif') as f:padded=f.read(1);ppr=f.profile;assert padded.shape==(a.shape[0]+8,a.shape[1]+8)
 padded[4:-4,4:-4]=new
 with rasterio.open(pad_dst/'terrain_hybrid.tif','w',**ppr) as f:f.write(padded,1);f.update_tags(BRIDGE_QA='v2; no post-event inputs',VERTICAL_DATUM='NAVD88 GEOID18 ftUS')
 shutil.copy2(ps/'perimeter.geojson',pad_dst/'perimeter.geojson')
 reports[mode]={'repair_cells':int(repair.sum()),'measured_lower_cells':int(measured.sum()),'interpolated_cells':int(assumed.sum()),'changed_cells':int((new!=a).sum()),'bridge_minmax_ft':[float(new[mask].min()),float(new[mask].max())],'original_bridge_minmax_ft':[float(a[mask].min()),float(a[mask].max())],'outside_mask_unchanged':True,'source_sha256':hashlib.sha256((src/'terrain_hybrid.tif').read_bytes()).hexdigest(),'corrected_sha256':hashlib.sha256((dst/'terrain_hybrid.tif').read_bytes()).hexdigest()};print(mode,reports[mode],flush=True)
(out/'terrain-correction.json').write_text(json.dumps({'source':'8 verified INSIGHTS June 13 2025 tiles','approach_profiles_ft':np.array(profiles).tolist(),'offset_centers_ft':mid.tolist(),'classification_threshold_ft':float(threshold),'native_coordinate_corridor_ft':[665,735],'results':reports},indent=2))
