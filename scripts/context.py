"""Compile a bounded regional map: USGS DEM, Overture road vector tiles,
DRCOG 2024 roofprints. Background only, never input to the event solver.
Every source is reprojected to the same local EPSG:6430 US survey ft frame.
"""
import io,urllib.parse,urllib.request,functools,gzip,json,math,base64,hashlib
from pathlib import Path
import numpy as np
from pyproj import Transformer
import tifffile,shapely
from shapely.geometry import Polygon,LineString,box
from pmtiles.reader import Reader
import mapbox_vector_tile
X0,Y0,X1,Y1=3135000,1160900,3142600,1167500
E0,N0,Z0=3138000,1164000,5220
LX0,LY0,LX1,LY1=X0-E0,Y0-N0,X1-E0,Y1-N0
NX,NY=190,165
FG=box(0,-220,1600,700)
CLIP=box(LX0,LY0,LX1,LY1)
OUTER=CLIP.difference(FG)
DEM_BASE='https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage'
DEM_URL=DEM_BASE+'?'+urllib.parse.urlencode(dict(bbox=f'{X0},{Y0},{X1},{Y1}',bboxSR='6430',imageSR='6430',size=f'{NX},{NY}',format='tiff',pixelType='F32',interpolation='RSP_BilinearInterpolation',f='image'))
BUILD_BASE='https://gis.drcog.org/server/rest/services/RDC/PLANIMETRICS_2024_BUILDING_ROOFPRINTS_TOTAL/MapServer/0/query'
BUILD_BBOX='-105.020,39.773,-104.992,39.793'
OVERTURE='https://overturemaps-extras-us-west-2.s3.us-west-2.amazonaws.com/tiles/2026-12-16.0/transportation.pmtiles'
T=Transformer.from_crs(4326,6430,always_xy=True)
INV=Transformer.from_crs(6430,4326,always_xy=True)
def pack(verts):
    a=np.asarray(verts,dtype='<f4').reshape(-1,3)
    return {'vertices':len(a),'positions_gzip_b64':base64.b64encode(gzip.compress(a.tobytes(),compresslevel=6,mtime=0)).decode('ascii')}
def to_scene(x,y,z):return (x,z-Z0,-y)
def polygons(g):
    if g.is_empty:return []
    if g.geom_type=='Polygon':return [g]
    if hasattr(g,'geoms'):return [p for a in g.geoms for p in polygons(a)]
    return []
def lines(g):
    if g.is_empty:return []
    if g.geom_type=='LineString':return [g]
    if hasattr(g,'geoms'):return [p for a in g.geoms for p in lines(a)]
    return []
def triangle_roof(p,z,verts):
    for t in shapely.constrained_delaunay_triangles(p).geoms:
        c=list(t.exterior.coords)[:3]
        if len(c)==3:verts.extend(to_scene(x,y,z) for x,y in c)
def walls(p,bottom,top,verts):
    for ring in [p.exterior,*p.interiors]:
        c=list(ring.coords)
        for (x,y),(u,v) in zip(c,c[1:]):
            a=to_scene(x,y,bottom);b=to_scene(u,v,bottom);c1=to_scene(u,v,top);d=to_scene(x,y,top)
            verts.extend([a,b,c1,a,c1,d])
