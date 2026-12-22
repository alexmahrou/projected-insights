from flask import Flask, jsonify, send_file, Response
import io, os, json, tempfile, urllib.request, urllib.parse, threading, gzip
from functools import lru_cache
import numpy as np
import pyarrow.parquet as pq
from pathlib import Path
import laspy

app=Flask(__name__, static_folder="static")
BASE="https://arpa-i-insights.s3.us-west-2.amazonaws.com/"
INDEX=BASE+"labels/manual-semantic/v1/index/manual-semantic-labels-index.geoparquet"
CLASSES={0:"Unclassified",10:"Rail",11:"Road",14:"Power line",17:"Bridge",64:"Traffic signal",65:"Light pole",66:"Utility box",67:"Misc. infrastructure",68:"Guardrail",69:"Other barrier",70:"Trail",71:"Sidewalk",72:"Driveway",73:"Other vehicular surface"}
LOCK=threading.Lock()
MAX_BYTES=64*1024*1024
MAX_POINTS=500000
FIXTURES=Path(__file__).parent / 'fixtures'
if os.getenv("DATABASE_URL"):
    from scripts.register_runs import main as register_runs
    register_runs()
STATIC_CATALOG=json.loads((FIXTURES/'catalog.json').read_text())
def get_file(url, dest, cap):
    target=urllib.parse.urlparse(url)
    if target.scheme!="https" or target.hostname not in ("arpa-i-insights.s3.us-west-2.amazonaws.com","arpa-i-insights.s3.amazonaws.com"):
        raise ValueError("Unapproved data host")
    with urllib.request.urlopen(url,timeout=30) as response:
        if urllib.parse.urlparse(response.geturl()).hostname not in ("arpa-i-insights.s3.us-west-2.amazonaws.com","arpa-i-insights.s3.amazonaws.com"):
            raise ValueError("Unapproved redirect")
        n=0
        while True:
            b=response.read(1024*1024)
            if not b: break
            n+=len(b)
            if n>cap: raise ValueError("Source exceeds byte limit")
            dest.write(b)
    dest.seek(0)

@lru_cache(maxsize=1)
def catalog():
    f=io.BytesIO()
    fixtures=[dict(x,fixture=True) for x in STATIC_CATALOG]
    try: get_file(INDEX,f,2*1024*1024)
    except Exception: return fixtures
    columns=["id","sortie","qc_tier","pc:count","label:point_count","label:n_classes_present","proj:epsg","https_path","source_lidar_https_path","norm:scale","norm:offset_x","norm:offset_y","norm:offset_z"]
    table=pq.read_table(f,columns=columns)
    rows=[row for row in table.to_pylist() if row['id'] not in {f['id'] for f in fixtures} and row['qc_tier']==1 and row['pc:count']<=5_000_000 and row['https_path']]
    rows.sort(key=lambda r:(r["label:n_classes_present"],r["label:point_count"]),reverse=True)
    chosen=[]
    for epsg in (6430,6626):
        chosen.extend([r for r in rows if r["proj:epsg"]==epsg][:3])
    return fixtures+chosen

def project(coords, scale, offset):
    # local coordinates in the source CRS unit (US survey feet); preserve float precision
    return np.asarray(coords,dtype=np.float64)*float(scale)+np.asarray(offset,dtype=np.float64)

