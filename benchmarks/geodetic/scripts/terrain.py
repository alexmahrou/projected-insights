import json, pathlib,numpy as np, pyproj,rasterio,scipy.ndimage as ndi
from rasterio.transform import from_origin
from rasterio.features import shapes
from shapely.geometry import shape,mapping
from shapely.ops import unary_union
T=pathlib.Path('/tmp/anchor');O=np.array([3138000.,1164000.]);FT=1200/3937;X0=0.;Y0=-220.;NX=160;NY=92; DX=10.;KNOTS=np.arange(0,1601,200);CENTER=np.array([323,301,278,268,264,284,316,351,382]);target=T/'hecras_inputs';target.mkdir(exist_ok=True)
shift=np.array(json.load(open(T/'registration.json'))['shift_m_utm']);to=pyproj.Transformer.from_crs(6430,6342,always_xy=True);back=pyproj.Transformer.from_crs(6342,6430,always_xy=True);
pts=np.concatenate([np.load(p)['ground'] for p in sorted(T.glob('DRCOG*.npz'))]); u,v=to.transform(pts[:,0],pts[:,1]);xx,yy=back.transform(u+shift[0],v+shift[1]);x=xx-O[0];y=yy-O[1];z=pts[:,2]+shift[2]/FT;c=pts[:,3];del pts,u,v,xx,yy
# Original traced highway alignment is in LiDAR observation coordinates; shift it using the same transformation. Overpass interpolation is retained as explicit assumption, not a measured deck.
a,b=to.transform(O[0]+KNOTS,O[1]+CENTER);a,b=back.transform(a+shift[0],b+shift[1]);k=a-O[0];mid=b-O[1];xx,yy=np.meshgrid(X0+(np.arange(NX)+.5)*DX,Y0+(np.arange(NY)+.5)*DX);main=np.abs(yy-np.interp(xx,k,mid))<42
ix=np.floor((x-X0)/DX).astype(int);iy=np.floor((y-Y0)/DX).astype(int);ok=(ix>=0)&(ix<NX)&(iy>=0)&(iy<NY);ii=iy[ok]*NX+ix[ok];zz=z[ok];cl=c[ok];order=np.lexsort((zz,ii));ii=ii[order];zz=zz[order];cl=cl[order];u,st,n=np.unique(ii,return_index=True,return_counts=True);e=np.full((NY*NX,),np.nan);e[u]=zz[st+np.floor((n-1)*.2).astype(int)];cov=np.zeros(NX*NY);cov[u]=np.bincount(ii,weights=np.isin(cl,[11,64,65]),minlength=NX*NY)[u]/n;e=e.reshape(NY,NX);cov=cov.reshape(NY,NX);measured=np.isfinite(e)
# Map bridge longitudinal limits with same registration.
dx=float(np.median(k-KNOTS));over=main&(xx>=675+dx)&(xx<725+dx)
r=(c==11)&(np.abs(y-np.interp(x,k,mid))<42)
left=np.median(z[r&(x>=650+dx)&(x<675+dx)]);right=np.median(z[r&(x>=725+dx)&(x<750+dx)]);e[over]=left+(right-left)*(xx[over]-(675+dx))/50;cov[over]=1;label=np.where(measured,1,0).astype('uint8');label[over]=2
for _ in range(2):
 pad=np.pad(e,1,constant_values=np.nan);neighbors=np.stack([pad[:-2,1:-1],pad[2:,1:-1],pad[1:-1,:-2],pad[1:-1,2:]]);n0=np.isfinite(neighbors).sum(0);m=~np.isfinite(e)&(n0>=3);e[m]=np.nansum(neighbors,axis=0)[m]/n0[m];cov[m]=.5;label[m]=3
valid=np.isfinite(e);print('aligned actual grid measured/interpolated bridge/isolated fill/no data',dict(zip(*np.unique(label,return_counts=True))), 'mainline',dict(zip(*np.unique(label[main],return_counts=True))),flush=True)
# Reference DEMs are diagnostics only in the current surface run: no post-event data and no invented old elevations are added into holes.
u,v=to.transform(xx+O[0],yy+O[1]);refs={}
for yr in (2013,2020):
 with rasterio.open(T/f'dem{yr}.tif') as r:
  refs[yr]=np.array([val[0] for val in r.sample(zip(u.ravel(),v.ravel()))]).reshape(NY,NX)/FT
