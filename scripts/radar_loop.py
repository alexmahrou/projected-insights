"""Fixed-time IEM/NWS regional radar context; never changes solver forcing."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from PIL import Image
import hashlib, io, json, shutil
from pathlib import Path

ENDPOINT="https://mesonet.agron.iastate.edu/cgi-bin/wms/nexrad/n0q-t.cgi"
BBOX=[-105.65,39.40,-104.35,40.15]
WIDTH,HEIGHT=480,360
COLS=ROWS=5
HASHES=[
  "341ee6f18dd362b4278c5e77cc858c693ac510cb6a265cc81109ed16bc54d04a",
  "430796a392a5f6735c2b8c578db89dc8dfb35f90783554d741e0c444f7d5146f",
  "72363e6459ac21591e32c8cff2e567ce71bbd3c34ab97bf6264b82719d6f2bfe",
  "fe1b7d81fb1a06f1993610912bb111b2fad216df8aebac667a4e001fd68681de",
  "f71f2891cf5bbc185fef81cc198b67847e2cba7a584ffec521f9c3ad9ebc6f00",
  "739b74cc6ca61f426aa647a3530d7e488ec5d523c2468d7cbf40c6b3574efe3e",
  "ce2f59a9b53ea62d2fa3ad2a57fc7312961585f8ac0588f7dbae03cd02b4bcd8",
  "b291fb38683d439b3407439d80c17791733c8b9bfe786ce23940f7cc95740457",
  "b3262a2bfd9e73d3baae0c92505b16a655022a0cc385cf12cb60a4d9fb917d99",
  "a4b51b2b8ad28fb5baaa78a30da0627c4f46df61e214eb229c747670c4095639",
  "b2018be104b5a6b5f07d6832c064e228b15dffa7bc15949c1e9985a3f68d4f5d",
  "99db402cf76e932df1c42ad762d09f14f94c2b41b4b56e2f0f135f0327646d11",
  "7297f55f2d4f87f10eb04db678f7d5f5017743f59c8871190018483a8ecf7b52",
  "295b6454b3176a03d18dd9fc1f940020605ad721145e405f338bb4dad58591c5",
  "8818ab83d984d0b7b3d280f6b1fe3d057c65da8b1c68fa1d67cdf68f5c46f1ad",
  "42cd51640f490a04131d4af3f6f940fd4a5e68021d9dcdfc19b22f26d57d6a17",
  "fda63de8b8464b669608195f99644260d9bf7d83d1d786241d6d84b15b18e131",
  "9872b0d06e02ebfa3cf94f817f29ed73845d20aa6816d055a1a078cd776adca5",
  "d49740edb39dd279094f21753e1b6076325cf9f20f8480bc8eece635d2a371b7",
  "48286ec001005f09e085a67bd216ea6dda808afb1b47175dc73fbaef5f6d3a0b",
  "b7e6c44a81acb38d341840e2a1130675e963fa62b583334d04a65041664512b3",
  "c808271b5a2b18aabee161026a39375ccb5be4af4c15c6be755eb49065100239",
  "98a0eef9eb85c1be02f8f7d19afed56b5b30da6febc451a8b79a76a0cd7aaecf",
  "83496815d2d1dc3579117a333ce17d9016de1ccc2388a579929550fd0d42c056",
  "023ecd49c35c9c784a8ec6564b360203eff234a7e8c093a5eb0287c18f4803c1"
]

def source_frame(i):
    t=datetime(2025,6,26,1,tzinfo=timezone.utc)+timedelta(minutes=5*i)
    utc=t.strftime('%Y-%m-%dT%H:%M:%SZ')
    params=dict(SERVICE='WMS',VERSION='1.1.1',REQUEST='GetMap',LAYERS='nexrad-n0q-wmst',STYLES='',SRS='EPSG:4326',BBOX='-105.65,39.40,-104.35,40.15',WIDTH=WIDTH,HEIGHT=HEIGHT,FORMAT='image/png',TRANSPARENT='TRUE',TIME=utc)
    return dict(i=i,utc=utc,sha256=HASHES[i],url=ENDPOINT+'?'+urlencode(params),col=i%COLS,row=i//COLS)

def prepare_radar(target,read):
    target=Path(target)
    cached=Path(__file__).resolve().parents[1]/"data"/"radar"
    expected="a7c2c8cb347d4c9a5bbee35cc5dd241bdf38917037051f2e0e8c3f0e36c5badc"
    if (cached/"radar.webp").exists() and (cached/"radar.json").exists():
        raw=(cached/"radar.webp").read_bytes(); meta=json.loads((cached/"radar.json").read_text())
        if hashlib.sha256(raw).hexdigest()!=expected or meta.get("sprite_sha256")!=expected or meta.get("frames")!=[source_frame(i) for i in range(len(HASHES))]:
            raise ValueError("Pinned radar cache integrity failure")
        (target/"radar.webp").write_bytes(raw); shutil.copyfile(cached/"radar.json",target/"radar.json")
        print("Pinned historical radar mosaic: 25 frames, SHA256 verified",flush=True); return
    def fetch(i):
        f=source_frame(i)
        raw=read(f['url'],1_000_000)
        if hashlib.sha256(raw).hexdigest()!=f['sha256']:
            raise ValueError(f"Archived radar source changed: {f['utc']}")
        with Image.open(io.BytesIO(raw)) as im:
            if im.size!=(WIDTH,HEIGHT): raise ValueError('Unexpected radar image dimensions')
            return f,im.convert('RGBA')
    sheet=Image.new('RGBA',(WIDTH*COLS,HEIGHT*ROWS))
    frames=[]
    # Bounded, one build-time download per historical observation; no user traffic to IEM.
    with ThreadPoolExecutor(max_workers=4) as executor:
        for f,im in executor.map(fetch,range(len(HASHES))):
            sheet.paste(im,(f['col']*WIDTH,f['row']*HEIGHT))
            frames.append(f)
    dest=target/'radar.webp'
    sheet.save(dest,format='WEBP',lossless=True,method=4)
    meta=dict(available=True,product='IEM NWS NEXRAD N0Q mosaic base reflectivity',source=ENDPOINT,
              documentation='https://mesonet.agron.iastate.edu/docs/nexrad_composites/',
              crs='EPSG:4326',bbox=BBOX,frame_width=WIDTH,frame_height=HEIGHT,columns=COLS,rows=ROWS,
              frames=frames,cadence_minutes=5,sprite_sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),
              sync='Latest mosaic timestamp not after model time; no temporal interpolation. Composite input scans may be older than the mosaic timestamp.',
              marker={'longitude':-105.01,'latitude':39.78,'description':'Approximate NWS local storm report position; not surveyed flood limits'},
              limitations='Reflectivity (dBZ), not rainfall rate or flood depth. Contextual NEXRAD mosaic, separate from MRMS numerical rainfall forcing; it is not independent radar validation of MRMS.')
    (target/'radar.json').write_text(json.dumps(meta,separators=(',',':')))
    print('Radar mosaic context:',len(frames),'frames',dest.stat().st_size,flush=True)
