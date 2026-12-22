"""Serve the checksum-pinned extended historical NEXRAD context (not solver forcing)."""
from pathlib import Path
from datetime import datetime,timedelta,timezone
from PIL import Image
import hashlib,json,shutil
CACHE=Path(__file__).resolve().parents[1]/'data/radar'
SPRITE_SHA='db83246f4249a6620b15c64863c4b70ea57221453f3037e2b235489ca2717d74'
META_SHA='064b101f6f34bb2ea8570148557141f6805720a1c121da784095e18999a31f77'
def prepare_radar(target,read):
    raw=(CACHE/'radar.webp').read_bytes(); m=(CACHE/'radar.json').read_bytes(); meta=json.loads(m)
    assert hashlib.sha256(raw).hexdigest()==SPRITE_SHA and hashlib.sha256(m).hexdigest()==META_SHA
    assert meta['sprite_sha256']==SPRITE_SHA and len(meta['frames'])==61
    assert Image.open(CACHE/'radar.webp').size==(3840,2880)
    for i,f in enumerate(meta['frames']):
        assert f['i']==i and f['utc']==(datetime(2025,6,26,1,tzinfo=timezone.utc)+timedelta(minutes=5*i)).strftime('%Y-%m-%dT%H:%M:%SZ')
        assert f['col']==i%8 and f['row']==i//8 and len(f['sha256'])==64
    target=Path(target);shutil.copy2(CACHE/'radar.webp',target/'radar.webp');shutil.copy2(CACHE/'radar.json',target/'radar.json')
    print('Pinned historical radar mosaic: 61 frames from 19:00 through 00:00 MDT, SHA256 verified',flush=True)
    return meta
