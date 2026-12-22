"""Read-only validated solver replay API."""
from pathlib import Path
import gzip,json,os
from flask import jsonify
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data'/'benchmark'
CATALOG=json.loads((DATA/'catalog.json').read_text())
MANIFEST=json.loads((DATA/'runtime_manifest.json').read_text())
IDS={x['id'] for x in CATALOG['results']}
def load_benchmark(key):
 if key not in IDS:raise KeyError(key)
 with gzip.open(DATA/(key+'.json.gz'),'rt') as f:return json.load(f)
def register_benchmark_routes(app):
 @app.get('/api/weather/benchmark/catalog')
 def benchmark_catalog(): return jsonify(CATALOG)
 @app.get('/api/weather/benchmark/run/<key>')
 def benchmark_run(key):
  if key not in IDS:return jsonify(error='Unknown benchmark'),404
  snapshot=load_benchmark(key);uri=os.getenv('DATABASE_URL')
  if key=='hec-native-open' and uri:
   try:
    import psycopg
    with psycopg.connect(uri,connect_timeout=3) as conn,conn.cursor() as c:
     c.execute("SELECT payload FROM weather_runs WHERE scenario=%s AND payload->>'hec_cloud_verified'='true' AND payload->>'runtime_sha256'=%s ORDER BY created_at DESC LIMIT 1",(key,MANIFEST['archive_sha256']))
     row=c.fetchone()
     if row:return jsonify(row[0])
   except Exception:app.logger.warning('Verified Linux replay not available; using qualified native snapshot')
  return jsonify(snapshot)
