"""Build bounded, reproducible optical context for the exact survey grid.
USDA NAIP Sept 25 2023 RGB, original 0.3 m; projected to EPSG:6430,
1.0 US survey ft/pixel. The paired GeoTIFF was independently verified
with GDAL geotransform (3138000,1,0,1164700,0,-1).
"""
import hashlib,json
BASE="https://planetarycomputer.microsoft.com/api/data/v1/item/bbox/3138000,1163780,3139600,1164700/1600x920."
QUERY="?collection=naip&item=co_m_3910516_se_13_030_20230925_20240104&assets=image&asset_bidx=image%7C1%2C2%2C3&coord_crs=epsg:6430&dst_crs=epsg:6430"
JPEG_SHA="417d51b8593dfd389f6a129cbb2f87add214b6d42fc83cfa82c4d1069bbd303a"
def prepare_imagery(target,read):
    info={"available":False,"source":"USDA National Agriculture Imagery Program (NAIP)","acquired":"2023-09-25","native_resolution_m":0.3,"epsg":6430,"pixel_size_ft_us":1,"width":1600,"height":920,"bbox":[3138000,1163780,3139600,1164700],"origin":[3138000,1164000],"jpeg_source":BASE+"jpg"+QUERY,"geotiff_source":BASE+"tif"+QUERY,"geotiff_sha256":"263bd41ab13a8fc19e9fe7e5f151178fc93c5887a323665a893db9c279fb741b","jpeg_sha256":JPEG_SHA,"credit":"USDA NAIP · Sept 25, 2023 · Microsoft Planetary Computer delivery · pre-event context, not incident footage","source_catalog":"https://planetarycomputer.microsoft.com/dataset/naip","note":"Orthorectified aerial imagery is older than the June 2025 LiDAR and flood. Textured ground mesh is approximate; bridge occlusion is masked. Roof/vertical-face textures are not reconstructed."}
    try:
        b=read(info["jpeg_source"],2*1024*1024)
        if not b.startswith(b"\xff\xd8") or hashlib.sha256(b).hexdigest()!=JPEG_SHA:raise ValueError("Imagery snapshot hash mismatch")
        (target/"weather-ortho.jpg").write_bytes(b); info["available"]=True
        print("Verified NAIP JPG",len(b),JPEG_SHA,flush=True)
    except Exception as e:
        print("Optional NAIP context unavailable:",type(e).__name__,flush=True)
    (target/"weather-ortho.json").write_text(json.dumps(info,indent=2))
