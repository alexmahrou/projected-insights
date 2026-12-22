"""Read-only validated solver replay API plus one-time content-addressed private runtime staging."""
from pathlib import Path
import gzip,hashlib,hmac,json,os
from flask import jsonify,request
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
 @app.post('/api/internal/verified-runtime/<int:index>')
 def stage_runtime(index):
  # Only an exact predeclared artifact may be stored. Hash is public, random 384-bit token isn't.
  auth=request.headers.get('Authorization','')
  if len(auth)>200 or not auth.startswith('Bearer ') or not hmac.compare_digest(hashlib.sha256(auth[7:].encode()).hexdigest(),MANIFEST['token_sha256']):return jsonify(error='Not found'),404
  if index<0 or index>=len(MANIFEST['chunks']):return jsonify(error='Invalid index'),400
  rec=MANIFEST['chunks'][index]
  if request.content_length!=rec['size']:return jsonify(error='Invalid size'),400
  data=request.get_data(cache=False)
  if len(data)!=rec['size'] or hashlib.sha256(data).hexdigest()!=rec['sha256']:return jsonify(error='Digest mismatch'),400
  uri=os.getenv('DATABASE_URL')
  if not uri:return jsonify(error='Private store unavailable'),503
  try:
   import psycopg
   with psycopg.connect(uri,connect_timeout=8) as conn,conn.cursor() as c:
    c.execute("CREATE TABLE IF NOT EXISTS hec_runtime_chunks (artifact_sha TEXT NOT NULL, idx INTEGER NOT NULL, payload BYTEA NOT NULL, PRIMARY KEY (artifact_sha,idx))")
    c.execute("SELECT pg_database_size(current_database())")
    if int(c.fetchone()[0])+MANIFEST['bytes']>850_000_000:return jsonify(error='Private staging capacity guard'),507
    c.execute("INSERT INTO hec_runtime_chunks(artifact_sha,idx,payload) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",(MANIFEST['archive_sha256'],index,data))
    c.execute("SELECT count(*) FROM hec_runtime_chunks WHERE artifact_sha=%s",(MANIFEST['archive_sha256'],))
    count=c.fetchone()[0]
   return jsonify(accepted=True,index=index,received=count,total=len(MANIFEST['chunks']))
  except Exception:app.logger.exception('Private verified artifact staging failed');return jsonify(error='Artifact staging unavailable'),503

