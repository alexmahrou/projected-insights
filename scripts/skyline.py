"""Build a small, timestamp-indexed research excerpt of the CDPHE public camera archive.
No full original video is stored in the deploy artifact or Git repository.
"""
from pathlib import Path
from datetime import datetime,timedelta,timezone
import hashlib, io, json, shutil, subprocess, tempfile, zipfile
from PIL import Image

ARCHIVE='https://www.colorado.gov/airquality/timelapse/tl_20250625.zip'
PAGE='https://www.colorado.gov/airquality/live_image_tl.aspx'
ZIP_SHA='b8be244ce9ea61ab378b9d3605f011724fc8eb1d254173a0e86a4757b098722c'
AVI_SHA='3f9c8a836651e83f9b1642745ae3e664fe2b211acb1a0eab94d4d5e63fa4729b'
FIRST,LAST=434,541
W,H=400,301
COLS,ROWS=10,11
def prepare_skyline(target,read):
    # The archived AVI contains 542 frames. Read only the pinned original,
    # preserving both original timestamp overlays. The large hour label
    # trails at hour boundaries; the lower camera clock is authoritative.
    raw=read(ARCHIVE,12*1024*1024)
    if hashlib.sha256(raw).hexdigest()!=ZIP_SHA: raise ValueError('Camera source changed; reverify before use')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        a=archive.getinfo('tl_current.avi')
        if a.file_size>12*1024*1024: raise ValueError('Video exceeds bound')
        avi=archive.read(a)
    if hashlib.sha256(avi).hexdigest()!=AVI_SHA: raise ValueError('Camera AVI hash mismatch')
    exe=shutil.which('ffmpeg')
    if not exe:
        import imageio_ffmpeg
        exe=imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.TemporaryDirectory() as d:
        src=Path(d)/'source.avi';src.write_bytes(avi)
        frames=subprocess.check_output([exe,'-v','error','-i',str(src),'-vf',f"select=between(n\\,{FIRST}\\,{LAST})",'-fps_mode','vfr','-pix_fmt','rgb24','-f','rawvideo','pipe:1'],timeout=30)
    n=LAST-FIRST+1
    if len(frames)!=n*W*H*3: raise ValueError('Unexpected camera frame count or raster size')
    sheet=Image.new('RGB',(W*COLS,H*ROWS),'#0b171b')
    start=datetime(2025,6,26,1,2,tzinfo=timezone.utc)
    index=[]
    for i in range(n):
        tile=Image.frombytes('RGB',(W,H),frames[i*W*H*3:(i+1)*W*H*3])
        sheet.paste(tile,((i%COLS)*W,(i//COLS)*H))
        t=start+timedelta(minutes=i*2)
        index.append({'source_frame':FIRST+i,'model_utc':t.isoformat().replace('+00:00','Z'),
                      'camera_mdt_minute':(t-timedelta(hours=6)).strftime('%H:%M'),'col':i%COLS,'row':i//COLS})
    dest=target/'skyline.webp';sheet.save(dest,format='WEBP',quality=87,method=5)
    meta={'available':True,'source':'Colorado Department of Public Health & Environment · Air Pollution Control Division · Denver visibility camera',
          'archive':ARCHIVE,'archive_index':PAGE,'sop':'https://www.colorado.gov/airquality/aqidev/tech_doc_repository.aspx?action=open&file=AppGM9_SOP_OperationVisibilityCamera.pdf#page=9',
          'zip_sha256':ZIP_SHA,'avi_sha256':AVI_SHA,'sprite_sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),
          'date_mdt':'2025-06-25','frame_width':W,'frame_height':H,'columns':COLS,'rows':ROWS,'frames':index,
          'timing':'Bottom-right CDPHE camera clock, minute verified across 61 frames; captures approximately 32–36 seconds after model minute. Archive top-left hourly label may lag near hour transitions. Nearest same-minute sample; no image interpolation. No recording after 22:36 MDT in this archive.',
          'limitations':'Downtown skyline, not Pecos roadway. Not a flood depth or lane closure observation. Publicly downloadable research context excerpt, credited to CDPHE; no claim of a public-domain or redistribution license.'}
    (target/'skyline.json').write_text(json.dumps(meta,separators=(',',':')))
    print('Skyline camera excerpt',n,'frames',dest.stat().st_size,'bytes',flush=True)
    return meta
