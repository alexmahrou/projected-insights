import json, numpy as np,glob,pyproj
from pathlib import Path
T=Path('/tmp/anchor'); p=np.concatenate([np.load(f)['ground'] for f in glob.glob(str(T/'DRCOG*.npz'))]); q=json.load(open(T/'denver_control.json'))['features'][0];x,y=q['geometry']['x'],q['geometry']['y']; elev=float(q['attributes']['NAV88ELEVATION']);to=pyproj.Transformer.from_crs(6430,6342,always_xy=True);back=pyproj.Transformer.from_crs(6342,6430,always_xy=True);dx,dy,dz=json.load(open(T/'registration.json'))['shift_m_utm'];u,v=to.transform(x,y);rx,ry=back.transform(u-dx,v-dy);data={}
for name,a,b,d in [('native',x,y,0),('candidate',rx,ry,dz/(1200/3937))]:
 r=np.hypot(p[:,0]-a,p[:,1]-b);data[name]={}
 for rad in [.5,1,2,3,5,8,10,15]:
  k=r<rad
  if k.any():data[name][str(rad)]={'n':int(k.sum()),'median_ft':float(np.median(p[k,2]+d)),'median_minus_mark_ft':float(np.median(p[k,2]+d)-elev),'max_ft':float(np.max(p[k,2]+d))}
f=json.load(open(T/'checkpoints_utm.geojson'))['features']; xx,yy=back.transform(*np.array([i['geometry']['coordinates'][:2] for i in f]).T);dist=np.hypot(xx-3138800,yy-1164240); ix=np.argsort(dist)
report={'mark':q['attributes']['COMMONNAME'],'survey_date_NAVD88':'2018-10-19','description':q['attributes']['DESCRIPTION'],'reported_elevation_ft_NAVD88':elev,'transformed_EPSG6430':[x,y],'neighborhood_diagnostic':data,'limitation':'No positively identified brass cap; local curb points are neighborhood checks only; GIS projected coordinates not fully verified survey-quality horizontal positions. Not fitted.','usgs_2020':{'count':len(f),'nearest_checkpoint_id':f[ix[0]]['properties']['srcChkptId'],'nearest_distance_ft':float(dist[ix[0]]),'nearest_NVA_distance_ft':float(min(dist[i] for i in ix if f[i]['properties']['Lndcover']=='NVA')),'nva_count':123,'DEM_RMSE_cm':6.92,'LPC_RMSE_cm':6.86,'conclusion':'No checkpoint within scene; cannot qualify 2025 mobile LiDAR accuracy with these.'}}
(T/'control_report.json').write_text(json.dumps(report,indent=2));print(report)