@lru_cache(maxsize=2)
def tile_data(i):
    row=catalog()[i]
    if row.get('fixture'):
        return json.loads((FIXTURES/f'{i}.json').read_text()), (FIXTURES/f'{i}.bin.gz').read_bytes()
    scale=float(row["norm:scale"])
    origin=[float(row["norm:offset_"+axis]) for axis in "xyz"]
    counts=np.zeros(256,dtype=np.int64)
    samples=[]
    total=0
    rng=np.random.default_rng(20261222)
    with tempfile.TemporaryFile() as f:
        get_file(row["https_path"],f,MAX_BYTES)
        with laspy.open(f,closefd=False) as las:
            n=las.header.point_count
            if n>5_000_000 or n<1: raise ValueError("Tile exceeds point budget")
            # retain small classes and sample background, bounded proportional allocation
            p=min(1.0,MAX_POINTS/n)
            for pts in las.chunk_iterator(100_000):
                cls=np.asarray(pts.classification,dtype=np.uint8)
                counts+=np.bincount(cls,minlength=256)
                total+=len(cls)
                keep=rng.random(len(cls))<p
                # additional sample of labeled assets, with later cap
                keep|=(cls!=0)&(cls!=11)
                local=np.column_stack((np.asarray(pts.x)[keep], np.asarray(pts.y)[keep], np.asarray(pts.z)[keep]))*scale
                packed=np.column_stack((local[:,0],local[:,2],-local[:,1],cls[keep])).astype("<f4")
                samples.append(packed)
    packed=np.concatenate(samples)
    if len(packed)>MAX_POINTS:
        labeled=np.flatnonzero((packed[:,3]!=0)&(packed[:,3]!=11)); background=np.flatnonzero((packed[:,3]==0)|(packed[:,3]==11))
        if len(labeled)>=MAX_POINTS: ids=rng.choice(labeled,MAX_POINTS,replace=False)
        else: ids=np.concatenate((labeled,rng.choice(background,min(len(background),MAX_POINTS-len(labeled)),replace=False)))
        packed=packed[ids]
    meta={"id":row["id"],"sortie":row["sortie"],"epsg":row["proj:epsg"],"origin":origin,"scale":scale,"qc_tier":row["qc_tier"],
          "unit":"US survey foot","snapshot":False,"vertical_frame":"Not independently checked for this live tile","point_count":total,"display_count":len(packed),"source":row["https_path"],"raw_source":row["source_lidar_https_path"],
          "counts":{str(c):int(n) for c,n in enumerate(counts) if n},"classes":CLASSES,
          "bounds":[packed[:,:3].min(axis=0).tolist(),packed[:,:3].max(axis=0).tolist()]}
    return meta,gzip.compress(packed.tobytes(),compresslevel=4)

@app.get("/")
def index(): return app.send_static_file("index.html")
@app.get("/healthz")
def health(): return {"ok":True}
@app.get("/api/catalog")
def api_catalog():
    try:
        with LOCK: rows=catalog()
        return jsonify([{"i":i,"id":r["id"],"sortie":r["sortie"],"epsg":r["proj:epsg"],"points":r["pc:count"],"labels":r["label:n_classes_present"],"snapshot":bool(r.get('fixture')),"mode":r.get("mode","semantic"),"title":r.get("title")} for i,r in enumerate(rows)])
    except Exception:
        app.logger.exception("Source catalog unavailable")
        return jsonify(error="Public INSIGHTS catalog unavailable; retry later."),503
@app.get("/api/tile/<int:i>")
def api_tile(i):
    try:
        with LOCK:
            if i>=len(catalog()): return jsonify(error="Unknown tile"),404
            meta,_=tile_data(i)
        return jsonify(meta)
    except Exception:
        app.logger.exception("Tile could not be decoded")
        return jsonify(error="Public LiDAR tile could not be decoded; retry later."),503
@app.get("/api/tile/<int:i>/points")
def api_points(i):
    try:
        with LOCK:
            if i>=len(catalog()): return jsonify(error="Unknown tile"),404
            _,data=tile_data(i)
        return Response(data, headers={"Content-Type":"application/octet-stream","Content-Encoding":"gzip","Cache-Control":"public, max-age=1800"})
    except Exception:
        app.logger.exception("Tile could not be decoded")
        return jsonify(error="Point cloud unavailable"),503
@app.get("/methods")
def methods():
    return app.send_static_file("methods.html")
@app.get("/api/weather/skyline-info")
def weather_skyline_info():
    path=FIXTURES/"skyline.json"
    if not path.exists(): return jsonify(available=False)
    return send_file(path,mimetype="application/json")
@app.get("/api/weather/skyline")
def weather_skyline():
    path=FIXTURES/"skyline.webp"
    if not path.exists(): return jsonify(error="Skyline excerpt unavailable"),404
    return send_file(path,mimetype="image/webp")

@app.get("/api/weather/radar-info")
def weather_radar_info():
    path=FIXTURES/"radar.json"
    if not path.exists(): return jsonify(available=False)
    return send_file(path,mimetype="application/json")
@app.get("/api/weather/radar")
def weather_radar():
    path=FIXTURES/"radar.webp"
    if not path.exists() or not (FIXTURES/"radar.json").exists(): return jsonify(error="Radar archive unavailable"),404
    return send_file(path,mimetype="image/webp")

@app.get("/api/weather/ortho")
def weather_ortho():
    path=FIXTURES/"weather-ortho.jpg"
    if not path.exists(): return jsonify(error="Orthophoto unavailable"),404
    return send_file(path,mimetype="image/jpeg")
