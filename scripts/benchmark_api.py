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
  return jsonify(load_benchmark(key))
