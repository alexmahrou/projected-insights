from pathlib import Path
import sys, json, datetime, os, math, subprocess, time, shutil
import numpy as np,pandas as pd
from shapely.geometry import shape,box,LineString
from shapely.ops import linemerge
from ras_commander import RasPrj, RasPlan, RasUnsteady, GeomStorage, GeomBcLines, GeomMesh, RasMap, RasCmdr, create_project_from_template, init_ras_project, RasTcu
from ras_commander.terrain import RasTerrain
root=Path(__file__).resolve().parent
exe=Path(r"C:\Program Files (x86)\HEC\HEC-RAS\7.0.2\Ras.exe")
mode=sys.argv[1] if len(sys.argv)>1 else 'native'
cell=20
name=f'Pecos_{mode}_padded_rect_20ft'
dest=root/'runs'/name
area='Pecos'
assert RasTcu.status(ras_version=exe).accepted,'Wait for USACE terms to be accepted.'
src=root/('inputs_'+mode+'_padded_rect')
poly=shape(json.loads((src/'perimeter.geojson').read_text()))
assert poly.is_valid and len(poly.interiors)==0
prj=create_project_from_template(dest,name,target_crs='EPSG:6430',include_unsteady_plan=True,overwrite=False)
project=RasPrj()
init_ras_project(prj,exe,ras_object=project,hide_intro=True)
geo=Path(project.geom_df.loc[0,'full_path']); flow=Path(project.unsteady_df.loc[0,'full_path'])
print('PRJ',prj,'geo',geo,'flow',flow,flush=True)
GeomStorage.set_2d_flow_area_perimeter(geo,area,geometry=poly,point_generation_data=[None,None,cell,cell])
GeomStorage.set_2d_flow_area_settings(geo,area,mannings_n=.025,locked=False)
# Outlets are the original study exterior boundary on rectangle edges, not identified drains.
xmin,ymin,xmax,ymax=poly.bounds
arcs=[LineString([(xmin+cell,ymin),(xmax-cell,ymin)]),LineString([(xmax,ymin+cell),(xmax,ymax-cell)]),LineString([(xmax-cell,ymax),(xmin+cell,ymax)]),LineString([(xmin,ymax-cell),(xmin,ymin+cell)])]
bc=[(f'Open{i+1}',line) for i,line in enumerate(arcs) if line.length>=cell*2]
GeomBcLines.add_bc_lines(geo,[{'name':n,'storage_area':area,'coordinates':list(line.coords)} for n,line in bc])
for n,line in bc:
    RasUnsteady.ensure_2d_boundary_location(flow,geo,area_2d=area,bc_line=n,ras_object=project)
    RasUnsteady.set_normal_depth_boundary(flow,.01,area_2d=area,bc_line=n,ras_object=project)
# Model entire area fits within the one actual MRMS central pixel. Exactly 61 two-minute increments.
data=json.loads((root/'package'/'rain'/'source_rain.json').read_text())
depth=np.array([f['grid'][4] for f in data['frames']],float)/30/25.4
rain=pd.DataFrame({'hour':np.arange(1,len(depth)+1)/30,'incremental_depth':depth,'cumulative_depth':np.cumsum(depth)})
RasUnsteady.ensure_2d_precipitation_boundary(flow,geo,area_2d=area,ras_object=project)
RasUnsteady.set_precipitation_hyetograph(flow,rain,boundary_name=area,ras_object=project)
RasPlan.update_simulation_date('01',datetime.datetime(2025,6,26,1,0),datetime.datetime(2025,6,26,3,2),ras_object=project)
RasPlan.update_plan_intervals('01',computation_interval='1SEC',mapping_interval='2MIN',output_interval='2MIN',instantaneous_interval='2MIN',ras_object=project)
RasPlan.update_run_flags('01',geometry_preprocessor=True,unsteady_flow_simulation=True,run_sediment=False,post_processor=False,floodplain_mapping=False,ras_object=project)
RasPlan.set_2d_flow_options('01',equation_set='SWE-ELM',include_default=True,cores=4,time_step_use_courant=True,time_step_max_courant=1.0,time_step_min_courant=.4,initial_conditions_time_hours=0,ras_object=project)
terrain=RasTerrain.create_terrain_from_rasters([src/'terrain_hybrid.tif'],dest/'Terrain',hecras_version='7.0.2',units='Feet',gdal_num_threads=2)
print('native terrain',terrain,flush=True)
RasMap.add_terrain_layer(terrain,prj.with_suffix('.rasmap'),layer_name='Terrain',projection_prj=prj.with_suffix('.projection.prj'),relative_paths=True)
# Strip bundled empty geometry HDF only in newly created model folder; the native build reconstructs it.
old=Path(str(geo)+'.hdf')
if old.exists():old.unlink()
from shapely import contains_xy
xmin,ymin,xmax,ymax=poly.bounds
x,y=np.meshgrid(np.arange(xmin+cell/2,xmax,cell),np.arange(ymin+cell/2,ymax,cell))
keep=contains_xy(poly,x,y)
result=GeomMesh.write_computation_points(geo,np.column_stack([x[keep],y[keep]]),mesh_name=area,ras_object=project)
print('mesh seeds',result,flush=True)
if not result:raise RuntimeError(str(result))
report={'mode':mode,'native_engine':'HEC-RAS 7.0.2','cell_spacing_ft':cell,'terrain_spacing_ft':10,'rain_mm':float(depth.sum()*25.4),'rain_inches':float(depth.sum()),'rain_frames':len(depth),'rain_spatial_support':'One actual MRMS pixel, not downscaled','solver':'SWE-ELM','roughness_uniform_n':.025,'infiltration':'None; raw rainfall upper-bound sensitivity','drainage':'No explicit pipes/inlet loss','open_boundary_lines':[(n,line.length) for n,line in bc],'boundary_slope_ft_per_ft':.01,'disclaimer':'Provisional historical hybrid 2020/2025 terrain; not survey-certified or calibrated; do not compare directly to prior effective rainfall model without matching losses.'}
(dest/'run_manifest.json').write_text(json.dumps(report,indent=2))
print('native solver starting',flush=True)
# Native solver only, no desktop interaction or automated dialog actions.
result=RasCmdr.compute_plan('01',ras_object=project,num_cores=4,force_geompre=True,verify=True,dialog_watchdog=False,max_runtime=900)
print('RESULT',result,flush=True)
print('HDF',[(str(f),f.stat().st_size) for f in dest.glob('*.hdf')],flush=True)
if not result: raise RuntimeError('Native compute did not return success')




