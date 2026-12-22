from pathlib import Path
import numpy as np, json, hashlib, rasterio, pyproj
from rasterio.features import geometry_mask
from shapely.geometry import shape, Polygon, mapping, box
from shapely.ops import orient
from scipy.ndimage import binary_dilation
root=Path(__file__).resolve().parent; pkg=root/'package'
ref=root/'USGS_2020_pre_event_dem.tif'
expected=(pkg/'audit'/'reference_source_hashes.txt').read_text().splitlines()[1].split()[0]
assert hashlib.sha256(ref.read_bytes()).hexdigest()==expected
shift=np.array(json.loads((pkg/'audit'/'registration.json').read_text())['shift_m_utm'])
ft=1200/3937; to=pyproj.Transformer.from_crs(6430,6342,always_xy=True)
reports={}
for mode,base in [('native','Pecos_2025_native_NAVD88_ftUS_horizontal_only.tif'),('candidate','Pecos_2025_anchored_NAVD88_ftUS_horizontal_only.tif')]:
    src=pkg/mode/base; out=root/('inputs_'+mode+'_rect');out.mkdir(exist_ok=True)
    geom=shape(json.loads((pkg/mode/'valid_domain.geojson').read_text())['features'][0]['geometry'])
    shell=orient(box(*geom.bounds),sign=-1.0)
    with rasterio.open(src) as s:
        z=s.read(1); prof=s.profile.copy();tf=s.transform
        inner=geometry_mask([mapping(shell)],out_shape=z.shape,transform=tf,invert=True)
        # guard cells are only for nearest terrain sampling outside outer edge, not modeled.
        guard=binary_dilation(inner,iterations=1); hole=(z==s.nodata)&guard
        r,c=np.where(hole);x=tf.c+tf.a*(c+.5)+tf.b*(r+.5);y=tf.f+tf.d*(c+.5)+tf.e*(r+.5)
        x=np.asarray(x); y=np.asarray(y);u,v=to.transform(x,y)
        # The native survey's empirical offset is removed from the historical DEM
        # only in the explicitly labeled older-fill sensitivity case.
        if mode=='native':u+=shift[0];v+=shift[1]
        with rasterio.open(ref) as dem:
            rt=dem.transform; ci=np.floor((u-rt.c)/rt.a).astype(int); ri=np.floor((v-rt.f)/rt.e).astype(int); win=rasterio.windows.Window(int(ci.min()),int(ri.min()),int(ci.max()-ci.min()+1),int(ri.max()-ri.min()+1)); vals=dem.read(1,window=win)[ri-ri.min(),ci-ci.min()].astype(float)
            assert np.all(np.isfinite(vals)) and np.all(vals>0)
        vals/=ft
        if mode=='native':vals-=shift[2]/ft
        z[hole]=vals
        assert np.all(z[inner]!=s.nodata)
        prof.update(compress='deflate')
        with rasterio.open(out/'terrain_hybrid.tif','w',**prof) as o:
            o.write(z,1);o.update_tags(VERTICAL_DATUM='NAVD88 GEOID18 ftUS',GEOMETRY='2025 survey terrain plus explicit 2020 archival fill for no-data; no post-event physical geometry')
        with rasterio.open(pkg/mode/'Pecos_terrain_provenance.tif') as p:
            mask=p.read(1);mp=p.profile.copy()
        mask[hole]=4
        with rasterio.open(out/'terrain_provenance.tif','w',**mp) as o:
            o.write(mask,1);o.update_tags(classes='1 2025 derived observed; 2 bridge estimate; 3 local interpolation; 4 archived 2020 DEM (native mode inverse translation); 0 missing/outside')
        (out/'perimeter.geojson').write_text(json.dumps(mapping(shell)))
        reports[mode]={'area_sqft':shell.area,'internal_old_fill_cells':int((hole&inner).sum()),'guard_old_fill_cells':int((hole&~inner).sum()),'inside_cells':int(inner.sum()),'source_valid_cells':int((inner&~hole).sum()),'min_ft':float(z[inner].min()),'max_ft':float(z[inner].max()),'old_data_acquisition':'2020-2021','old_data_source_alignment':'inverse candidate transform' if mode=='native' else 'published NAD83(2011) UTM13 and NAVD88'}
        print(mode,reports[mode],flush=True)
(root/'hybrid_rect_report.json').write_text(json.dumps(reports,indent=2))



