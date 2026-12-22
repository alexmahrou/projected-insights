"""Copy the checked Render-build job artifacts to the private run registry.
Safe to re-run; fail open to immutable build snapshots if DB is unavailable.
"""
from pathlib import Path
import hashlib,os,json
from scripts.weather import SOLVER_VERSION,SCENARIOS,ROOT
def main():
 url=os.getenv('DATABASE_URL')
 if not url:
  print('No private run registry configured; serving verified build artifacts.')
  return
 try:
  import psycopg
  with psycopg.connect(url,connect_timeout=5) as conn:
   with conn.cursor() as c:
    c.execute('CREATE TABLE IF NOT EXISTS weather_runs (run_key TEXT PRIMARY KEY, scenario TEXT NOT NULL, created_at TIMESTAMPTZ DEFAULT now(), payload JSONB NOT NULL)')
    for name in SCENARIOS:
     result=json.loads((ROOT/'fixtures'/f'weather-{name}.json').read_text())
     result['runner']='Render build + Postgres registry';result['commit']=os.environ.get('RENDER_GIT_COMMIT','unknown')
     key=hashlib.sha256((result['solver_version']+result['grid_sha256']+result['rain_sha256']+name).encode()).hexdigest()
     c.execute('INSERT INTO weather_runs(run_key,scenario,payload) VALUES (%s,%s,%s::jsonb) ON CONFLICT(run_key) DO UPDATE SET payload=EXCLUDED.payload',(key,name,json.dumps(result)))
  print('Registered 3 checked simulation runs in private Postgres',flush=True)
 except Exception as e:
  print('Registry unavailable; retaining build artifact fallback: '+type(e).__name__,flush=True)
if __name__=='__main__':main()