def build_context(target,read):
    result={'available':False,'extent_local':[LX0,LY0,LX1,LY1],'crs':6430,'vertical':'NAVD88 feet; contextual DEM converted from meters; building roofprint elevations from DRCOG, not survey of event','look_at':[800,20,-265],'sources':{'dem':DEM_URL,'buildings':BUILD_BASE,'overture':OVERTURE,'overture_license':'ODbL 1.0; © Overture Maps Foundation and © OpenStreetMap contributors','drcog_license':'CC BY 3.0; © Denver Regional Council of Governments, 2024 Building Roofprints','source_dates':'3DEP dynamic service 2026-11-23 publication catalog; DRCOG 2024; Overture release 2026-12-16 (post-event context)'}}
    raw=read(DEM_URL,4*1024*1024)
    with tifffile.TiffFile(io.BytesIO(raw)) as f:
        dem=f.asarray().astype(np.float32)
        tags=f.pages[0].tags
        assert dem.shape==(NY,NX) and np.isfinite(dem).all()
        assert tuple(tags['ModelPixelScaleTag'].value[:2])==(40.,40.)
        assert tuple(tags['ModelTiepointTag'].value[3:5])==(float(X0),float(Y1))
    dem=dem/0.3048006096012192
    def elev(x,y):
        u=np.clip((x-LX0)/40-.5,0,NX-1);v=np.clip((LY1-y)/40-.5,0,NY-1)
        i,j=int(u),int(v);ii,jj=min(i+1,NX-1),min(j+1,NY-1);fx,fy=u-i,v-j
        return float((1-fy)*((1-fx)*dem[j,i]+fx*dem[j,ii])+fy*((1-fx)*dem[jj,i]+fx*dem[jj,ii]))
    # Coarse mesh excludes every triangle intersecting measured scene.
    terrain=[]
    for j in range(NY-1):
        for i in range(NX-1):
            x=LX0+(i+.5)*40;y=LY1-(j+.5)*40
            if x<1600 and x+40>0 and y>-220 and y-40<700:continue
            a=to_scene(x,y,dem[j,i]);b=to_scene(x+40,y,dem[j,i+1]);c=to_scene(x,y-40,dem[j+1,i]);d=to_scene(x+40,y-40,dem[j+1,i+1])
            terrain.extend([a,c,b,b,c,d])
    result['terrain']=pack(terrain);result['dem_source_sha256']=hashlib.sha256(raw).hexdigest();result['terrain_cells']=[NX,NY];result['display_resolution_ft']=40
    del terrain
    # Esri JSON roofprint rings. Positive heights reflect mapped roof-to-ground
    # elevation. If source ground is valid retain roof altitude; the foundation
    # extends to the lower context surface so no unsupported floating envelope.
    roofs=[];faces=[];stats={'source_features':0,'roofparts_rendered':0,'foreground_excluded':0,'invalid_or_missing_height':0,'dem_base_fallback':0}
    page=0
    while True:
        q=dict(where='1=1',geometry=BUILD_BBOX,geometryType='esriGeometryEnvelope',inSR=4326,outSR=6430,spatialRel='esriSpatialRelIntersects',outFields='OBJECTID,Building_ID,Bldg_Height,Ground_Elevation,Bldg_Type,Update_Status,Source',orderByFields='OBJECTID ASC',resultOffset=page*2000,resultRecordCount=2000,returnGeometry='true',f='json')
        url=BUILD_BASE+'?'+urllib.parse.urlencode(q)
        d=json.loads(read(url,24*1024*1024));assert 'error' not in d and d['spatialReference']['latestWkid']==6430
        for feat in d['features']:
            stats['source_features']+=1
            at=feat['attributes'];h=at.get('Bldg_Height');ground=at.get('Ground_Elevation')
            if not isinstance(h,(int,float)) or not 0<h<1000:stats['invalid_or_missing_height']+=1;continue
            rings=feat.get('geometry',{}).get('rings',[])
            pp=[]
            for rr in rings:
                if len(rr)<4:continue
                p=Polygon([(x-E0,y-N0) for x,y,*_ in rr])
                if not p.is_empty and p.area>4:pp.append(p)
            if not pp:continue
            # Esri outer rings clockwise, holes counterclockwise; use containment.
            outers=[p for p in pp if not p.exterior.is_ccw] or [max(pp,key=lambda p:p.area)]
            holes=[p for p in pp if p not in outers]
            for p in outers:
                try:
                    inside=[list(hole.exterior.coords) for hole in holes if p.covers(hole.representative_point())]
                    poly=shapely.make_valid(Polygon(p.exterior.coords,inside))
                    if poly.intersects(FG):stats['foreground_excluded']+=1;continue
                    poly=poly.intersection(CLIP).simplify(.75,preserve_topology=True)
                    for piece in polygons(poly):
                        if piece.area<8:continue
                        mid=piece.representative_point();base_dem=elev(mid.x,mid.y)
                        if not isinstance(ground,(int,float)) or not 4800<ground<5800:
                            ground=base_dem;stats['dem_base_fallback']+=1
                        top=ground+h
                        # Display volume only, foundation extends into coarse DEM.
                        bottom=min(ground,base_dem)-.3
                        triangle_roof(piece,top,roofs);walls(piece,bottom,top,faces);stats['roofparts_rendered']+=1
                except (ValueError,shapely.errors.GEOSException):stats['invalid_or_missing_height']+=1
        if not d.get('exceededTransferLimit'):break
        page+=1
        if page>=10:raise RuntimeError("Building query exceeded bounded page count")
    result['roof_mesh']=pack(roofs);result['wall_mesh']=pack(faces);result['building_counts']=stats
    del roofs,faces
    # Read only tiles intersecting local region. No global download or browser key.
    @functools.lru_cache(maxsize=128)
    def get_bytes(offset,length):
        if length>8*1024*1024:raise ValueError('PMTiles range too large')
        req=urllib.request.Request(OVERTURE,headers={'Range':f'bytes={offset}-{offset+length-1}'})
        with urllib.request.urlopen(req,timeout=30) as r:
            out=r.read(length+1)
            if r.status!=206 or len(out)!=length:raise ValueError('Unexpected PMTiles range response')
            return out
    reader=Reader(get_bytes);z=min(14,reader.header()['max_zoom']);S=2**z
    def tx(lon):return (lon+180)/360*S
    def ty(lat):return (1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*S
    corners=[INV.transform(x,y) for x in [X0,X1] for y in [Y0,Y1]]
    xs=[int(tx(x)) for x,y in corners];ys=[int(ty(y)) for x,y in corners]
    tiles=[];road_verts=[];road_classes={};road_ids=set()
    for ix in range(min(xs),max(xs)+1):
        for iy in range(min(ys),max(ys)+1):
            b=reader.get(z,ix,iy)
            if not b:continue
            tiles.append([z,ix,iy])
            if b.startswith(b'\x1f\x8b'):b=gzip.decompress(b)
            layer=mapbox_vector_tile.decode(b,default_options={'y_coord_down':True})['segment'];extent=layer['extent']
            def xy(coords):
                a=np.asarray(coords);lon=(ix+a[:,0]/extent)/S*360-180;lat=np.degrees(np.arctan(np.sinh(np.pi*(1-2*(iy+a[:,1]/extent)/S))));X,Y=T.transform(lon,lat)
                return np.column_stack((X-E0,Y-N0))
            for item in layer['features']:
                props=item['properties'];geo=item['geometry']
                if props.get('subtype')!='road':continue
                cls=props.get('class','other')
                # Centerline widths solely for cartographic rendering.
                if cls in {'footway','path','cycleway','steps','bridleway','track','service'}:continue
                wid={'motorway':38,'trunk':30,'primary':25,'secondary':19,'tertiary':16,'residential':12,'unclassified':12,'living_street':10}.get(cls,10)
                geos=[geo['coordinates']] if geo['type']=='LineString' else geo['coordinates'] if geo['type']=='MultiLineString' else []
                for coords in geos:
                    if len(coords)<2:continue
                    l=LineString(xy(coords))
                    for line in lines(l.intersection(OUTER)):
                        if line.length<4:continue
                        road_ids.add(props.get('id'));road_classes[cls]=road_classes.get(cls,0)+1
                        # Tessellate each segment as a simple draped road ribbon.
                        arr=list(line.coords)
                        for (x,y),(u,v) in zip(arr,arr[1:]):
                            dx,dy=u-x,v-y;n=math.hypot(dx,dy)
                            if n<.1:continue
                            ox,oy=-dy/n*wid/2,dx/n*wid/2
                            a=(x+ox,y+oy);bb=(x-ox,y-oy);c=(u-ox,v-oy);dd=(u+ox,v+oy)
                            if any(0<qx<1600 and -220<qy<700 for qx,qy in [a,bb,c,dd]):continue
                            road_verts.extend(to_scene(qx,qy,elev(qx,qy)+.35) for qx,qy in [a,bb,c,a,c,dd])
    result['roads']=pack(road_verts);result['road_features']=len(road_ids);result['road_classes']=road_classes;result['tiles']=tiles;result['available']=True
    (target/'weather-context.json').write_text(json.dumps(result,separators=(',',':')))
    print('Context compiled:',stats,'Overture roads',len(road_ids),'tiles',tiles,'DEM',dem.shape,'bytes',(target/'weather-context.json').stat().st_size,flush=True)
    return result
