import * as THREE from 'three';
import {Inspection} from './decision.js';
import {SpatialAudit} from './audit-view.js';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
const $=s=>document.querySelector(s), stage=$('#scene'), status=$('#status');
const color={0:'#738789',10:'#9e78fa',11:'#d1a85a',14:'#f3e24c',17:'#a6b0f8',64:'#fe5263',65:'#5ef0c8',66:'#fd9661',67:'#d2b2ef',68:'#00baff',69:'#b9abf4',70:'#67b27a',71:'#f792bc',72:'#c7a776',73:'#c0d4e1',100:'#334d54',101:'#53757c',102:'#7e9b9d',103:'#bdc8b8',104:'#d9bf82',105:'#eecc70',110:'#273c80',111:'#356cd0',112:'#45d0d0',113:'#6cdc8a',114:'#dcd96d',115:'#ed9c54',116:'#d65947',120:'#8498a0',121:'#677772',122:'#b0b8b8',123:'#c9ad89'};
const scene=new THREE.Scene();scene.background=new THREE.Color('#0b171b');const ambient=new THREE.HemisphereLight(0xf1f6ed,0x263a38,1.65);scene.add(ambient);const sun=new THREE.DirectionalLight(0xffffff,1.7);sun.position.set(-2500,4500,1500);scene.add(sun);
const camera=new THREE.PerspectiveCamera(48,1,.1,10000),renderer=new THREE.WebGLRenderer({antialias:true});
renderer.setPixelRatio(Math.min(devicePixelRatio,2));stage.prepend(renderer.domElement);
const controls=new OrbitControls(camera,renderer.domElement);controls.enableDamping=true;
let groups=[], meta, box, measureOn=false,picks=[],line,loadSeq=0,loaded=false,screenStart;
function resize(){const w=stage.clientWidth,h=stage.clientHeight;renderer.setSize(w,h);camera.aspect=w/h;camera.updateProjectionMatrix()}
new ResizeObserver(resize).observe(stage);resize();
function animate(){requestAnimationFrame(animate);controls.update();renderer.render(scene,camera)}animate();
function clear(){for(const g of groups){scene.remove(g);g.geometry.dispose();g.material.dispose()}groups=[];clearMeasure();clearCandidate();clearStory()}
function clearMeasure(){picks=[];if(line){scene.remove(line);line.geometry.dispose();line.material.dispose();line=null}}
function view(mode){if(!box)return;const c=box.getCenter(new THREE.Vector3()),sz=box.getSize(new THREE.Vector3());let d=Math.max(sz.x,sz.z,sz.y,10);let isWeather=meta?.mode==='weather_twin';if(isWeather){if(mode==='top')c.z+=d*.09;else if(mode==='iso')c.y-=d*.07}controls.target.copy(c);const offsets={iso:[.75,.7,.85],top:[0,isWeather?1.05:1.4,.001],low:[.65,.06,.85]};camera.position.copy(c).add(new THREE.Vector3(...offsets[mode]).multiplyScalar(d*(isWeather?.91:1.12)));controls.update()}
const f=n=>new Intl.NumberFormat('en-US').format(n);
async function api(url){const r=await fetch(url);if(!r.ok){let d=await r.json().catch(()=>({}));throw Error(d.error||'Data source unavailable')}return r}
async function load(i){const k=++loadSeq;loaded=false;status.textContent='Decoding actual public LiDAR tile…';$('#tiles').disabled=true;
try{const m=await (await api('/api/tile/'+i)).json();const buf=await (await api('/api/tile/'+i+'/points')).arrayBuffer();if(k!==loadSeq)return;const data=new Float32Array(buf);if(data.length!==m.display_count*4)throw Error('Incomplete point sample');
clear();meta=m;box=new THREE.Box3();const layers=new Map();
for(let o=0;o<data.length;o+=4){let c=data[o+3];if(!layers.has(c))layers.set(c,[]);layers.get(c).push(data[o],data[o+1],data[o+2]);}
const list=$('#classes');list.replaceChildren();
for(let [c,arr] of [...layers.entries()].sort((a,b)=>a[0]-b[0])){const geo=new THREE.BufferGeometry();geo.setAttribute('position',new THREE.Float32BufferAttribute(arr,3));geo.computeBoundingBox();box.union(geo.boundingBox);const mat=new THREE.PointsMaterial({size:Number($('#size').value),sizeAttenuation:false,color:color[c]||'#FFFFFF',transparent:true,opacity:c===0?.62:.97});const pts=new THREE.Points(geo,mat);pts.userData.cls=c;scene.add(pts);groups.push(pts);
const lab=document.createElement('label');lab.className='class';const cb=document.createElement('input');cb.type='checkbox';cb.checked=true;cb.addEventListener('change',()=>pts.visible=cb.checked);const chip=document.createElement('i');chip.style.background=color[c]||'#fff';const title=document.createTextNode(m.classes[c]||'Unknown');const count=document.createElement('span');count.textContent=f(m.counts[c]||0);lab.append(cb,chip,title,count);list.append(lab)}
if(m.mode==='incident_baseline'||m.mode==='flood_screen'||m.mode==='weather_twin'){showStory(m);if(m.mode==='flood_screen')showFlood(m,layers);if(m.mode==='weather_twin')await showWeather(m)}else{buildCandidates(layers)};$('#n').textContent=((m.source_all_points||m.point_count)/1e6).toFixed(2)+'M';$('#nc').textContent=Object.keys(m.counts).filter(c=>c!=='0').length;$('#classTitle').textContent=m.mode==='weather_twin'?'sampled layers':m.mode==='flood_screen'?'elevation bands':m.mode==='incident_baseline'?'intensity bands':'labeled classes';$('#crs').textContent='EPSG:'+m.epsg+' · US survey feet · normalized points restored using published scale and offsets. Original source header: '+(m.vertical_frame||'vertical frame not independently checked')+'. Tile '+m.id+'.';$('#raw').href=m.raw_source||m.source;
status.textContent=f(m.display_count)+' displayed / '+f(m.source_all_points||m.point_count)+' source points · '+m.sortie+((m.mode==='flood_screen'||m.mode==='weather_twin')?' · 8 GIS surface tiles · June 13, 2025':m.mode==='incident_baseline'?' · original raw survey, June 2025':' · QC tier '+m.qc_tier)+(m.snapshot?' · verified source snapshot':' · live source sample');
if(m.mode==='weather_twin')$('#weatherFocus').click();else view('iso');loaded=true;
}catch(e){status.textContent=e.message;clear();}finally{if(k===loadSeq)$('#tiles').disabled=false}}
$('#tiles').onchange=e=>load(e.target.value);$('#reset').onclick=()=>view('iso');$('#top').onclick=()=>view('top');$('#low').onclick=()=>view('low');$('#size').oninput=e=>groups.forEach(g=>g.material.size=Number(e.target.value));
$('#measureBtn').onclick=()=>{measureOn=!measureOn;clearMeasure();$('#measureBtn').textContent=measureOn?'Stop measure':'Measure';$('#measure').textContent=measureOn?'Pick two visible points.':'Choose Measure, then pick two points.'};
renderer.domElement.addEventListener('pointerdown',e=>screenStart=[e.clientX,e.clientY]);
renderer.domElement.addEventListener('pointerup',e=>{if(!loaded||!measureOn||!screenStart||Math.hypot(e.clientX-screenStart[0],e.clientY-screenStart[1])>5)return;const r=renderer.domElement.getBoundingClientRect();const mouse=new THREE.Vector2((e.clientX-r.left)/r.width*2-1,-(e.clientY-r.top)/r.height*2+1);const ray=new THREE.Raycaster();ray.params.Points.threshold=1.2;ray.setFromCamera(mouse,camera);const hits=ray.intersectObjects(groups.filter(g=>g.visible));if(!hits.length){$('#measure').textContent='No displayed point hit. Zoom in and retry.';return;}const hit=hits[0],p=new THREE.Vector3().fromBufferAttribute(hit.object.geometry.getAttribute('position'),hit.index);
if(picks.length===2)clearMeasure();picks.push(p);if(picks.length===1){$('#measure').textContent='First: '+(meta.classes[hit.object.userData.cls]||'point')+' · E '+(meta.origin[0]+p.x).toFixed(2)+' N '+(meta.origin[1]-p.z).toFixed(2)+' Z '+(meta.origin[2]+p.y).toFixed(2)+' ftUS. Pick a second.';return;}line=new THREE.Line(new THREE.BufferGeometry().setFromPoints(picks),new THREE.LineBasicMaterial({color:'#ffffff'}));scene.add(line);const d=picks[0].distanceTo(picks[1]);$('#measure').textContent=d.toFixed(2)+' ftUS · Δ elevation '+Math.abs(picks[0].y-picks[1].y).toFixed(2)+' ftUS (approx.)';});

