"""Render Workflows: bounded scenario fan-out, durable result registry."""
import asyncio,json,os,hashlib,logging
from pathlib import Path
from render import Workflows,TaskContext,Retry
from scripts.weather import replay,SCENARIOS,ROOT
app=Workflows(default_timeout=240,default_plan='flex',default_retry=Retry(max_retries=0,wait_duration_ms=1000))
log=logging.getLogger(__name__)
FIX=ROOT/'fixtures'
def record(name,result):
 uri=os.environ.get('DATABASE_URL')
 if not uri:return False
 import psycopg
 with psycopg.connect(uri,connect_timeout=8) as conn:
  with conn.cursor() as c:
   c.execute('CREATE TABLE IF NOT EXISTS weather_runs (run_key TEXT PRIMARY KEY, scenario TEXT NOT NULL, created_at TIMESTAMPTZ DEFAULT now(), payload JSONB NOT NULL)')
   key=hashlib.sha256((os.environ.get('RENDER_GIT_COMMIT','unknown')+name+json.dumps(result['stats'])).encode()).hexdigest()
   c.execute('INSERT INTO weather_runs(run_key,scenario,payload) VALUES (%s,%s,%s::jsonb) ON CONFLICT(run_key) DO NOTHING',(key,name,json.dumps(result)))
 return True
@app.task
def simulate(ctx:TaskContext,scenario:str)->dict:
 if scenario not in SCENARIOS:raise ValueError('Unknown scenario')
 rain=json.loads((ROOT/'data/rain.json').read_text());result=replay(FIX,rain,scenario)
 result['runner']='Render Workflows';result['commit']=os.environ.get('RENDER_GIT_COMMIT','unknown')
 stored=record(scenario,result)
 log.warning('scenario=%s max_road_depth_ft=%s elapsed=%s mass_balance=%s persisted=%s',scenario,result['max_road_depth_ft'],result['seconds'],result['mass_balance_residual_ft3'],stored)
 # Return bounded durable summary; frames persist in Postgres.
 return {'scenario':scenario,'max_road_depth_ft':result['max_road_depth_ft'],'seconds':result['seconds'],'mass_balance_residual_ft3':result['mass_balance_residual_ft3'],'persisted':stored,'frames':len(result['stats'])}
@app.task
async def replay_event(ctx:TaskContext)->list:
 return await asyncio.gather(*(ctx.run(simulate,name) for name in SCENARIOS))
@app.task(plan='4c-8g',timeout_seconds=240)
def run_hecras(ctx:TaskContext)->dict:
 from scripts.hec_cloud import run_verified_hec
 return run_verified_hec()
if __name__=='__main__':app.start()


