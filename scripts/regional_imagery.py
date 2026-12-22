"""Combine two same-day NAIP orthophotos on the regional EPSG:6430 grid.
Alpha masks, not dark-pixel heuristics, determine source coverage.
This visual-only layer is independent of the event geometry/solver.
"""
import hashlib, io, json
from PIL import Image

BBOX=(3135000,1160900,3142600,1167500)
SIZE=(1900,1650)  # exactly 4 US survey ft per pixel
ITEMS=(
    ("co_m_3910516_se_13_030_20230925_20240104","7d90da39072ee617ac549b47f9a7b17eb6666dbbfaf28b8a4a4c06e73450471f"),
    ("co_m_3910409_sw_13_030_20230925_20240104","24c43cb29349cdabbb00c218c219a546cb24e83d962055bb1f178f246a8f978b"),
)
def source(item):
    bbox=','.join(map(str,BBOX))
    return f"https://planetarycomputer.microsoft.com/api/data/v1/item/bbox/{bbox}/{SIZE[0]}x{SIZE[1]}.png?collection=naip&item={item}&assets=image&asset_bidx=image%7C1%2C2%2C3&coord_crs=epsg:6430&dst_crs=epsg:6430"

def prepare_regional_imagery(target,read):
    info={"available":False,"source":"USDA NAIP via Microsoft Planetary Computer","acquired":"2023-09-25","native_resolution_m":0.3,"pixel_size_ft_us":4,"width":SIZE[0],"height":SIZE[1],"bbox":list(BBOX),"origin":[3138000,1164000],"epsg":6430,"sources":[{"item":i,"url":source(i),"sha256":s} for i,s in ITEMS],"note":"Aerial context predates the event. Projected onto ground and mapped roof envelopes; walls remain untextured. Not a 2025 survey."}
    try:
        images=[]
        for item,expected in ITEMS:
            b=read(source(item),12*1024*1024)
            if hashlib.sha256(b).hexdigest()!=expected:raise ValueError("NAIP tile hash mismatch")
            with Image.open(io.BytesIO(b)) as im:
                if im.size!=SIZE or im.mode!='RGBA':raise ValueError("Unexpected NAIP raster dimensions or mask")
                images.append(im.copy())
        merged=Image.alpha_composite(images[1],images[0])
        if merged.getchannel('A').getextrema()!=(255,255):raise ValueError("Regional coverage incomplete")
        output=io.BytesIO();merged.convert('RGB').save(output,format='JPEG',quality=88,optimize=True)
        b=output.getvalue()
        (target/'weather-regional-ortho.jpg').write_bytes(b)
        info.update(available=True,coverage_fraction=1.0,jpeg_sha256=hashlib.sha256(b).hexdigest())
        print("Regional NAIP verified:",SIZE,"100% coverage",len(b),info['jpeg_sha256'],flush=True)
    except Exception as e:
        print("Optional regional imagery unavailable:",type(e).__name__,str(e)[:120],flush=True)
    (target/'weather-regional-ortho.json').write_text(json.dumps(info,indent=2))
    return info