let candidates=[],candidateMarker=null,currentCandidate=null;
function clearCandidate(){candidates=[];currentCandidate=null;if(candidateMarker){scene.remove(candidateMarker);candidateMarker.geometry.dispose();candidateMarker.material.dispose();candidateMarker=null}const sel=$('#candidate');if(sel){sel.replaceChildren();sel.disabled=true;$('#candidateInfo').textContent='No candidate selected.';$('#export').disabled=true}}
function buildCandidates(layers){candidates=[];const cell=1.5;
for(const code of [64,65,66,67]){const points=layers.get(code);if(!points)continue;const bins=new Map();
for(let i=0;i<points.length;i+=3){let x=points[i],y=points[i+1],z=points[i+2],gx=Math.floor(x/cell),gz=Math.floor(z/cell),key=gx+','+gz;let b=bins.get(key);if(!b){b={gx,gz,count:0,min:[Infinity,Infinity,Infinity],max:[-Infinity,-Infinity,-Infinity]};bins.set(key,b)}b.count++;for(let a=0;a<3;a++){let v=points[i+a];b.min[a]=Math.min(b.min[a],v);b.max[a]=Math.max(b.max[a],v)}}
const seen=new Set();for(const [key,bin] of bins){if(seen.has(key))continue;const queue=[bin],part={code,count:0,min:[Infinity,Infinity,Infinity],max:[-Infinity,-Infinity,-Infinity]};seen.add(key);for(let j=0;j<queue.length;j++){let b=queue[j];part.count+=b.count;for(let a=0;a<3;a++){part.min[a]=Math.min(part.min[a],b.min[a]);part.max[a]=Math.max(part.max[a],b.max[a])}for(let dx=-1;dx<=1;dx++)for(let dz=-1;dz<=1;dz++){let k=(b.gx+dx)+','+(b.gz+dz);if(bins.has(k)&&!seen.has(k)){seen.add(k);queue.push(bins.get(k))}}}
if(part.count>=8){part.center=part.min.map((v,a)=>(v+part.max[a])/2);candidates.push(part)}}}
candidates.sort((a,b)=>b.count-a.count);candidates=candidates.slice(0,40);
const sel=$('#candidate');sel.replaceChildren();const placeholder=document.createElement('option');placeholder.textContent=candidates.length?'Select evidence candidate…':'No labeled candidate in this tile';placeholder.value='';sel.append(placeholder);
for(let [i,c] of candidates.entries()){let o=document.createElement('option');o.value=i;o.textContent=(meta.classes[c.code]||'Asset')+' · '+f(c.count)+' displayed points';sel.append(o)}
sel.disabled=!candidates.length;$('#candidateInfo').textContent=candidates.length+' candidate groups shown; not verified asset counts.';$('#export').disabled=true;
}
function inspectCandidate(i){if(i==='')return;const c=candidates[+i];if(!c)return;currentCandidate=c;if(candidateMarker){scene.remove(candidateMarker);candidateMarker.geometry.dispose();candidateMarker.material.dispose()}
const mn=new THREE.Vector3(...c.min),mx=new THREE.Vector3(...c.max);const b=new THREE.Box3(mn,mx);b.expandByScalar(.6);candidateMarker=new THREE.Box3Helper(b,0xffffee);scene.add(candidateMarker);
const center=new THREE.Vector3(...c.center),d=Math.max(12,b.getSize(new THREE.Vector3()).length()*2.5);controls.target.copy(center);camera.position.copy(center).add(new THREE.Vector3(.75,.55,.85).multiplyScalar(d));controls.update();
$('#candidateInfo').textContent=(meta.classes[c.code]||'Asset')+' · '+f(c.count)+' displayed points · vertical span '+(c.max[1]-c.min[1]).toFixed(1)+' ftUS (point extent, not certified height).';$('#export').disabled=false}
$('#candidate').onchange=e=>inspectCandidate(e.target.value);
$('#export').onclick=()=>{if(!currentCandidate)return;const c=currentCandidate;const quote=v=>'"'+String(v).replaceAll('"','""')+'"';const row=['Tile','QC tier','Label class','Displayed points','Easting ftUS','Northing ftUS','Elevation ftUS','Vertical point span ftUS','Horizontal CRS','Vertical reference','Source URL','Status'];const vals=[meta.id,meta.qc_tier,meta.classes[c.code],c.count,meta.origin[0]+c.center[0],meta.origin[1]-c.center[2],meta.origin[2]+c.center[1],c.max[1]-c.min[1],meta.epsg,meta.vertical_frame,meta.source,'Candidate group; field verification needed'];const blob=new Blob([row.map(quote).join(',')+'\n'+vals.map(quote).join(',')+'\n'],{type:'text/csv;charset=utf-8'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='INSIGHTS-evidence-candidate.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)};

let storyMarker=null;
function clearStory(){clearFlood();if(storyMarker){scene.remove(storyMarker);storyMarker.traverse(o=>{o.geometry?.dispose();o.material?.dispose()});storyMarker=null}$('#story').hidden=true;$('#candidatePanel').hidden=false;$('#layersTitle').textContent='Semantic layers · point counts';$('#legend').textContent='Drag: orbit · scroll: zoom · right drag: pan | Sampled LiDAR · original semantic labels';$('#headline').textContent='Road inventory';$('#intro').textContent='LiDAR asset inspection';clearWeather()}
function showStory(m){const story=m.story;$('#story').hidden=false;$('#candidatePanel').hidden=true;$('#headline').textContent='Incident baseline';$('#intro').textContent='Pre-event LiDAR survey';$('#storyTitle').textContent=story.title;$('#timeline').textContent=story.source_date+' survey → '+story.date+' incident';$('#storyDesc').textContent=story.description;$('#storyNews').textContent=story.source_name;$('#storyNews').href=story.news;$('#locationSource').href=story.location_source;$('#layersTitle').textContent='Raw return intensity bands · not condition labels';$('#legend').textContent='Drag: orbit · scroll: zoom · right drag: pan | Pre-event raw LiDAR · intensity bands';
const a=new THREE.Vector3(...m.anchor_local);storyMarker=new THREE.Group();const ring=new THREE.Mesh(new THREE.TorusGeometry(8,.6,8,40),new THREE.MeshBasicMaterial({color:'#ff806c',transparent:true,opacity:.9}));ring.rotation.x=Math.PI/2;ring.position.copy(a).add(new THREE.Vector3(0,1,0));storyMarker.add(ring);const line=new THREE.Line(new THREE.BufferGeometry().setFromPoints([a,a.clone().add(new THREE.Vector3(0,45,0))]),new THREE.LineBasicMaterial({color:'#ff806c'}));storyMarker.add(line);const flag=new THREE.Mesh(new THREE.SphereGeometry(2.1,12,8),new THREE.MeshBasicMaterial({color:'#ff806c'}));flag.position.copy(a).add(new THREE.Vector3(0,45,0));storyMarker.add(flag);scene.add(storyMarker);
$('#focusAnchor').onclick=()=>{controls.target.copy(a);camera.position.copy(a).add(new THREE.Vector3(90,75,110));controls.update()}}

let floodMesh=null,floodPoints=[],floodMeta=null;
function clearFlood(){if(floodMesh){scene.remove(floodMesh);floodMesh.geometry.dispose();floodMesh.material.dispose();floodMesh=null}floodPoints=[];floodMeta=null;$('#floodOverlay').hidden=true}
function showFlood(m,layers){floodMeta=m;$('#floodOverlay').hidden=false;$('#headline').textContent='I-70 / Pecos';$('#intro').textContent='Observed road elevation profile';$('#layersTitle').textContent='Measured road elevation bands · NAVD88 ftUS';$('#legend').textContent='Drag: orbit · scroll: zoom | Measured road points, no modeled flood boundary';$('#storyDesc').textContent=m.story.description+' Observed 25-ft-bin median '+m.low.median.toFixed(2)+' ftUS, west approach '+m.west.toFixed(2)+', east approach '+m.east.toFixed(2)+'.';
const a=document.createElement('a');a.href=m.story.history;a.target='_blank';a.rel='noopener';a.textContent='2003 flood handbook';const box=$('#storyNews').parentElement;let old=box.querySelector('[data-history]');if(old)old.remove();const span=document.createElement('span');span.dataset.history='true';span.append(' · ',a);box.append(span);
const knots=m.profile_knots,ys=m.profile_center;
function center(x){let i=Math.min(knots.length-2,Math.max(0,Math.floor(x/200)));return ys[i]+(ys[i+1]-ys[i])*(x-knots[i])/(knots[i+1]-knots[i])}
for(const arr of layers.values()){for(let i=0;i<arr.length;i+=3){let x=arr[i],y=arr[i+1],z=arr[i+2];if(x>=0&&x<=1600&&!(x>=675&&x<725)&&Math.abs(-z-center(x))<42)floodPoints.push(x,y,z)}}
$('#waterLevel').oninput=()=>updateFlood();updateFlood();
}
function updateFlood(){if(!floodMeta)return;const m=floodMeta;let h=Number($('#waterLevel').value),level=m.low.median+h;$('#waterLevelValue').textContent=h.toFixed(2)+' ft';const p=[];for(let i=0;i<floodPoints.length;i+=3)if(floodPoints[i+1]+m.origin[2]<=level)p.push(floodPoints[i],floodPoints[i+1]+.2,floodPoints[i+2]);if(floodMesh){scene.remove(floodMesh);floodMesh.geometry.dispose();floodMesh.material.dispose()}const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(p,3));floodMesh=new THREE.Points(g,new THREE.PointsMaterial({color:'#00e6ff',size:3,sizeAttenuation:false,opacity:.94,transparent:true}));scene.add(floodMesh);$('#floodReadout').textContent=f(p.length/3)+' displayed road points at or below '+level.toFixed(2)+' ftUS · geometric screening only';
const svg=$('#floodChart'),NS='http://www.w3.org/2000/svg';svg.replaceChildren();const X=s=>45+s*(535/1600),Y=z=>135-(z-5223)*4.1;
function el(tag,attrs,txt){const e=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);if(txt)e.textContent=txt;svg.append(e);return e}
for(const z of [5225,5230,5235,5240,5245]){el('line',{x1:45,x2:580,y1:Y(z),y2:Y(z),stroke:'#35584d'});el('text',{x:3,y:Y(z)+3,fill:'#b4ccc5','font-size':10},String(z))}
el('rect',{x:X(675),y:12,width:X(725)-X(675),height:123,fill:'#987d4c',opacity:.35});el('text',{x:X(700)-30,y:12,fill:'#e5be78','font-size':9},'Bridge gap');
let d='',pen=false;for(const r of m.profile){if(r.median===null){pen=false;continue;}d+=(pen?'L':'M')+X(r.station)+','+Y(r.median)+' ';pen=true}el('path',{d,stroke:'#7ce3bd','stroke-width':2.7,fill:'none'});el('line',{x1:45,x2:580,y1:Y(level),y2:Y(level),stroke:'#21dfff','stroke-dasharray':'6 4','stroke-width':2});el('text',{x:435,y:Y(level)-4,fill:'#78e7ff','font-size':10},'Hypothetical level');el('text',{x:45,y:152,fill:'#a4c2b9','font-size':10},'West');el('text',{x:550,y:152,fill:'#a4c2b9','font-size':10},'East');el('text',{x:235,y:152,fill:'#a4c2b9','font-size':10},'Mainline station · relative ftUS');
}


let inspection=null, inspectionMarkers=null, selectedMarker=null;
let W=null, water=null,inletLayer=null,pipeLayer=null,gapLayer=null,surfaceLayer=null,orthoLayer=null,orthoTexture=null,cameraMarkers=null,contextMeshes=null,regionalTexture=null, timer=null,runSeq=0;
function clearWeather(){W?.audit?.destroy();$('#observationRail').hidden=true;$('#radarLoopFrame').hidden=true;$('#radarLoopFrame').style.backgroundImage='none';$('#skylinePanel').hidden=true;$('#skylineFrame').hidden=true;$('#skylineFrame').style.backgroundImage='none';clearInspection();if(W?.fillLayer){scene.remove(W.fillLayer);W.fillLayer.geometry.dispose();W.fillLayer.material.dispose()}runSeq++;clearInterval(timer);timer=null;for(const obj of [water,inletLayer,pipeLayer,gapLayer,surfaceLayer,orthoLayer,cameraMarkers,...(contextMeshes?Object.values(contextMeshes):[])])if(obj){scene.remove(obj);obj.traverse(o=>{o.geometry?.dispose();o.material?.dispose()})}orthoTexture?.dispose();orthoTexture=null;regionalTexture?.dispose();regionalTexture=null;water=inletLayer=pipeLayer=gapLayer=surfaceLayer=orthoLayer=cameraMarkers=null;contextMeshes=null;W=null;$('#weatherControls').hidden=true;$('#weatherTimeline').hidden=true;stage.classList.remove('weather-active')}
async function unpack(s,type){let bytes=Uint8Array.from(atob(s),c=>c.charCodeAt(0));let stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));return new type(await new Response(stream).arrayBuffer())}
function pointsLayer(p,clr,size){const geo=new THREE.BufferGeometry();geo.setAttribute('position',new THREE.Float32BufferAttribute(p,3));const ob=new THREE.Points(geo,new THREE.PointsMaterial({color:clr,size,sizeAttenuation:false,transparent:true,opacity:.95}));scene.add(ob);return ob}
async function showWeather(m){$('#headline').textContent='I-70 / Pecos';$('#intro').textContent='Denver, CO · 25 June 2025';$('#layersTitle').textContent='LiDAR scene layers · sampled point counts';$('#weatherControls').hidden=false;$('#weatherTimeline').hidden=false;stage.classList.add('weather-active');$('#storyDesc').textContent='Independent NOAA event 1257160: about 1–2 ft standing water near the interchange, most lanes impassable. Time reported 20:00 MDT; approximate location and depth. Not used for model fitting. Survey acquired June 13.';
const [grid,rain,rwis]=await Promise.all([api('/api/weather/grid').then(r=>r.json()),api('/api/weather/rain').then(r=>r.json()),api('/api/weather/rwis').then(r=>r.json()).catch(()=>null)]); W={grid,rain,rwis,meta:m};W.audit=new SpatialAudit(W,scene,a=>{controls.target.copy(a);camera.position.copy(a).add(new THREE.Vector3(80,55,90));controls.update()});W.audit.onChart=()=>{if(W?.run)drawHydro(+$('#weatherSlider').value)};W.audit.load();
const initialW=W;$('#observationRail').hidden=false;$('#skylinePanel').open=!matchMedia('(max-width:740px)').matches;loadSkyline(initialW);loadRadarLoop(initialW);$('#scenario').value='hec-native-open';$('#weatherSlider').value=29;$('#playWeather').textContent='▶';$('#eventJump').onclick=()=>jumpEvent();$('#inspectionStatus').textContent='Loading comparable runs…';loadInspection(initialW);
function elevationColor(){for(const ob of groups){let c=ob.userData.cls;if(c>=110&&c<=116)ob.material.color.set($('#elevToggle').checked?color[c]:'#acb4ba')}for(const lab of $('#classes').querySelectorAll('label')){let chip=lab.querySelector('i');if(chip&&lab.textContent.includes('ft')){if(!$('#elevToggle').checked)chip.style.background='#acb4ba'}}}$('#elevToggle').onchange=()=>{for(const ob of groups){let c=ob.userData.cls;if(c>=110&&c<=116)ob.material.color.set($('#elevToggle').checked?color[c]:'#acb4ba')}for(const lab of $('#classes').querySelectorAll('label')){let ch=lab.querySelector('i');let group=groups[[...$('#classes').children].indexOf(lab)];if(ch&&group){let c=group.userData.cls;ch.style.background=c>=110&&c<=116&&!$('#elevToggle').checked?'#acb4ba':color[c]||'#fff'}};applyImagery()};elevationColor();$('#rainSource').href=rain.archive;$('#qpeSource').href=rain.hourly_archive;
const p=[];for(const a of grid.inlets)p.push(a[0],a[2]-m.origin[2]+1.2,-a[1]);inletLayer=pointsLayer(p,'#ffd271',6);
const lines=[];for(const pipe of grid.pipes){for(let j=1;j<pipe.points.length;j++){let a=pipe.points[j-1],b=pipe.points[j];lines.push(a[0],a[2]-m.origin[2]+.5,-a[1],b[0],b[2]-m.origin[2]+.5,-b[1])}}let geo=new THREE.BufferGeometry();geo.setAttribute('position',new THREE.Float32BufferAttribute(lines,3));pipeLayer=new THREE.LineSegments(geo,new THREE.LineBasicMaterial({color:'#fbb45c',transparent:true,opacity:.8}));scene.add(pipeLayer);pipeLayer.visible=$('#pipeToggle').checked;
$('#weatherFocus').onclick=()=>{const a=new THREE.Vector3(...m.anchor_local);controls.target.copy(a);camera.position.copy(a).add(new THREE.Vector3(180,135,180));controls.update()};
$('#inletLayer')?.remove();$('#drainToggle').onchange=e=>{if(inletLayer)inletLayer.visible=e.target.checked};$('#pipeToggle').onchange=e=>{if(pipeLayer)pipeLayer.visible=e.target.checked};$('#waterToggle').onchange=e=>{if(water)water.visible=e.target.checked};$('#gapToggle').onchange=e=>{if(gapLayer)gapLayer.visible=e.target.checked};$('#surfaceToggle').onchange=e=>{if(surfaceLayer)surfaceLayer.visible=e.target.checked};$('#imageryToggle').onchange=()=>applyImagery();$('#cameraToggle').onchange=e=>{if(cameraMarkers)cameraMarkers.visible=e.target.checked};
$('#scenario').onchange=()=>loadRun();$('#weatherSlider').oninput=()=>renderFrame();$('#playWeather').onclick=()=>{if(timer){clearInterval(timer);timer=null;$('#playWeather').textContent='▶';return}$('#playWeather').textContent='Ⅱ';timer=setInterval(()=>{let s=$('#weatherSlider');s.value=(+s.value+1)%(+s.max+1);renderFrame()},220)};
$('#downloadRun').onclick=()=>{if(!W?.run)return;let {frames_b64,grid_b64,...summary}=W.run;let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify({summary,grid:W.grid,rain:W.rain,rwis:W.rwis,ortho:W.ortho,skyline:W.skyline,radar:W.radarLoop},null,2)],{type:'application/json'}));a.download='pecos-'+summary.scenario+'-run.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)};
await loadRun();await loadImagery();buildCameras();loadRegionalContext();}
async function loadRun(){const k=++runSeq;const label=$('#runSource');label.textContent='Loading scenario…';$('#scenario').disabled=true;try{const key=$('#scenario').value,isBenchmark=key.startsWith('hec-')||key.startsWith('anuga-')||key.startsWith('fv-');const r=await(await api('/api/weather/'+(isBenchmark?'benchmark/run/':'run/')+key)).json();let [frames,z,provenance]=await Promise.all([unpack(r.frames_b64,Uint16Array),unpack(r.grid_b64,Int32Array),r.provenance_b64?unpack(r.provenance_b64,Uint8Array):Promise.resolve(null)]);if(k!==runSeq||!W)return;const changed=!!W.run&&W.run.grid_b64!==r.grid_b64;if(changed){for(const o of [surfaceLayer,orthoLayer,gapLayer])if(o){scene.remove(o);o.geometry.dispose();o.material.dispose()}surfaceLayer=orthoLayer=gapLayer=null;orthoTexture?.dispose();orthoTexture=null}if(W.fillLayer){scene.remove(W.fillLayer);W.fillLayer.geometry.dispose();W.fillLayer.material.dispose();W.fillLayer=null}W.run=r;W.frames=frames;W.z=z;W.provenance=provenance;buildSurface();W.audit?.refresh();$('#inspectionPanel').hidden=isBenchmark;if(inspectionMarkers)inspectionMarkers.visible=!isBenchmark&&$('#inspectionToggle').checked;$('#gapToggle').disabled=isBenchmark;$('#gapToggle').closest('label').hidden=isBenchmark;if(gapLayer)gapLayer.visible=!isBenchmark&&$('#gapToggle').checked;$('#scenarioCaveat').textContent=isBenchmark?'No verified sewer capacity, external catchment inflow, or post-event depth survey. Closed controls exclude drainage and boundary outflow. Not for operational closure decisions.':'Scenario inlet capacity is assumed, not measured. No external catchment inflow, verified sewer hydraulic capacity, or post-event depth survey. Not for operational road closure decisions.';$('#layerLegend').textContent=isBenchmark?'Orange dots (optional) = pre-event 2020 DEM gap fill. Pink = present-day camera proxies, not solver inputs.':'Purple dots = interpolated lower roadway. Yellow markers = current inlet inventory. Pink = current camera proxies. Numbered cyan markers = modeled inspection zones.';if(isBenchmark){$('#drainToggle').checked=false;$('#pipeToggle').checked=false;if(inletLayer)inletLayer.visible=false;if(pipeLayer)pipeLayer.visible=false;$('#benchmarkNote').hidden=false;$('#benchmarkNote').textContent=r.closed_control?'Numerical control: same historical terrain, delivered rainfall, roughness, dry start, no losses or boundary flow. All three solvers differ in discretization or governing approximation; this is not a forecast.':'Uncalibrated HEC-RAS raw-rain sensitivity. Historical fill is explicitly marked. Native and candidate-registration runs are separate; not equivalent to the drainage screening.';if(key==='hec-candidate-open')$('#benchmarkNote').textContent+=' The visible LiDAR remains in its original source coordinates.';$('#historicFillControl').hidden=false;if(provenance){const p=[];for(let j=0;j<provenance.length;j++)if(provenance[j]===4){const g=W.grid;p.push(g.x0+(j%g.nx+.5)*g.dx,z[j]/304.8006096-W.meta.origin[2]+.45,-(g.y0+(Math.floor(j/g.nx)+.5)*g.dx))}W.fillLayer=pointsLayer(p,'#ff9b46',5);W.fillLayer.visible=$('#historicFillToggle').checked;$('#historicFillToggle').onchange=e=>{if(W?.fillLayer)W.fillLayer.visible=e.target.checked}}}else{$('#benchmarkNote').hidden=true;$('#historicFillControl').hidden=true;$('#inspectionPanel').hidden=!inspection}if(changed&&W.ortho)await loadImagery();$('#weatherSlider').max=r.stats.length-1;$('#weatherSlider').value=Math.min(+$('#weatherSlider').value,r.stats.length-1);label.textContent=(r.runner||'Solver')+' · '+r.stats.length+' output intervals · '+Math.round(r.seconds)+' s compute';let ev=r.stats.find(x=>x.utc==='2025-06-26T02:00:00Z');$('#eventReference').textContent=r.closed_control?'Closed numerical control at 20:00 MDT: '+ev.road_max_ft.toFixed(2)+' ft max (not field forecast)':'NOAA 20:00 MDT: ≈1–2 ft / model '+ev.road_max_ft.toFixed(2)+' ft max';$('#weatherMethod').textContent=r.benchmark?r.method:r.method+'. '+(r.convergence?'0.25→0.125 s event-depth change '+r.convergence.difference_ft+' ft. ':'')+W.grid.grid_source+'. '+W.grid.drainage_credit+'. Storm mains shown at terrain level; subsurface pipe hydraulics not calculated.';
renderFrame();}catch(e){label.textContent='Run unavailable: '+e.message;if(W?.run)$('#scenario').value=W.run.scenario}finally{if(k===runSeq)$('#scenario').disabled=false}}
function buildSurface(){if(surfaceLayer||!W?.z)return;const {grid,z,meta}=W,verts=[];function pt(k){return [grid.x0+(k%grid.nx+.5)*grid.dx,z[k]/304.8006096-meta.origin[2]-.08,-(grid.y0+(Math.floor(k/grid.nx)+.5)*grid.dx)]}for(let y=0;y<grid.ny-1;y++)for(let x=0;x<grid.nx-1;x++){let a=y*grid.nx+x,b=a+1,c=a+grid.nx,d=c+1;if([a,b,c,d].some(k=>z[k]===-2147483648))continue;let hs=[a,b,c,d].map(k=>z[k]/304.8006096);if(Math.max(...hs)-Math.min(...hs)>7)continue;verts.push(...pt(a),...pt(c),...pt(b),...pt(b),...pt(c),...pt(d))}const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(verts,3));surfaceLayer=new THREE.Mesh(g,new THREE.MeshBasicMaterial({color:'#536964',side:THREE.DoubleSide,transparent:true,opacity:.38,depthWrite:false}));surfaceLayer.visible=$('#surfaceToggle').checked;scene.add(surfaceLayer)}
// Orthophoto sampled by exact projected x/northing coordinates. No perspective warp.
function surfaceColor(cls){return cls>=110&&cls<=116?($('#elevToggle').checked?color[cls]:'#acb4ba'):(color[cls]||'#ffffff')}
function applyImagery(){const enabled=!!W?.ortho&&$('#imageryToggle').checked;if(orthoLayer)orthoLayer.visible=enabled;
for(const ob of groups){const cls=ob.userData.cls;const isRoad=cls>=110&&cls<=116;const use=enabled&&!!ob.geometry.getAttribute('color')&&!(isRoad&&$('#elevToggle').checked);ob.material.vertexColors=use;ob.material.color.set(use?'#ffffff':surfaceColor(cls));ob.material.needsUpdate=true}}
async function loadImagery(){if(!W?.z)return;const w=W;
try{const info=await(await api('/api/weather/ortho-info')).json();if(!info.available)throw Error('Source not available in this build');const img=new Image();img.src='/api/weather/ortho?sha='+info.jpeg_sha256;await img.decode();if(img.naturalWidth!==info.width||img.naturalHeight!==info.height)throw Error('Raster dimension mismatch');if(W!==w)return;
const canvas=document.createElement('canvas');canvas.width=img.naturalWidth;canvas.height=img.naturalHeight;const ctx=canvas.getContext('2d',{willReadFrequently:true});ctx.drawImage(img,0,0);const rgb=ctx.getImageData(0,0,canvas.width,canvas.height).data;const g=w.grid,theta=new THREE.Color();const bbox=info.bbox;const bounds=[bbox[0]-w.meta.origin[0],bbox[1]-w.meta.origin[1],bbox[2]-w.meta.origin[0],bbox[3]-w.meta.origin[1]];
const UV=(x,y)=>[(x-bounds[0])/(bounds[2]-bounds[0]),(y-bounds[1])/(bounds[3]-bounds[1])];
for(const ob of groups){let cls=ob.userData.cls;if(cls===120)continue;let p=ob.geometry.getAttribute('position'),c=new Float32Array(p.count*3);for(let j=0;j<p.count;j++){let [u,v]=UV(p.getX(j),-p.getZ(j));if(u>=0&&u<1&&v>=0&&v<1){let q=(Math.min(img.naturalHeight-1,Math.floor((1-v)*img.naturalHeight))*img.naturalWidth+Math.min(img.naturalWidth-1,Math.floor(u*img.naturalWidth)))*4;theta.setRGB(rgb[q]/255,rgb[q+1]/255,rgb[q+2]/255,THREE.SRGBColorSpace)}else theta.set(surfaceColor(cls));c[j*3]=theta.r;c[j*3+1]=theta.g;c[j*3+2]=theta.b}ob.geometry.setAttribute('color',new THREE.Float32BufferAttribute(c,3))}
const vert=[],uv=[];function pt(k){return [g.x0+(k%g.nx+.5)*g.dx,w.z[k]/304.8006096-w.meta.origin[2]-.04,-(g.y0+(Math.floor(k/g.nx)+.5)*g.dx)]}
function masked(k){let p=pt(k);return p[0]>=675&&p[0]<725&&Math.abs(-p[2]-265)<42}
function tri(ids){let pts=ids.map(pt);if(ids.some(k=>w.z[k]===-2147483648||masked(k)))return;let h=pts.map(p=>p[1]);if(Math.max(...h)-Math.min(...h)>7)return;for(let p of pts){vert.push(...p);uv.push(...UV(p[0],-p[2]))}}
for(let row=0;row<g.ny-1;row++)for(let col=0;col<g.nx-1;col++){let a=row*g.nx+col,b=a+1,c=a+g.nx,d=c+1;tri([a,c,b]);tri([b,c,d])}
const mesh=new THREE.BufferGeometry();mesh.setAttribute('position',new THREE.Float32BufferAttribute(vert,3));mesh.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));orthoTexture=new THREE.Texture(img);orthoTexture.colorSpace=THREE.SRGBColorSpace;orthoTexture.anisotropy=Math.min(8,renderer.capabilities.getMaxAnisotropy());orthoTexture.needsUpdate=true;orthoLayer=new THREE.Mesh(mesh,new THREE.MeshBasicMaterial({map:orthoTexture,side:THREE.DoubleSide}));scene.add(orthoLayer);w.ortho=info;$('#imageryCredit').textContent='USDA NAIP · 25 Sep 2023 · 1 ft/pixel (pre-event context)';$('#imageryToggle').disabled=false;applyImagery();
}catch(e){$('#imageryToggle').checked=false;$('#imageryToggle').disabled=true;$('#imageryCredit').textContent='Orthophotography unavailable; measured geometry retained.'}}
function buildCameras(){if(!W?.z||cameraMarkers)return;const {grid,z,meta}=W;cameraMarkers=new THREE.Group();const cams=[{name:'EB camera · MP 273.05',x:812.974,y:197.568,heading:1,url:'https://usroadfeeds.com/co/denver/eb-i-70-mp-273-05-eb-at-n-pecos-st-129351/'},{name:'WB camera · MP 272.80',x:398.894,y:366.474,heading:-1,url:'https://usroadfeeds.com/co/denver/wb-i-70-mp-272-80-wb-0-3-miles-w-of-n-pecos-st-129349/'}];const links=$('#cameraLinks');links.replaceChildren();for(const c of cams){let ix=Math.floor((c.x-grid.x0)/grid.dx),iy=Math.floor((c.y-grid.y0)/grid.dx);let k=iy*grid.nx+ix;let h=k>=0&&k<z.length&&z[k]!==-2147483648?z[k]/304.8006096-meta.origin[2]:10;const p=new THREE.Vector3(c.x,h,-c.y);let stem=new THREE.Line(new THREE.BufferGeometry().setFromPoints([p,p.clone().add(new THREE.Vector3(0,25,0))]),new THREE.LineBasicMaterial({color:'#ecb5fa'}));cameraMarkers.add(stem);let m=new THREE.Mesh(new THREE.BoxGeometry(7,4,5),new THREE.MeshBasicMaterial({color:'#ecb5fa'}));m.position.copy(p).add(new THREE.Vector3(0,25,0));cameraMarkers.add(m);let btn=document.createElement('button');btn.textContent=c.name+' · locate';btn.style.margin='4px 0';btn.onclick=()=>{controls.target.copy(p);camera.position.copy(p).add(new THREE.Vector3(100,85,100));controls.update()};let a=document.createElement('a');a.href=c.url;a.target='_blank';a.rel='noopener';a.textContent='Current camera source ↗';links.append(btn,a,document.createElement('br'))}let note=document.createElement('p');note.className='sub';note.textContent='Present-day positions; mount heights illustrative. No verified 2025 recording.';links.append(note);cameraMarkers.visible=$('#cameraToggle').checked;scene.add(cameraMarkers)}
// Region is visual orientation only. Measured foreground and solver domain unaffected.
async function loadRegionalContext(){const w=W;if(!w)return;const label=$('#contextStatus');label.textContent='Loading regional context…';
try{const c=await(await api('/api/weather/context')).json();if(!c.available)throw Error('No regional snapshot');if(w!==W)return;const keys=['terrain','roof_mesh','wall_mesh','roads'];const arr=await Promise.all(keys.map(k=>unpack(c[k].positions_gzip_b64,Float32Array)));if(w!==W)return;
function mesh(p,mat){const geo=new THREE.BufferGeometry();geo.setAttribute('position',new THREE.BufferAttribute(p,3));geo.computeVertexNormals();const m=new THREE.Mesh(geo,mat);scene.add(m);return m}
const base=new THREE.MeshBasicMaterial({color:'#536159',side:THREE.DoubleSide,transparent:false});const roof=new THREE.MeshBasicMaterial({color:'#8f9a95',side:THREE.DoubleSide});const wall=new THREE.MeshLambertMaterial({color:'#6f7b76',side:THREE.DoubleSide});const rd=new THREE.MeshBasicMaterial({color:'#a2a89a',side:THREE.DoubleSide,transparent:true,opacity:.9});
contextMeshes={terrain:mesh(arr[0],base),roof:mesh(arr[1],roof),wall:mesh(arr[2],wall),roads:mesh(arr[3],rd)};function vis(){if(!contextMeshes)return;contextMeshes.terrain.visible=$('#contextGround').checked;contextMeshes.roof.visible=contextMeshes.wall.visible=$('#contextBuildings').checked;contextMeshes.roads.visible=$('#contextRoads').checked}for(let k of ['contextGround','contextBuildings','contextRoads'])$('#'+k).onchange=vis;vis();w.context=c;loadRegionalImagery(w,c);label.textContent=f(c.building_counts.roofparts_rendered)+' 2024 roof envelopes · '+f(c.road_features)+' Overture road segments (Dec 2026) · 40 ft DEM. Context only; not in solver.';
$('#contextView').disabled=false;$('#contextView').onclick=()=>{if(!W?.context)return;const [x0,y0,x1,y1]=c.extent_local,d=Math.max(x1-x0,y1-y0),target=new THREE.Vector3((x1+x0)/2,-d*.055,-(y1+y0)/2);controls.target.copy(target);camera.position.copy(target).add(new THREE.Vector3(d*.64,d*.66,d*.70));controls.update()};
}catch(e){label.textContent='Regional context unavailable; all measured layers retained.'}}
function renderFrame(){if(!W?.run)return;const {run,grid,z,frames}=W,i=+$('#weatherSlider').value,N=grid.nx*grid.ny,stat=run.stats[i],t=new Date(stat.utc);
if(W.rwis){const now=t.getTime(),arr=W.rwis.observations,prev=arr.filter(a=>Date.parse(a.utc)<=now).at(-1),next=arr.find(a=>Date.parse(a.utc)>now),local=a=>new Date(a.utc).toLocaleTimeString('en-US',{timeZone:'America/Denver',hour:'2-digit',minute:'2-digit',hour12:false});$('#rwisStatus').textContent=prev?local(prev)+' MDT · '+(prev.pavement_status||'status missing')+' · '+(prev.temperature_f===null?'temperature missing':prev.temperature_f.toFixed(1)+' °F'):'No earlier archived sample';$('#rwisNext').textContent=next?'Next observation '+local(next)+' MDT · '+(next.pavement_status||'status missing')+' (no interpolation)':'No later sample in archive window';}else{$('#rwisStatus').textContent='Station archive unavailable';$('#rwisNext').textContent=''}const radar=$('#radarCells');radar.replaceChildren();const rateFrame=W.rain.frames.find(a=>a.utc===stat.rate_sample_utc)||W.rain.frames[i];for(let j=0;j<9;j++){let val=rateFrame.grid[j],cell=document.createElement('span');cell.textContent=val.toFixed(1);let c=new THREE.Color('#233e4d').lerp(new THREE.Color('#db4f30'),Math.min(1,val/125));cell.style.background='#'+c.getHexString();radar.append(cell)}
$('#weatherTime').textContent=t.toLocaleTimeString('en-US',{timeZone:'America/Denver',hour:'2-digit',minute:'2-digit',hour12:false})+' MDT · '+t.toISOString().slice(11,16)+' UTC';
$('#depthTimeline').textContent=stat.road_max_ft.toFixed(2)+' ft max · P95 '+stat.road_p95_ft.toFixed(2)+' ft · '+stat.mmh.toFixed(1)+' mm/h (prior 2 min)';$('#depthKpi').textContent=stat.road_max_ft.toFixed(2)+' ft';$('#rainKpi').textContent=stat.mmh.toFixed(1);$('#wetArea').textContent=f(stat.road_area_over_1ft)+' ft² mainline ≥1 ft';$('#balance').textContent=run.benchmark?'Delivered rainfall '+f(Math.round(stat.received_ft3))+' ft³ · stored '+f(Math.round(stat.stored_ft3))+' ft³ · full-window solver volume error '+Math.abs(run.mass_balance_error_pct).toFixed(4)+'%':'Cumulative runoff '+f(Math.round(stat.received_ft3))+' ft³ · drained '+f(Math.round(stat.drained_ft3))+' · boundary '+f(Math.round(stat.boundary_ft3))+' · stored '+f(Math.round(stat.stored_ft3))+' · residual '+stat.error_ft3.toFixed(5)+' ft³';
if(water){scene.remove(water);water.geometry.dispose();water.material.dispose()}
const wet=[];for(let k=0;k<N;k++){let mm=frames[i*N+k];if(mm>=15&&mm!==65535&&z[k]!==-2147483648)wet.push([k,mm])}
let geo=new THREE.PlaneGeometry(grid.dx*.98,grid.dx*.98);geo.rotateX(-Math.PI/2);let mat=new THREE.MeshBasicMaterial({color:0xffffff,transparent:true,opacity:.84,side:THREE.DoubleSide,depthWrite:false});water=new THREE.InstancedMesh(geo,mat,wet.length);const dummy=new THREE.Object3D(),c=new THREE.Color(),lo=new THREE.Color('#2465c3'),mid=new THREE.Color('#0adddb'),hi=new THREE.Color('#fff06d');
for(let j=0;j<wet.length;j++){let [k,mm]=wet[j],x=grid.x0+(k%grid.nx+.5)*grid.dx,y=grid.y0+(Math.floor(k/grid.nx)+.5)*grid.dx,h=mm/304.8006096;dummy.position.set(x,z[k]/304.8006096+h-W.meta.origin[2]+.14,-y);dummy.updateMatrix();water.setMatrixAt(j,dummy.matrix);c.copy(h<.5?lo:mid).lerp(h<.5?mid:hi,Math.min(1,h<.5?h/.5:(h-.5)/.5));water.setColorAt(j,c)}water.visible=$('#waterToggle').checked;scene.add(water);
if(!gapLayer){let p=[];for(let k=0;k<N;k++){let x=grid.x0+(k%grid.nx+.5)*grid.dx,y=grid.y0+(Math.floor(k/grid.nx)+.5)*grid.dx;if(x>=675&&x<725&&Math.abs(y-265)<42&&z[k]!==-2147483648)p.push(x,z[k]/304.8006096-W.meta.origin[2]+.4,-y)}gapLayer=pointsLayer(p,'#e59af3',5);gapLayer.visible=!W?.run?.benchmark&&$('#gapToggle').checked}
W.audit?.frame(i);drawHydro(i);if(!run.benchmark)inspection?.render(i,run.scenario);renderSkyline(stat.utc);renderRadarLoop(stat.utc);}
function jumpEvent(){if(!W?.run)return;clearInterval(timer);timer=null;$('#playWeather').textContent='▶';let i=W.run.stats.findIndex(x=>x.utc==='2025-06-26T02:00:00Z');if(i>=0){$('#weatherSlider').value=i;renderFrame()}}
function drawHydro(i){let svg=$('#hydroChart'),ns='http://www.w3.org/2000/svg',s=W.run.stats;svg.replaceChildren();
const comp=W.audit?.comparison, matched=$('#chartMode').value==='matched'&&comp;
const curves=matched?comp.curves:[{id:W.run.scenario,name:W.run.solver_version||'Selected replay',color:'#39e4d3',depth_ft:s.map(a=>a.road_max_ft)}];
const max=Math.max(.25,...curves.flatMap(c=>c.depth_ft)),cap=Math.max(1,Math.ceil(max));
let X=j=>55+j*570/(s.length-1),Y=v=>120-v*88/cap,R=v=>120-v*80/125;
function el(tag,atts,txt){let e=document.createElementNS(ns,tag);for(let[k,v]of Object.entries(atts))e.setAttribute(k,v);if(txt)e.textContent=txt;svg.append(e);return e}
$('#chartLegend').textContent=matched?'Closed control • 10 ft • common forcing • not field forecast':'Active 3D replay • peak '+W.run.max_road_depth_ft.toFixed(2)+' ft';
for(let val of [0,40,80,120]){el('line',{x1:55,x2:625,y1:R(val),y2:R(val),stroke:'#31504b'});el('text',{x:1,y:R(val)+4,fill:'#afc9c6','font-size':10},val+' mm/h')}
for(let v=0;v<=cap;v++){el('text',{x:630,y:Y(v)+3,fill:'#afc9c6','font-size':10},v+' ft')}
for(let j=0;j<s.length;j++)el('rect',{x:X(j)-3,y:R(s[j].mmh),width:6,height:120-R(s[j].mmh),fill:'#5577a9',opacity:.55});
for(const c of curves){el('path',{d:c.depth_ft.map((v,j)=>(j?'L':'M')+X(j)+','+Y(v)).join(' '),fill:'none',stroke:c.color,'stroke-width':2.4});el('circle',{cx:X(i),cy:Y(c.depth_ft[i]),r:3.7,fill:c.color})}
let event=s.findIndex(a=>a.utc==='2025-06-26T02:00:00Z');if(event>=0){el('line',{x1:X(event),x2:X(event),y1:30,y2:125,stroke:'#f6b46a','stroke-dasharray':'4 3'});el('text',{x:X(event)+4,y:29,fill:'#f6b46a','font-size':10},matched?'Report time (reference)':'NOAA report')}
if(!matched&&W.rwis){for(const obs of W.rwis.observations.filter(a=>['2025-06-26T01:50:00Z','2025-06-26T02:10:00Z'].includes(a.utc))){const j=s.findIndex(a=>a.utc===obs.utc);if(j>=0){const col=obs.pavement_status==='Wet'?'#42c9ff':'#e0e4af';el('line',{x1:X(j),x2:X(j),y1:100,y2:125,stroke:col,'stroke-width':2});el('text',{x:X(j)-4,y:98,fill:col,'font-size':9,'text-anchor':'end'},'RWIS '+obs.pavement_status)}}}
el('line',{x1:X(i),x2:X(i),y1:31,y2:125,stroke:'#fff',opacity:.75});el('text',{x:55,y:140,fill:'#afc9c6','font-size':10},'19:02 MDT');el('text',{x:570,y:140,fill:'#afc9c6','font-size':10},'21:02 MDT');
curves.forEach((c,j)=>{let x=matched?60+j*199:60;el('line',{x1:x,x2:x+15,y1:14,y2:14,stroke:c.color,'stroke-width':3});el('text',{x:x+20,y:17,fill:c.color,'font-size':11},c.name+'  '+c.depth_ft[i].toFixed(2)+' ft')});}
async function loadRadarLoop(w){
  const frame=$('#radarLoopFrame'),clock=$('#radarLoopClock'),note=$('#radarLoopNote');
  frame.hidden=true;clock.textContent='Loading archived radar…';
  try{
    const m=await(await api('/api/weather/radar-info')).json();if(W!==w)return;
    if(!m.available||m.frames.length!==25)throw Error('Source unavailable');
    const img=new Image();img.src='/api/weather/radar?sha='+m.sprite_sha256;await img.decode();
    if(W!==w)return;
    if(img.naturalWidth!==m.columns*m.frame_width||img.naturalHeight!==m.rows*m.frame_height)throw Error('Unexpected radar raster');
    w.radarLoop=m;w.radarLoopImage=img;frame.style.backgroundImage='url("'+img.src+'")';
    note.textContent='Observed base reflectivity (dBZ); separate from MRMS rain rate. Marker is approximate report location.';
    if(w.run)renderRadarLoop(w.run.stats[+$('#weatherSlider').value].utc);
  }catch(e){if(W!==w)return;clock.textContent='Radar excerpt unavailable';note.textContent='Model and camera replay remain available.'}
}
function renderRadarLoop(utc){
  if(!W?.radarLoop)return;
  const m=W.radarLoop,now=Date.parse(utc),f=m.frames.filter(x=>Date.parse(x.utc)<=now).at(-1);
  const frame=$('#radarLoopFrame'),clock=$('#radarLoopClock');
  if(!f||now-Date.parse(f.utc)>=m.cadence_minutes*60000){frame.hidden=true;clock.textContent='No matching radar observation';return;}
  frame.hidden=false;frame.style.backgroundPosition=(f.col/(m.columns-1)*100)+'% '+(f.row/(m.rows-1)*100)+'%';
  const local=new Date(f.utc).toLocaleTimeString('en-US',{timeZone:'America/Denver',hour:'2-digit',minute:'2-digit',hour12:false});
  const lag=(now-Date.parse(f.utc))/60000;
  clock.textContent=local+' MDT · '+(lag===0?'mosaic timestamp':lag+' min before model');
  frame.setAttribute('aria-label','Archived NEXRAD reflectivity mosaic '+local+' MDT, June 25 2025, '+lag+' minutes before model timestamp');
}
async function loadSkyline(w){
  const panel=$('#skylinePanel'),frame=$('#skylineFrame'),clock=$('#skylineClock'),note=$('#skylineNote');
  panel.hidden=false;frame.hidden=true;clock.textContent='Loading archived camera…';
  try{
    const m=await(await api('/api/weather/skyline-info')).json();if(W!==w)return;
    if(!m.available)throw Error('Source temporarily unavailable');
    const img=new Image();img.src='/api/weather/skyline?sha='+m.sprite_sha256;await img.decode();
    if(W!==w)return;if(img.naturalWidth!==m.columns*m.frame_width||img.naturalHeight!==m.rows*m.frame_height||m.frames.length!==61)throw Error('Unexpected archive raster');
    w.skyline=m;w.skylineImage=img;frame.style.backgroundImage='url("'+img.src+'")';frame.hidden=false;
    note.textContent='Actual skyline; not Pecos. Camera ~30 sec after model minute. Hour banner may lag.';
    if(w.run)renderSkyline(w.run.stats[+$('#weatherSlider').value].utc);
  }catch(e){if(W!==w)return;clock.textContent='Camera excerpt unavailable';note.textContent='Replay remains available. Download original state archive.'}
}
function renderSkyline(utc){
  if(!W?.skyline)return;const m=W.skyline, f=m.frames.find(x=>x.model_utc===utc);
  const frame=$('#skylineFrame'),clock=$('#skylineClock');
  if(!f){frame.hidden=true;clock.textContent='No matching camera sample';return;}
  frame.hidden=false;frame.style.backgroundPosition=(f.col/(m.columns-1)*100)+'% '+(f.row/(m.rows-1)*100)+'%';
  clock.textContent=f.camera_mdt_minute+' MDT · archived sample';
  frame.setAttribute('aria-label','Real Denver skyline camera image recorded around '+f.camera_mdt_minute+' MDT, June 25 2025');
}
function clearInspection(){
  if(inspectionMarkers){scene.remove(inspectionMarkers);inspectionMarkers.traverse(o=>{o.material?.map?.dispose();o.material?.dispose();o.geometry?.dispose()});inspectionMarkers=null}
  if(selectedMarker){scene.remove(selectedMarker);selectedMarker.geometry.dispose();selectedMarker.material.dispose();selectedMarker=null}
  inspection=null;$('#inspectionPanel').hidden=true;
}
function markerTexture(n){
  const c=document.createElement('canvas');c.width=c.height=128;const x=c.getContext('2d');
  x.beginPath();x.arc(64,64,50,0,2*Math.PI);x.fillStyle='#102c36';x.fill();x.strokeStyle='#73f5dc';x.lineWidth=8;x.stroke();
  x.font='bold 52px system-ui';x.fillStyle='#edfffa';x.textAlign='center';x.textBaseline='middle';x.fillText(String(n),64,66);
  const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;return t
}
async function loadInspection(w){
  try{
    const d=await(await api('/api/weather/decision')).json();if(W!==w)return;
    inspectionMarkers=new THREE.Group();for(const feature of d.shortlist.features){let p=feature.properties;
      let sp=new THREE.Sprite(new THREE.SpriteMaterial({map:markerTexture(p.rank),depthTest:false,depthWrite:false}));sp.position.set(p.local_x,p.terrain_z_ft-w.meta.origin[2]+8,-p.local_y);sp.scale.set(15,15,1);sp.userData.inspectionId=p.id;sp.renderOrder=10;inspectionMarkers.add(sp)}
    scene.add(inspectionMarkers);inspectionMarkers.visible=!w.run?.benchmark&&$('#inspectionToggle').checked;$('#inspectionToggle').onchange=e=>{if(inspectionMarkers)inspectionMarkers.visible=!W?.run?.benchmark&&e.target.checked};
    inspection=new Inspection(d,(f,focus)=>{
      if(selectedMarker){scene.remove(selectedMarker);selectedMarker.geometry.dispose();selectedMarker.material.dispose();selectedMarker=null}
      if(!f)return;
      const p=f.properties,a=new THREE.Vector3(p.local_x,p.terrain_z_ft-w.meta.origin[2]+.7,-p.local_y);
      const g=new THREE.RingGeometry(7,10,48);g.rotateX(-Math.PI/2);selectedMarker=new THREE.Mesh(g,new THREE.MeshBasicMaterial({color:'#76ffe5',side:THREE.DoubleSide,depthTest:false}));selectedMarker.position.copy(a);selectedMarker.renderOrder=11;scene.add(selectedMarker);
      if(focus){controls.target.copy(a);camera.position.copy(a).add(new THREE.Vector3(110,100,125));controls.update()}
    },key=>{if($('#scenario').value!==key){$('#scenario').value=key;loadRun()}},jumpEvent);
    $('#inspectionSelect').disabled=!d.shortlist.features.length;
    if(w.run&&!w.run.benchmark){inspection.render(+$('#weatherSlider').value,w.run.scenario);drawHydro(+$('#weatherSlider').value)}else if(w.run?.benchmark){$('#inspectionPanel').hidden=true;}
  }catch(e){if(W===w)$('#inspectionStatus').textContent='Comparison unavailable: '+e.message}
}
renderer.domElement.addEventListener('pointerup',e=>{
  if(!loaded||measureOn||!inspection||!inspectionMarkers||!inspectionMarkers.visible||!screenStart||Math.hypot(e.clientX-screenStart[0],e.clientY-screenStart[1])>5)return;
  const r=renderer.domElement.getBoundingClientRect(),mouse=new THREE.Vector2((e.clientX-r.left)/r.width*2-1,-(e.clientY-r.top)/r.height*2+1),ray=new THREE.Raycaster();ray.setFromCamera(mouse,camera);
  let h=ray.intersectObjects(inspectionMarkers.children)[0];if(h)inspection.choose(h.object.userData.inspectionId,false);
});
try{const list=await(await api('/api/catalog')).json();const select=$('#tiles');select.replaceChildren();for(const a of list){const o=document.createElement('option');o.value=a.i;o.textContent=a.title||a.sortie+' · '+a.id+' · '+a.labels+' classes';select.append(o)}select.disabled=false;const first=list.find(a=>a.mode==='weather_twin')||list.find(a=>a.mode==='flood_screen')||list.find(a=>a.mode==='incident_baseline')||list[0];select.value=first.i;await load(first.i)}catch(e){status.textContent=e.message;$('#tiles').disabled=true}


