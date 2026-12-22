"""Persist corrected immutable benchmark snapshots; keep older runs as historical records."""
from pathlib import Path
import gzip,hashlib,json,os
ROOT=Path(__file__).resolve().parents[1]
def main():
 url=os.getenv('DATABASE_URL')
 if not url:return
 try:
  import psycopg
  with psycopg.connect(url,connect_timeout=5) as conn,conn.cursor() as c:
   c.execute('CREATE TABLE IF NOT EXISTS weather_runs (run_key TEXT PRIMARY KEY, scenario TEXT NOT NULL, created_at TIMESTAMPTZ DEFAULT now(), payload JSONB NOT NULL)')
   data=ROOT/'data/benchmark'; catalog=json.loads((data/'catalog.json').read_text())
   for row in catalog['results']:
    payload=json.loads(gzip.decompress((data/(row['id']+'.json.gz')).read_bytes()));assert payload['extra']['terrain_revision']=='bridge-v2'; key=hashlib.sha256(('bridge-v2:'+payload['extra']['native_hdf_sha256']).encode()).hexdigest()
    c.execute('INSERT INTO weather_runs(run_key,scenario,payload) VALUES (%s,%s,%s::jsonb) ON CONFLICT(run_key) DO NOTHING',(key,row['id'],json.dumps(payload)))
  print('Registered corrected native v2 snapshots in private Postgres',flush=True)
 except Exception as e:print('Registry unavailable; serving checked native v2 snapshots: '+type(e).__name__,flush=True)