# Diagnostic: older data at bridge vs current reconstructed approach. Both pre-event, but older terrain may be outdated or bridge-deck artefact.
print('bridge lower approaches ft NAVD88',float(left),float(right),'reference bridge medians',[(yr,float(np.median(refs[yr][over]))) for yr in refs],flush=True)
# Compound CRS WKT, feet. Preserve explicit provenance mask and no-data. Also emit horizontal .prj for HEC-RAS mapper.
from pyproj.crs import CompoundCRS
h=pyproj.CRS.from_epsg(6430);vcrs=pyproj.CRS.from_epsg(6360);crs=CompoundCRS(name='NAD83(2011) Colorado North + NAVD88 US survey foot',components=[h,vcrs]);transform=from_origin(O[0]+X0,O[1]+Y0+NY*DX,DX,DX)
def raster(name,data,dtype,nodata,crs_=crs):
 with rasterio.open(target/name,'w',driver='GTiff',width=NX,height=NY,count=1,dtype=dtype,nodata=nodata,crs=rasterio.crs.CRS.from_wkt(crs_.to_wkt()),transform=transform,compress='deflate') as dst:
  dst.write(np.flipud(data).astype(dtype),1);dst.update_tags(ACQUISITION='2025-06-13',VERTICAL_DATUM='NAVD88 (GEOID18), ftUS',HORIZONTAL_DATUM='NAD83(2011) EPSG:6430',REGISTRATION='Local 3D translation, estimated against 2020 DEM without event outcomes; stable holdouts tested',GEOMETRY_NOT_SURVEY_CERTIFIED='true')
raster('Pecos_2025_anchored_NAVD88_ftUS.tif',np.where(valid,e,-9999),'float32',-9999);raster('Pecos_terrain_provenance.tif',label,'uint8',0,h);raster('Pecos_mainline_mask.tif',main.astype('uint8'),'uint8',0,h);raster('Pecos_Manning_n_assumed.tif',np.where(valid,.035-.02*cov,-9999),'float32',-9999,h);raster('Pecos_runoff_fraction_assumed.tif',np.where(valid,.45+.5*cov,-9999),'float32',-9999,h)
(target/'Pecos.prj').write_text(h.to_wkt('WKT1_ESRI'))
from shapely.geometry import box
poly=unary_union([shape(g) for g,val in shapes(np.flipud(valid.astype('uint8')),mask=np.flipud(valid),transform=transform) if val==1]);
# Actual valid domain geometry; preserve holes and disconnected edges, not a rectangular filled terrain.
import json
(target/'valid_domain.geojson').write_text(json.dumps({'type':'FeatureCollection','name':'Measured and explicitly interpolated cells','crs':{'type':'name','properties':{'name':'EPSG:6430'}},'features':[{'type':'Feature','properties':{'name':'Pecos_2D','cell_ft':10},'geometry':mapping(poly)}]}))
# HEC geometry import uses shapefile with CRS.
np.savez_compressed(T/'anchored_grid.npz',z=np.where(valid,e,0),valid=valid,cover=cov,main=main,filled=(label>=2),measured=(label==1),inlet=np.zeros_like(e),provenance=label)
report={'number_of_cells':int(label.size),'observed_cells':int((label==1).sum()),'bridge_interpolated':int((label==2).sum()),'isolated_gap_interpolated':int((label==3).sum()),'no_data':int((label==0).sum()),'road_cells':int(main.sum()),'mainline_no_data':int((main&~valid).sum()),'model_horizontal_epsg':6430,'vertical_epsg':6360,'unit':'US survey feet','source_epoch':'2025-06-13','source_shifts_utm_m':shift.tolist(),'valid_geometry_type':poly.geom_type,'valid_domain_ft2':float(poly.area),'bridge_left_right_ft':[float(left),float(right)],'reference_bridge_median_ft':{str(yr):float(np.median(refs[yr][over])) for yr in refs},'old_dem_used_to_fill':False,'current_utility_values_used':False};(target/'terrain_manifest.json').write_text(json.dumps(report,indent=2));print(report,flush=True)
