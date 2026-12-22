from pathlib import Path
import json, urllib.request, hashlib, concurrent.futures, io
import numpy as np, laspy
root=Path(__file__).resolve().parents[1]; dest=root/'bridge-corrected'/'sources';dest.mkdir(parents=True,exist_ok=True)
rows=json.loads((root/'package/audit/insights_sources.json').read_text())
def get(row):
 p=dest/(row['id']+'.npz'); raw=urllib.request.urlopen(row['source'],timeout=90).read(); assert hashlib.sha256(raw).hexdigest()==row['sha256']; d=laspy.read(io.BytesIO(raw)); c=np.asarray(d.classification); assert len(c)==row['count']; sel=np.isin(c,[2,11,64,65]); np.savez_compressed(p,ground=np.column_stack([np.asarray(d.x)[sel],np.asarray(d.y)[sel],np.asarray(d.z)[sel],c[sel]])); print(row['id'],len(c),len(raw),flush=True)
with concurrent.futures.ThreadPoolExecutor(4) as p:list(p.map(get,rows))
