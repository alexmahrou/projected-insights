from pathlib import Path
import shutil,json,hashlib,sys
from ras_commander import RasPrj,RasPreprocess,RasTcu,init_ras_project
root=Path(__file__).resolve().parent;exe=Path(r"C:\Program Files (x86)\HEC\HEC-RAS\7.0.2\Ras.exe")
assert RasTcu.status(ras_version=exe).accepted
for mode in ['native','candidate']:
 name=f'Pecos_{mode}_padded_rect_20ft'; orig=root/'runs'/name; dest=root/'linux_precomputed'/name
 shutil.copytree(orig,dest,dirs_exist_ok=False,ignore=shutil.ignore_patterns('*.bak*','*.lock','*.claim','*.orig','derived_depth_10ft.npz'))
 project=RasPrj();init_ras_project(dest/(name+'.prj'),exe,ras_object=project,hide_intro=True)
 res=RasPreprocess.preprocess_plan('01',ras_object=project,max_wait=120,require_linux_solver_ready=True,require_pre_solve=True,dialog_watchdog=False)
 print(mode,res,flush=True)
 if not res: print('PRECOMPILE FAILURE',mode,flush=True); continue
 assets=[]
 for f in [dest/(name+'.p01.tmp.hdf'),dest/(name+'.b01'),dest/(name+'.x01')]:
  assert f.is_file() and f.stat().st_size>0
  assets.append({'name':f.name,'size':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()})
 (dest/'linux_input_manifest.json').write_text(json.dumps({'engine_version':'7.0.2','source':'Native Windows HEC-RAS precompute; Linux run not yet executed','files':assets},indent=2))
 print('CLOUD HANDOFF',assets,flush=True)