// Regional NAIP uses the same projected frame as the LiDAR and vector geometry.
// Orthophotos describe top-down surfaces only: do not invent facade texture.
async function loadRegionalImagery(w,c){
 const toggle=$('#regionalImageryToggle'),credit=$('#regionalImageryCredit');toggle.disabled=true;
 credit.textContent='Loading regional NAIP mosaic…';
 try{
  const info=await(await api('/api/weather/regional-ortho-info')).json();
  if(!info.available||info.epsg!==c.crs||info.coverage_fraction!==1)throw Error('Regional image unavailable');
  const b=info.bbox.map((v,i)=>v-w.meta.origin[i%2]);
  if(b.some((v,i)=>Math.abs(v-c.extent_local[i])>.01))throw Error('Regional image extent mismatch');
  const img=new Image();img.src='/api/weather/regional-ortho?sha='+info.jpeg_sha256;await img.decode();
  if(img.naturalWidth!==info.width||img.naturalHeight!==info.height)throw Error('Regional raster dimension mismatch');
  if(W!==w||!contextMeshes)return;
  regionalTexture=new THREE.Texture(img);regionalTexture.colorSpace=THREE.SRGBColorSpace;regionalTexture.anisotropy=Math.min(8,renderer.capabilities.getMaxAnisotropy());regionalTexture.needsUpdate=true;
  for(const key of ['terrain','roof']){
    const g=contextMeshes[key].geometry,p=g.getAttribute('position'),uv=new Float32Array(p.count*2);
    for(let i=0;i<p.count;i++){uv[2*i]=(p.getX(i)-b[0])/(b[2]-b[0]);uv[2*i+1]=(-p.getZ(i)-b[1])/(b[3]-b[1]);}
    g.setAttribute('uv',new THREE.BufferAttribute(uv,2));
  }
  function apply(){
    if(W!==w||!contextMeshes)return;
    for(const [key,color] of [['terrain','#536159'],['roof','#8f9a95']]){
     const m=contextMeshes[key].material;m.map=toggle.checked?regionalTexture:null;m.color.set(toggle.checked?'#ffffff':color);m.needsUpdate=true;
    }
    contextMeshes.roads.material.opacity=toggle.checked?.25:.9;
  }
  toggle.disabled=false;toggle.onchange=apply;apply();w.regionalOrtho=info;
  credit.textContent='USDA NAIP · 25 Sep 2023 · 4 ft/pixel mosaic · ground and roof surfaces';
 }catch(e){if(W===w){toggle.disabled=true;credit.textContent='Regional imagery unavailable; mapped geometry retained.'}}
}


