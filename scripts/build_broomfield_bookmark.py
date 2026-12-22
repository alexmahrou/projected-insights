from pathlib import Path
import argparse
from datetime import datetime
import re, json, html
import pyarrow.parquet as pq
import shapely, pyproj
from shapely.geometry import Point
from shapely.ops import transform
parser=argparse.ArgumentParser(description='Rebuild Broomfield evidence bookmark from public source files')
parser.add_argument('--inputs',type=Path,required=True,help='Directory containing GIS surface geoparquet as surface, MHFD history as mhfd-1203-extended.html')
parser.add_argument('--output',type=Path,default=Path('static'))
args=parser.parse_args()
root=args.inputs
out=args.output
rows=pq.read_table(root/'surface',columns=['id','datetime','pc:count','geometry']).to_pylist()
geoms=shapely.from_wkb([r['geometry'] for r in rows])
tree=shapely.STRtree(geoms)
forward=pyproj.Transformer.from_crs(4326,26913,always_xy=True).transform
inverse=pyproj.Transformer.from_crs(26913,4326,always_xy=True).transform
lon,lat=-105.071901970111,39.932721001065
center=transform(forward,Point(lon,lat))
gauge=transform(forward,Point(-105.064,39.928))
aoi=center.buffer(1000)
inner=center.buffer(250)
ids=tree.query(transform(inverse,aoi),predicate='intersects')
polys=[(rows[i],transform(forward,geoms[i])) for i in ids]
core=[(r,p) for r,p in polys if p.intersects(inner)]
assert len(core)==18 and len(polys)==188
assert all('2025-06-13' in str(r['datetime']) for r,p in polys)
coverage=shapely.union_all([p.intersection(aoi) for r,p in polys]).area/aoi.area
assert coverage>.999
def xy(p): return 320+(p[0]-center.x)*.25,320-(p[1]-center.y)*.25
def path(p):
    return ' '.join(f'{x:.2f},{y:.2f}' for x,y in map(xy,p.exterior.coords))
tile_svg=[]
for r,p in polys:
    p=p.intersection(aoi)
    for part in ([p] if p.geom_type=='Polygon' else getattr(p,'geoms',[])):
        if part.geom_type!='Polygon': continue
        near=r['id'] in {x['id'] for x,z in core}
        tile_svg.append(f'<polygon points="{path(part)}" fill="{"#246d61" if near else "#203f3b"}" stroke="#609b8b" stroke-width=".65"><title>{html.escape(r["id"])} · {r["pc:count"]:,} full-tile points</title></polygon>')
gx,gy=xy((gauge.x,gauge.y))
dist=center.distance(gauge)
map_svg=f'<svg viewBox="0 0 640 660" role="img" aria-label="North-up geographic overview of actual LiDAR index coverage and two observation locations"><rect width="640" height="660" rx="10" fill="#0c201d"/><g>{"".join(tile_svg)}</g><circle cx="320" cy="320" r="250" stroke="#81b7a2" stroke-dasharray="5 5" fill="none"/><circle cx="320" cy="320" r="62.5" stroke="#d5ebaf" stroke-width="1.5" fill="none"/><line x1="320" y1="320" x2="{gx:.2f}" y2="{gy:.2f}" stroke="#d9ab67" stroke-width="2" stroke-dasharray="6 5"/><circle cx="320" cy="320" r="7" fill="#f4da8b" stroke="#142a26" stroke-width="3"/><circle cx="{gx:.2f}" cy="{gy:.2f}" r="7" fill="#62d7ff" stroke="#142a26" stroke-width="3"/><text x="309" y="307" text-anchor="end" fill="#fff0c9">Main / Miramonte</text><text x="{gx-12:.2f}" y="{gy+22:.2f}" text-anchor="end" fill="#a6e6ff">Pond 6 (approx.)</text><text x="317" y="40" text-anchor="middle" fill="#a6c7be">1 km radius</text><path d="M585 90V40L577 52M585 40L593 52" stroke="#d4e5de" stroke-width="2" fill="none"/><text x="585" y="29" text-anchor="middle" fill="#d4e5de">N</text><path d="M35 608H160M35 602V614M160 602V614" stroke="#d4e5de" stroke-width="2"/><text x="97" y="630" text-anchor="middle" fill="#d4e5de">500 m</text></svg>'
stage=[]
for m in re.finditer(r'(06/2[567]/2025)\s+(\d{2}:\d{2}:\d{2})\s+(\d+\.\d+)\s+(\d+\.\d+)\s+(\d+\.\d+)',(root/'mhfd-1203-extended.html').read_text()):
    t=datetime.strptime(m[1]+' '+m[2],'%m/%d/%Y %H:%M:%S')
    if datetime(2025,6,25,18)<=t<=datetime(2025,6,26,23,59):
        stage.append((t,float(m[3])))
