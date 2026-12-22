import numpy as np, pathlib, rasterio, pyproj, json
from rasterio.transform import from_origin
from pyproj.crs import CompoundCRS
T=pathlib.Path('/tmp/anchor'); h=pyproj.CRS.from_epsg(6430); v=pyproj.CRS.from_epsg(6360); cc=CompoundCRS(name='NAD83(2011) Colorado North + NAVD88 ftUS',components=[h,v]); pts=np.concatenate([np.load(f)['ground'] for f in T.glob('DRCOG*.npz')]); x0=3138000.;y0=1163780.;dx=2.5;nx=640;ny=368;t=from_origin(x0,y0+ny*dx,dx,dx); to=pyproj.Transformer.from_crs(6430,6342,always_xy=True); back=pyproj.Transformer.from_crs(6342,6430,always_xy=True); U,V=to.transform(pts[:,0],pts[:,1]);FT=1200/3937; kn=np.arange(0,1601,200); center=np.array([323,301,278,268,264,284,316,351,382]); reports={}
for name,delta in [('native',np.zeros(3)),('candidate',np.array(json.load(open(T/'registration.json'))['shift_m_utm']))]:
 xx,yy=back.transform(U+delta[0],V+delta[1]); x=xx-x0;y=yy-y0; z=pts[:,2]+delta[2]/FT;c=pts[:,3]
 ix=np.floor(x/dx).astype(int); iy=np.floor(y/dx).astype(int); ok=(ix>=0)&(ix<nx)&(iy>=0)&(iy<ny); idx=iy[ok]*nx+ix[ok]; zz=z[ok]; order=np.lexsort((zz,idx)); idx=idx[order];zz=zz[order];u,st,n=np.unique(idx,return_index=True,return_counts=True); e=np.full(nx*ny,np.nan);e[u]=zz[st+np.floor((n-1)*.2).astype(int)]; e=e.reshape(ny,nx); labels=np.isfinite(e).astype('uint8')
 a,b=to.transform(x0+kn,1164000+center);a,b=back.transform(a+delta[0],b+delta[1]);k=a-x0;mid=b-y0;gx,gy=np.meshgrid((np.arange(nx)+.5)*dx,(np.arange(ny)+.5)*dx);main=np.abs(gy-np.interp(gx,k,mid))<42; kshift=float(np.median(k-kn)); bridge=main&(gx>=675+kshift)&(gx<725+kshift); r=(c==11)&(np.abs(y-np.interp(x,k,mid))<42); l=np.median(z[r&(x>=650+kshift)&(x<675+kshift)]);rr=np.median(z[r&(x>=725+kshift)&(x<750+kshift)]);e[bridge]=l+(rr-l)*(gx[bridge]-(675+kshift))/50;labels[bridge]=2
 # Fill only isolated one-cell holes from >=3 direct neighbors, with provenance retained.
 pad=np.pad(e,1,constant_values=np.nan);nbr=np.stack([pad[:-2,1:-1],pad[2:,1:-1],pad[1:-1,:-2],pad[1:-1,2:]]);count=np.isfinite(nbr).sum(0);fill=(~np.isfinite(e))&(count>=3);e[fill]=np.nansum(nbr,axis=0)[fill]/count[fill];labels[fill]=3
 target=T/('native_inputs' if name=='native' else 'hecras_inputs')
 for suffix,d,dt,nod,crs in [('fine_NAVD88_ftUS.tif',np.where(np.isfinite(e),e,-9999),'float32',-9999,cc),('fine_provenance.tif',labels,'uint8',0,h)]:
  with rasterio.open(target/f'Pecos_{name}_{suffix}','w',driver='GTiff',width=nx,height=ny,count=1,dtype=dt,nodata=nod,crs=rasterio.crs.CRS.from_wkt(crs.to_wkt()),transform=t,compress='deflate') as dst:
   dst.write(np.flipud(d).astype(dt),1);dst.update_tags(ACQUISITION='2025-06-13',VERTICAL_DATUM='NAVD88 GEOID18 ftUS',MODEL_STATUS='Provisional registration' if name=='candidate' else 'native',PROVENANCE='1=measured p20, 2=bridge assumed, 3=isolated interpolated, 0=unknown')
 reports[name]={'resolution_ftUS':dx,'provenance_counts':{str(j):int((labels==j).sum()) for j in range(4)},'mainline_nodata':int((main&(labels==0)).sum()),'mainline_cells':int(main.sum())}
 print(name,reports[name],flush=True)
(T/'fine_terrain_report.json').write_text(json.dumps(reports,indent=2))
