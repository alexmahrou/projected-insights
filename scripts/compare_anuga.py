"""Summarize independent hydraulic engine agreement from matched saved frames."""
from pathlib import Path
import argparse,base64,gzip,json
import numpy as np
FT=1200/3937

def compare(grid,original,other,frames):
 g=np.load(grid); mask=g['valid']&g['main'];b=json.loads(original.read_text());a=json.loads(other.read_text());
 for key in ('grid_sha256','rain_sha256','scenario'): assert b[key]==a[key], key
 original_depth=np.frombuffer(gzip.decompress(base64.b64decode(b['frames_b64'])),dtype='<u2').reshape(b['shape'])/(FT*1000)
 h=np.load(frames)['frames']; assert h.shape==tuple(b['shape']); assert len(a['stats'])==len(b['stats'])
 comparisons=[]
 for i,(ref,run) in enumerate(zip(b['stats'],a['stats'])):
  assert ref['utc']==run['utc'];x=original_depth[i][mask];y=h[i][mask];m1=x>=1;m2=y>=1;union=(m1|m2).sum();intersection=(m1&m2).sum();p1=np.unravel_index(np.argmax(np.where(mask,original_depth[i],-np.inf)),mask.shape);p2=np.unravel_index(np.argmax(np.where(mask,h[i],-np.inf)),mask.shape)
  comparisons.append(dict(utc=ref['utc'],original_max_ft=ref['road_max_ft'],anuga_max_ft=run['max_ft'],original_area_ge1ft_sqft=ref['road_area_over_1ft'],anuga_area_ge1ft_sqft=run['area_over_1ft'],iou_ge1ft=float(intersection/union) if union else None,mean_abs_cell_depth_difference_ft=float(np.mean(np.abs(x-y))),deepest_cell_separation_ft=float(np.linalg.norm(np.subtract(p1,p2))*10),anuga_water_balance_residual_m3=run['residual_m3'],rain_volume_delta_m3=float(run['rain_m3']-ref['received_ft3']*FT**3)))
 return dict(engine=a['engine'],algorithm=a.get('algorithm'),max_timestep_seconds=a.get('max_timestep_seconds'),scenario=a['scenario'],grid_sha256=a['grid_sha256'],rain_sha256=a['rain_sha256'],triangles=a['triangles'],frames=comparisons)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('grid',type=Path);p.add_argument('original',type=Path);p.add_argument('other',type=Path);p.add_argument('frames',type=Path);a=p.parse_args();print(json.dumps(compare(a.grid,a.original,a.other,a.frames),indent=2))
