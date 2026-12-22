"""Read-only inspection screening from persisted weather runs.
No calculations change the hydraulic model or initiate new work.
"""
from __future__ import annotations
import base64, gzip, hashlib
from datetime import datetime
import numpy as np
from pyproj import Transformer

EVENT="2025-06-26T02:00:00Z"
ORDER=("blocked","limited","open")
THRESHOLD_MM=305  # rounded 1 US survey foot in encoded depth frames
LIMIT="Uncalibrated retrospective screening, not a lane closure, design, or work order. Drain capacity assumed; current inlet inventory not verified for event date. Nearest inlet is proximity only."

def decision(grid,runs,grid_arrays,grid_hash,transform=None):
    nx,ny=int(grid["nx"]),int(grid["ny"])
    dx=float(grid["dx"]); origin=grid["origin"]
    main=np.asarray(grid_arrays["main"],bool)&np.asarray(grid_arrays["valid"],bool)
    filled=np.asarray(grid_arrays["filled"],bool)
    if main.shape!=(ny,nx) or filled.shape!=main.shape:
        raise ValueError("Unexpected analysis grid")
    ref=runs["limited"]; times=[s["utc"] for s in ref["stats"]]
    event=times.index(EVENT)
    step=(datetime.fromisoformat(times[1])-datetime.fromisoformat(times[0])).total_seconds()/60
    if step!=2 or len(times)!=61: raise ValueError("Unexpected replay timing")
    for a in runs.values():
        if (a["grid_sha256"]!=grid_hash or a["rain_sha256"]!=ref["rain_sha256"] or
            a["solver_version"]!=ref["solver_version"] or [s["utc"] for s in a["stats"]]!=times or
            a["shape"]!=[len(times),ny,nx]): raise ValueError("Scenarios are not comparable")
    depth={}
    def decode(a):
        arr=np.frombuffer(gzip.decompress(base64.b64decode(a["frames_b64"])),dtype="<u2").reshape(len(times),ny,nx)
        return np.where(arr==65535,0,arr)
    for name in ORDER: depth[name]=decode(runs[name])
    scenarios={}
    for name in ORDER:
        a=runs[name]; stats=a["stats"]; above=[s["road_area_over_1ft"]>0 for s in stats]
        scenarios[name]={
            "capacity":a["capacity_cfs_per_inlet"],"runner":a.get("runner","Unknown"),
            "commit":a.get("commit"),"solver_version":a["solver_version"],
            "grid_sha256":a["grid_sha256"],"rain_sha256":a["rain_sha256"],
            "peak_depth_ft":a["max_road_depth_ft"],"peak_area_ft2":max(s["road_area_over_1ft"] for s in stats),
            "event_depth_ft":stats[event]["road_max_ft"],"event_area_ft2":stats[event]["road_area_over_1ft"],
            "threshold_samples":sum(above),"threshold_sample_minutes":sum(above)*step,
            "still_above_at_end":above[-1],
            "stats":[{k:s[k] for k in ("utc","road_max_ft","road_area_over_1ft","road_p95_ft")} for s in stats]}
    # Stable 100-ft longitudinal screening zones, NOT lanes or asset boundaries.
    # Include any zone with >=1 ft in any scenario. Rank by limited-drain
    # exposure (cell-minutes) then peak depth. Use actual solver mainline mask.
    xx,yy=np.meshgrid(grid["x0"]+(np.arange(nx)+.5)*dx,grid["y0"]+(np.arange(ny)+.5)*dx)
    exposed=main & np.logical_or.reduce([np.any(d>=THRESHOLD_MM,axis=0) for d in depth.values()])
    z=np.asarray(grid_arrays["z"])
    if transform is None:
        transform=Transformer.from_crs(6430,4326,always_xy=True).transform
    def wgs(x,y):
        lon,lat=transform(float(origin[0]+x),float(origin[1]+y))
        return [round(float(lon),8),round(float(lat),8)]
    features=[]
    for zone in sorted(set(np.floor(xx[exposed]/100).astype(int))):
        lo=int(zone)*100; hi=lo+100
        zone_mask=main&(xx>=lo)&(xx<hi)
        active=exposed&zone_mask
        if not active.any(): continue
        # Representative point is deepest sampled limited cell, or worst scenario if limited never reaches threshold.
        peak=depth["limited"].max(axis=0)
        if not (peak[active]>=THRESHOLD_MM).any(): peak=np.maximum.reduce([d.max(axis=0) for d in depth.values()])
        j,i=np.unravel_index(np.argmax(np.where(active,peak.astype(np.int32),-1)),main.shape)
        x,y=float(xx[j,i]),float(yy[j,i]); nearest=min(grid["inlets"],key=lambda a:(a[0]-x)**2+(a[1]-y)**2,default=None)
        props={"id":f"I70-P-{zone:02d}","zone_from_ft":lo,"zone_to_ft":hi,
               "local_x":x,"local_y":y,"terrain_z_ft":round(float(z[j,i]),3),
               "easting_ft":round(origin[0]+x,2),"northing_ft":round(origin[1]+y,2),
               "crs":"EPSG:6430 (ftUS); elevation EPSG:6360 NAVD88 (ftUS)",
               "candidate_class":"model-derived road screening zone; not surveyed asset",
               "exposed_cells_any_scenario":int(active.sum()),"inferred_exposed_cells":int((active&filled).sum()),
               "representative_terrain":"interpolated" if filled[j,i] else "LiDAR-derived",
               "nearest_inlet_id":str(nearest[3]) if nearest and nearest[3] is not None else None,
               "nearest_inlet_distance_ft":round(float(np.hypot(nearest[0]-x,nearest[1]-y)),1) if nearest else None,
               "nearest_inlet_coordinates":wgs(nearest[0],nearest[1]) if nearest else None,
               "inspection":"Field verify sag/drain inlet condition and connected capacity; obtain post-event water marks/extent.",
               "limitations":LIMIT,"event_utc":EVENT,"survey_date":"2025-06-13",
               "grid_sha256":grid_hash,"rain_sha256":ref["rain_sha256"],"solver_version":ref["solver_version"]}
        for name in ORDER:
            d=depth[name][:,zone_mask]; above=d>=THRESHOLD_MM; areas=above.sum(axis=1)*dx*dx
            props[name]={"peak_depth_ft":round(float(d.max()/304.8006096),2),
                         "event_depth_ft":round(float(d[event].max()/304.8006096),2),
                         "peak_area_ft2":int(areas.max()),"event_area_ft2":int(areas[event]),
                         "threshold_samples":int((areas>0).sum()),
                         "threshold_sample_minutes":int((areas>0).sum()*step),
                         "cell_minutes":int(above.sum()*step),
                         "still_above_at_end":bool(areas[-1]>0),
                         "frame_depth_ft":[round(float(v/304.8006096),2) for v in d.max(axis=1)],
                         "frame_area_ft2":[int(v) for v in areas]}
        features.append({"type":"Feature","geometry":{"type":"Point","coordinates":wgs(x,y)},"properties":props})
    features.sort(key=lambda a:(-a["properties"]["limited"]["cell_minutes"],-a["properties"]["limited"]["peak_depth_ft"],a["properties"]["id"]))
    for rank,feature in enumerate(features,1): feature["properties"]["rank"]=rank
    return {"version":"inspection-screen-v1","event_utc":EVENT,"event_index":event,"threshold_ft":1,
            "sample_interval_minutes":step,"scenario_order":list(ORDER),"times":times,"scenarios":scenarios,
            "limitations":LIMIT,"method":"100-ft longitudinal bins, actual mainline mask, any scenario ≥305 mm encoded depth; limited case ranked by cell-minutes then peak; sample-equivalent minutes, not continuous observed closure duration.",
            "grid_cells":int(main.sum()),"inferred_mainline_cells":int((main&filled).sum()),
            "shortlist":{"type":"FeatureCollection","features":features}}

