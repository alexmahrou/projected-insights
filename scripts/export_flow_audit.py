"""Export verified native HEC-RAS 7.0.2 face vectors and discharge, in scene CRS."""
import pathlib,json,numpy as np,h5py,hashlib
p=pathlib.Path(__file__).resolve().parent
origin=np.array([3138000.,1164000.,5220.]); base='Results/Unsteady/Output/Output Blocks/Base Output/Unsteady Time Series/2D Flow Areas/Pecos'
out={}
for key,case in [('hec-native-open','Pecos_native_padded_rect_20ft'),('hec-candidate-open','Pecos_candidate_padded_rect_20ft')]:
 path=next((p/'runs'/case).glob('*.p01.hdf'))
 with h5py.File(path) as h:
  g=h['Geometry/2D Flow Areas/Pecos'];bc=h['Geometry/Boundary Condition Lines'];a=h[base]
  real=g['Cells Surface Area'][:]>0;xy=g['Cells Center Coordinate'][:];fp=g['FacePoints Coordinate'][:];fidx=g['Faces FacePoint Indexes'][:];norm=g['Faces NormalUnitVector and Length'][:,:2];cent=fp[fidx].mean(1)-origin[:2];ci=g['Faces Cell Indexes'][:]
  vel=a['Face Velocity'][:];ws=a['Water Surface'][:];faceZ=g['Faces Minimum Elevation'][:]
  interior=(ci>=0).all(1)&real[np.maximum(ci[:,0],0)]&real[np.maximum(ci[:,1],0)]
  delta=xy[ci[interior,1]]-xy[ci[interior,0]];assert np.min(np.sum(delta*norm[interior],axis=1))>0
  # Fixed subset: max absolute velocity face per 100x100-ft bin. Arrows are measured HEC normal components, not particle trajectories.
  maxima=np.max(np.abs(vel),axis=0); bins={}
  for j in np.flatnonzero(interior):
   b=tuple(np.floor(cent[j]/100).astype(int));old=bins.get(b)
   if old is None or maxima[j]>maxima[old]: bins[b]=j
  chosen=np.array(sorted(bins.values(),key=lambda j:-maxima[j])[:100],int)
  # Source data are normal velocity ft/s and WSE ft. Store actual face midpoint and normal.
  loc=np.column_stack([cent[chosen],norm[chosen],faceZ[chosen]-origin[2]])
  fvel=vel[:,chosen];fz=np.maximum(ws[:,ci[chosen,0]],ws[:,ci[chosen,1]])-origin[2]
  geometry=[];series=[];qsum=[]
  for i,name in enumerate(['Open1','Open2','Open3','Open4']):
   d=a['Boundary Conditions'][name+' - Flow per Face'];ind=d.attrs['Faces'];q=d[:];stage=a['Boundary Conditions'][name+' - Stage per Face'][:]-origin[2];total=a['Boundary Conditions'][name][:,1]
   # Each edge has nonnegative flow; verify total against face values.
   assert np.allclose(q.sum(1),total,rtol=1e-5,atol=1e-4) and np.min(q)>-1e-5
   select=np.argsort(np.max(q,axis=0))[-16:]
   for j in select:
    k=ind[j];c=ci[k];assert real[c].sum()==1
    toward=xy[c[~real[c]][0]]-xy[c[real[c]][0]]
    n=norm[k]*np.sign(np.dot(norm[k],toward))
    geometry.append([float(cent[k,0]),float(cent[k,1]),float(n[0]),float(n[1]),i])
    series.append(np.column_stack([q[:,j],stage[:,j]]))
   poly=bc['Polyline Points'][i*2:i*2+2]-origin[:2]
   qsum.append([name,poly.tolist(),np.round(total,4).tolist()])
  out[key]={'hdf_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'native_frames':62,'velocity_faces':np.round(loc,4).tolist(),'velocity_ft_s':np.round(fvel[1:],3).tolist(),'velocity_wse_local_ft':np.round(fz[1:],3).tolist(),'boundary_faces':geometry,'boundary_q_stage':np.round(np.stack(series,axis=1)[1:],3).tolist(),'edges':qsum}
outpath=p/'app-stage/static/flow-audit.json';outpath.write_text(json.dumps({'source':'Native Windows HEC-RAS 7.0.2 HDF; verified cloud replay matches WSE/rain arrays, not separately verified face-flow arrays. Boundary flow sampled each 120 s; outward normal signs from real/ghost centers. Arrows sampled, not particle tracks.','coordinates':'Local feet relative to EPSG:6430 origin [3138000,1164000], NAVD88 vertical 5220 ftUS','cases':out},separators=(',',':')))
print(outpath.stat().st_size,[(k,len(v['velocity_faces']),len(v['boundary_faces'])) for k,v in out.items()])