stage.sort()
baseline=32.90
peak=max(stage,key=lambda s:s[1])
assert peak[1]==35.75 and stage[-1][1]==33.40 and stage[0][1]==baseline
start=datetime(2025,6,25,18); end=datetime(2025,6,27)
def chartx(t): return 52+(t-start).total_seconds()/(end-start).total_seconds()*548
def charty(z): return 175-(z-baseline)/3*143
grid=''.join(f'<line x1="52" x2="600" y1="{charty(baseline+y)}" y2="{charty(baseline+y)}" stroke="#33554e"/><text x="43" y="{charty(baseline+y)+4}" text-anchor="end" fill="#b8ccc7">{y}</text>' for y in range(4))
ticks=''.join(f'<text x="{chartx(datetime(2025,6,d,h)):.1f}" y="195" text-anchor="middle" fill="#a4c2b9">{d}/{h:02d}:00</text>' for d,h in [(25,18),(26,0),(26,6),(26,12),(26,18)])
line=' '.join(f'{chartx(t):.2f},{charty(z):.2f}' for t,z in stage)
dots=''.join(f'<circle cx="{chartx(t):.2f}" cy="{charty(z):.2f}" r="1.4" fill="#5cddf1"><title>{t:%m/%d %H:%M:%S} · stage {z:.2f} ft</title></circle>' for t,z in stage)
chart=f'<svg viewBox="0 0 625 215" role="img" aria-label="Observed pond stage above initial station stage in feet, with measured rise and recession"><rect width="625" height="215" rx="8" fill="#0c201d"/>{grid}{ticks}<polyline points="{line}" stroke="#56d8ec" stroke-width="2.4" fill="none"/>{dots}<text x="13" y="15" fill="#a6c7be">Δ ft</text></svg>'
page='''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Broomfield | Projected Weather Twin</title><style>
*{box-sizing:border-box}body{margin:0;background:#091513;color:#e9f3f0;font:15px system-ui,sans-serif}header{padding:17px 25px;border-bottom:1px solid #203633;display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap}header b{letter-spacing:.13em}a{color:#82e2c6}main{max-width:1280px;margin:auto;padding:24px;display:grid;gap:18px;grid-template-columns:minmax(0,1fr) minmax(0,1fr)}section{min-width:0;background:#10211f;border:1px solid #29433c;padding:18px;border-radius:10px}h1{font-size:clamp(24px,4vw,38px);margin:8px 0}h2{margin:0 0 12px;font-size:18px}p{line-height:1.5;color:#b4ccc5;margin:10px 0}small,.sub{color:#9fbeb4}.eyebrow{color:#68e7bb;font-size:11px;font-weight:700;letter-spacing:.12em}.badge{color:#efd09a;border:1px solid #8d7547;border-radius:20px;padding:4px 10px;font-size:12px}.full{grid-column:1/-1}.metrics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:9px;margin:16px 0}.metric{background:#18332d;padding:12px;border-radius:7px}.metric strong{font-size:clamp(19px,3vw,29px);display:block}.metric small{display:block}svg{width:100%;height:auto;display:block;font:13px system-ui,sans-serif}ul{padding-left:21px;color:#b4ccc5;line-height:1.55}li+li{margin-top:8px}.notice{border-left:3px solid #c7a55b;padding-left:10px;color:#dec49d} @media(max-width:760px){main{display:block;padding:12px}section{margin-bottom:12px;padding:14px}.metrics{gap:5px}.metric{padding:8px}header{padding:12px}}
</style></head><body><header><b>PROJECTED<span style="color:#63edc1">.</span>XYZ / WEATHER TWIN</b><a href="/">← I-70 / Pecos replay</a></header><main>
<section class="full"><div class="eyebrow">AOI 02 · JUNE 25, 2025 · BROOMFIELD, CO</div><h1>Main Street / Miramonte Boulevard</h1><span class="badge">Bookmarked · evidence preflight · no simulation yet</span><div class="metrics"><div class="metric"><strong>6 in</strong><small>reported standing water · 19:34 MDT</small></div><div class="metric"><strong>12 days</strong><small>LiDAR before storm · June 13</small></div><div class="metric"><strong>$406,509</strong><small>completed drainage project actual costs, 2021–22</small></div></div><p>Can pre-event geometry, historical drainage infrastructure and independent rainfall/stage observations explain flood susceptibility and recovery after a completed drainage improvement?</p></section>
<section><h2>Survey coverage &amp; observation locations</h2>MAPGOESHERE<p class="sub">North-up UTM zone 13N (EPSG:26913) locator only; actual publisher index polygons clipped to the 1 km search circle. Bright tiles intersect the 250 m core. No terrain elevation or hydraulic flow direction is inferred.</p><p><b>18 tiles · 25.1M source points</b> across full tiles within the core; 188 tiles within 1 km. Source counts are not the number of returns inside the circle. Center tile: DRCOG_X207_Y083.</p><p>Report location: 39.932721°, −105.071902° (geocoded intersection). Pond marker: 39.928°, −105.064° (rounded historical station metadata), about DISTGOESHERE mi away.</p><p><a href="https://registry.opendata.aws/arpa-i-insights/">INSIGHTS public source · CC BY 4.0</a> · <a href="https://arpa-i-insights.s3.us-west-2.amazonaws.com/labels/gis-surface/v1/index/gis-surface-labels-index.geoparquet">Exact surface index</a> · <a href="https://www.openstreetmap.org/?mlat=39.932721&amp;mlon=-105.071902#map=16/39.932721/-105.071902">Current street map ↗</a></p></section>
<section><h2>Independent pond telemetry</h2><div class="metrics"><div class="metric"><strong>+2.85 ft</strong><small>observed rise</small></div><div class="metric"><strong>−2.35 ft</strong><small>fall from peak</small></div><div class="metric"><strong>0.48 in</strong><small>colocated gauge catch</small></div></div>CHARTGOESHERE<p class="sub">Observed ALERT station 1203 records, normalized to initial station stage 32.90 ft. Archive clock is displayed as reported; time zone and vertical datum are not yet independently verified. Peak 35.75 ft June 26 02:06:26; final 33.40 ft June 26 23:06:26. Plot is a pond-stage change, not roadway water depth. No absolute NAVD88 conversion or inferred drainage connection.</p><p><a href="https://mhfd-ns5data.trilynx-novastar.systems/cgi-bin/datadisp_q?ID=1203&amp;ME=06&amp;DE=27&amp;YE=2025&amp;HE=00&amp;NM=300">Stage archive</a> · <a href="https://mhfd-ns5data.trilynx-novastar.systems/cgi-bin/datadisp_q?ID=1200&amp;ME=06&amp;DE=26&amp;YE=2025&amp;HE=01&amp;NM=100">Rain gauge archive</a> · <a href="https://www.udfcd.org/FWP/ALERT_Metadata.txt">Station metadata</a></p></section>
<section><h2>Evidence and project chronology</h2><ul><li>2021–22: project 19J0019, Main/Miramonte drainage improvements, actual costs in <a href="https://www.broomfield.org/DocumentCenter/View/44712/2024-CIP-Plan?bidId=#page=40">2024 CIP</a>; marked completed.</li><li><a href="https://www.broomfield.org/DocumentCenter/View/44715/2023-Capital-Improvement-Project-Plan?bidId=#page=100">2023 project description</a>: intended cross-pan removal, inlets north/south of Miramonte, curb/gutter and ramps. Verify installed assets and design storm before modeling.</li><li>June 13, 2025: pre-event INSIGHTS survey indexed at the report location.</li><li>June 25, 2025 19:34 MDT: <a href="https://mesonet.agron.iastate.edu/cgi-bin/request/gis/lsr.py?wfo=BOU&amp;sts=2025-06-25T23:00Z&amp;ets=2025-06-26T12:00Z&amp;fmt=csv">NWS local storm report</a> from storm chaser, six inches standing water. Approximate reported depth, not surveyed.</li></ul></section>
<section><h2>Model readiness</h2><ul><li>Decode native LiDAR, verify datums and survey metadata; preserve native resolution.</li><li>Find pre-event as-built inverts, outlet structure, stormwater connectivity and control; exclude 2026 works.</li><li>Verify station clock, gauge datum and hydraulic connectivity; reconstruct NOAA MRMS forcing independently.</li><li>Build catchment and HEC-RAS model, compare against withheld road-depth observation and pond-stage recession if connected.</li></ul><p class="notice">A documented flood after a capital project is not evidence that the project failed. The current bookmark contains measured/reported observations and index geometry, not computed flooding.</p></section></main></body></html>'''
page=page.replace('MAPGOESHERE',map_svg).replace('CHARTGOESHERE',chart).replace('DISTGOESHERE',f'{dist/1609.344:.2f}')
(out/'aoi-broomfield.html').write_text(page,encoding='utf-8')
index=out/'index.html'; src=index.read_text(encoding='utf-8')
needle='<h2>Inspection area</h2><select id="tiles"'
assert src.count(needle)==1 or src.count('id="broomfieldBookmark"')==1
if 'id="broomfieldBookmark"' not in src: src=src.replace(needle,'<h2>AOI bookmarks</h2><a id="broomfieldBookmark" href="/static/aoi-broomfield.html" style="display:block;padding:10px 12px;background:#18332d;border:1px solid #3b5e53;border-radius:7px;color:#b9efd9;text-decoration:none"><strong>Main / Miramonte · Broomfield</strong><br><span class="sub">June 25 storm · evidence preflight ↗</span></a><h2>Inspection area</h2><select id="tiles"')
index.write_text(src,encoding='utf-8')
print('coverage',coverage,'core points',sum(r['pc:count'] for r,p in core),'stage samples',len(stage),'distance mi',dist/1609.344,'map bytes',len(page))