@app.get("/api/weather/regional-ortho")
def weather_regional_ortho():
    path=FIXTURES/"weather-regional-ortho.jpg"
    if not path.exists(): return jsonify(error="Regional orthophoto unavailable"),404
    return send_file(path,mimetype="image/jpeg")
@app.get("/api/weather/regional-ortho-info")
def weather_regional_ortho_info():
    path=FIXTURES/"weather-regional-ortho.json"
    if not path.exists(): return jsonify(available=False)
    return send_file(path,mimetype="application/json")
@app.get("/api/weather/context")
def weather_context():
    path=FIXTURES/"weather-context.json"
    if not path.exists(): return jsonify(available=False),200
    return send_file(path,mimetype="application/json")
@app.get("/api/weather/rwis")
def weather_rwis():
    return send_file(Path(__file__).parent/"data"/"rwis.json",mimetype="application/json")
@app.get("/api/weather/ortho-info")
def weather_ortho_info():
    return send_file(FIXTURES/"weather-ortho.json",mimetype="application/json")
@app.get("/api/weather/grid")
def weather_grid():
    return send_file(FIXTURES/'weather-grid.json',mimetype='application/json')
@app.get("/api/weather/rain")
def weather_rain():
    return send_file(FIXTURES/'weather-rain.json',mimetype='application/json')
@app.get("/api/weather/run/<scenario>")
def weather_run(scenario):
    if scenario not in ('blocked','limited','open'):
        return jsonify(error="Unknown scenario"),404
    path=FIXTURES/f'weather-{scenario}.json'
    if not path.exists():return jsonify(error="Replay not ready"),503
    snapshot=json.loads(path.read_text())
    uri=os.getenv("DATABASE_URL")
    if uri:
        try:
            import psycopg
            with psycopg.connect(uri,connect_timeout=3) as conn:
                with conn.cursor() as c:
                    c.execute("""
                    SELECT payload FROM weather_runs WHERE scenario=%s AND payload->>'solver_version'=%s
                      AND payload->>'grid_sha256'=%s AND payload->>'rain_sha256'=%s
                    ORDER BY (payload->>'runner'='Render Workflows') DESC, created_at DESC LIMIT 1
                    """,(scenario,snapshot["solver_version"],snapshot["grid_sha256"],snapshot["rain_sha256"]))
                    row=c.fetchone()
                    if row:
                        result=row[0]
                        # Preserve independent build timestep check for the same solver and input hashes.
                        if snapshot.get('convergence') and not result.get('convergence'):
                            result['convergence']=snapshot['convergence']
                            result['convergence']['source']='Identical-input build refinement test'
                        return jsonify(result)
        except Exception: app.logger.warning('Run registry not available; using build-generated snapshot')
    snapshot['runner']='Render build snapshot'
    return jsonify(snapshot)
@app.get("/api/weather/decision")
def weather_decision():
    """Read-only screening from compatible persisted runs; does not launch jobs."""
    import hashlib
    from scripts.decision import decision, ORDER
    try:
        grid_path=FIXTURES/"weather-grid.npz"
        grid=json.loads((FIXTURES/"weather-grid.json").read_text())
        grid_hash=hashlib.sha256(grid_path.read_bytes()).hexdigest()
        runs={}
        for scenario in ORDER:
            response=weather_run(scenario)
            if not hasattr(response,"get_json"): raise ValueError("Scenario unavailable")
            runs[scenario]=response.get_json()
        with np.load(grid_path) as arrays:
            output=decision(grid,runs,arrays,grid_hash)
        return jsonify(output)
    except Exception:
        app.logger.exception("Inspection screening unavailable")
        return jsonify(error="Comparable replay data unavailable; no inspection shortlist generated."),503

@app.get("/api/weather/runs")
def weather_runs():
    out=[]
    uri=os.getenv("DATABASE_URL")
    if uri:
        try:
            import psycopg
            with psycopg.connect(uri,connect_timeout=3) as conn:
                with conn.cursor() as c:
                    c.execute("SELECT run_key,scenario,created_at,payload->>'max_road_depth_ft',payload->>'runner' FROM weather_runs ORDER BY created_at DESC LIMIT 30")
                    out=[dict(id=r[0],scenario=r[1],created_at=r[2].isoformat(),max_road_depth_ft=r[3],runner=r[4]) for r in c.fetchall()]
        except Exception: app.logger.warning('Run registry not available')
    return jsonify(out)
from scripts.benchmark_api import register_benchmark_routes
register_benchmark_routes(app)
if __name__=="__main__":
    app.run(host="127.0.0.1",port=int(os.getenv("PORT","10000")),debug=False)




