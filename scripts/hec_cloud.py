"""Run the unchanged, qualified 7.0.2 Linux compute executable on an isolated task."""
from pathlib import Path
import gzip,hashlib,json,os,shutil,subprocess,tempfile,time,zipfile,stat
import numpy as np
from scripts.benchmark_api import MANIFEST,load_benchmark
def run_verified_hec():
 import h5py,psycopg
 uri=os.environ['DATABASE_URL']; started=time.monotonic()
 with tempfile.TemporaryDirectory(prefix='pecos-hec-') as tmp:
  root=Path(tmp);archive=root/'runtime.zip'
  with psycopg.connect(uri,connect_timeout=8) as conn,conn.cursor() as c,archive.open('wb') as f:
   overall=hashlib.sha256()
   for i,rec in enumerate(MANIFEST['chunks']):
    c.execute("SELECT payload FROM hec_runtime_chunks WHERE artifact_sha=%s AND idx=%s",(MANIFEST['archive_sha256'],i))
    row=c.fetchone()
    if not row:raise RuntimeError(f'Missing validated chunk {i}')
    b=bytes(row[0])
    if len(b)!=rec['size'] or hashlib.sha256(b).hexdigest()!=rec['sha256']:raise RuntimeError('Runtime chunk integrity failure')
    overall.update(b);f.write(b)
   if overall.hexdigest()!=MANIFEST['archive_sha256']:raise RuntimeError('Runtime archive integrity failure')
  with zipfile.ZipFile(archive) as z:
   total=0
   for info in z.infolist():
    name=info.filename; p=Path(name)
    if p.is_absolute() or '..' in p.parts or not (name.startswith(('engine/','case/')) or name=='NOTICE.txt') or stat.S_ISLNK(info.external_attr>>16):raise RuntimeError('Unsafe archive entry')
    total+=info.file_size
    if total>1_000_000_000:raise RuntimeError('Runtime expanded size cap')
   z.extractall(root)
  engine=root/'engine'; case=root/'case'; name=MANIFEST['case']; executable=engine/'RasUnsteady'; executable.chmod(0o755)
  env=dict(os.environ,OMP_NUM_THREADS='4',LD_LIBRARY_PATH=':'.join(str(engine/'libs'/p) for p in ('','mkl','rhel_8')))
  log=root/'compute.log'
  with log.open('wb') as out:
   t=time.monotonic();p=subprocess.run([str(executable),name+'.p01.tmp.hdf','x01'],cwd=case,env=env,stdout=out,stderr=subprocess.STDOUT,timeout=150);seconds=time.monotonic()-t
  msg=log.read_text(errors='replace')
  if p.returncode!=0 or 'Finished Unsteady Flow Simulation' not in msg:raise RuntimeError('HEC-RAS failed: '+msg[-1000:])
  f=case/(name+'.p01.tmp.hdf');base='Results/Unsteady/Output/Output Blocks/Base Output/Unsteady Time Series/2D Flow Areas/Pecos'
  with h5py.File(f) as h:
   real=h['Geometry/2D Flow Areas/Pecos/Cells Surface Area'][:]>0
   w=np.ascontiguousarray(h[base+'/Water Surface'][:,real],dtype='<f4')
   rain=np.ascontiguousarray(h[base+'/Cell Cumulative Precipitation Depth'][:,real],dtype='<f4')
   if list(w.shape)!=MANIFEST['expected_shape'] or not np.isfinite(w).all():raise RuntimeError('Unexpected solver output shape')
   wh=hashlib.sha256(w.tobytes()).hexdigest();rh=hashlib.sha256(rain.tobytes()).hexdigest()
   if wh!=MANIFEST['expected_wse_sha256'] or rh!=MANIFEST['expected_rain_sha256']:raise RuntimeError('Linux run completed but did not match reference arrays bit-for-bit: '+wh+' '+rh)
  result=load_benchmark('hec-native-open');result['runner']='Render Workflows · verified native HEC-RAS Linux';result['seconds']=round(seconds,2)
  result['hec_cloud_verified']=True;result['runtime_sha256']=MANIFEST['archive_sha256']
  result['extra']['render_validation']={'wse_sha256':wh,'rain_sha256':rh,'shape':list(w.shape),'bit_exact_reference':True,'source':'Native Render Linux HEC-RAS output verified against qualified Windows and WSL arrays','hdf_sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'compute_log_tail':msg[-1500:]}
  key=hashlib.sha256((MANIFEST['archive_sha256']+wh).encode()).hexdigest()
  with psycopg.connect(uri,connect_timeout=8) as conn, conn.cursor() as c:
   c.execute('CREATE TABLE IF NOT EXISTS weather_runs (run_key TEXT PRIMARY KEY, scenario TEXT NOT NULL, created_at TIMESTAMPTZ DEFAULT now(), payload JSONB NOT NULL)')
   c.execute('INSERT INTO weather_runs(run_key,scenario,payload) VALUES (%s,%s,%s::jsonb) ON CONFLICT(run_key) DO UPDATE SET payload=excluded.payload,created_at=now()',(key,'hec-native-open',json.dumps(result)))
  return {'scenario':'hec-native-open','verified':True,'frames':int(w.shape[0]),'cells':int(w.shape[1]),'wse_sha256':wh,'rain_sha256':rh,'compute_seconds':round(seconds,2),'task_seconds':round(time.monotonic()-started,2),'persisted':True}

