import * as THREE from 'three';
const $=q=>document.querySelector(q);
const CONTROL={id:'491B',x:756.4115830488,y:576.5076128289,z:5254.61,nearNative:5251.96,nearCandidate:5254.120088262133};
const COLORS={benchmark:'#f4d37b',native:'#8fb8ff',candidate:'#d697fa',velocity:'#70fff0',outflow:'#ffad63',basin:'#a5c9ff'};
function lineObj(points,color,opacity=1){
 const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(points,3));
 return new THREE.LineSegments(g,new THREE.LineBasicMaterial({color,transparent:opacity<1,opacity,depthTest:true,depthWrite:false}));
}
function dispose(o){if(!o)return;o.traverse(v=>{v.geometry?.dispose();v.material?.map?.dispose();v.material?.dispose()});o.parent?.remove(o)}
function makeLabel(text,color){
 const canvas=document.createElement('canvas');canvas.width=512;canvas.height=128;const cx=canvas.getContext('2d');
 cx.fillStyle='#112624';cx.fillRect(6,6,500,116);cx.strokeStyle=color;cx.lineWidth=4;cx.strokeRect(6,6,500,116);cx.font='bold 42px system-ui';cx.fillStyle=color;cx.textAlign='center';cx.textBaseline='middle';cx.fillText(text,256,64);const tex=new THREE.CanvasTexture(canvas);tex.colorSpace=THREE.SRGBColorSpace;
 const s=new THREE.Sprite(new THREE.SpriteMaterial({map:tex,depthTest:false,depthWrite:false}));s.scale.set(39,10,1);s.renderOrder=30;return s
}
const isOpen=k=>k==='hec-native-open'||k==='hec-candidate-open';
export class SpatialAudit{
 constructor(w,scene,focus){this.w=w;this.scene=scene;this.focus=focus;this.root=new THREE.Group();scene.add(this.root);this.control=new THREE.Group();this.root.add(this.control);this.boundaries=new THREE.Group();this.root.add(this.boundaries);this.flows=new THREE.Group();this.root.add(this.flows);this.basins=new THREE.Group();this.root.add(this.basins);
  const z0=w.meta.origin[2],x=CONTROL.x, y=-CONTROL.y;
  const mark=new THREE.Mesh(new THREE.SphereGeometry(2.3,12,10),new THREE.MeshBasicMaterial({color:COLORS.benchmark,depthTest:false}));mark.renderOrder=31;mark.position.set(x,CONTROL.z-z0,y);this.control.add(mark);
  for(const [z,c] of [[CONTROL.nearNative,COLORS.native],[CONTROL.nearCandidate,COLORS.candidate]]){const m=new THREE.Mesh(new THREE.SphereGeometry(.85,10,8),new THREE.MeshBasicMaterial({color:c,depthTest:false}));m.renderOrder=31;m.position.set(x,z-z0,y);this.control.add(m)}
  this.control.add(lineObj([x,CONTROL.nearNative-z0,y,x,CONTROL.z-z0+18,y],COLORS.benchmark,.9));
  const label=makeLabel('491B  |  5254.61 ft',COLORS.benchmark);label.position.set(x,CONTROL.z-z0+18,y);this.control.add(label);
  this.control.visible=$('#controlToggle').checked;
  $('#controlToggle').onchange=e=>this.control.visible=e.target.checked;
  $('#focusControl').onclick=()=>{this.control.visible=true;$('#controlToggle').checked=true;focus(new THREE.Vector3(x,CONTROL.z-z0,y))};
  const g=w.grid;$('#infraCount').textContent=g.inlets.length+' inlet points · '+g.pipes.length+' main traces · '+g.basins.length+' basin boundaries (catalog polygons; display clipped to study grid).';
  $('#basinToggle').onchange=e=>this.basins.visible=e.target.checked;
  $('#flowToggle').onchange=()=>this.frame(+$('#weatherSlider').value);$('#boundaryToggle').onchange=()=>this.frame(+$('#weatherSlider').value);
  $('#chartMode').onchange=()=>this.onChart?.();this.dead=false;
 }
 async load(){
  try{const r=await fetch('/static/flow-audit.json.gz');if(!r.ok)throw Error('flow archive unavailable');
   const bytes=await r.arrayBuffer(),head=new Uint8Array(bytes);const data=head[0]===31&&head[1]===139?await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).json():JSON.parse(new TextDecoder().decode(bytes));if(this.dead)return;this.data=data;this.refresh();}catch(e){if(!this.dead){this.flowFailed=true;$('#flowReadout').textContent='Native face-flow archive unavailable.'}}
  try{const r=await fetch('/static/model-control.json');if(!r.ok)throw Error('control comparison unavailable');const data=await r.json();if(this.dead)return;this.comparison=data;this.onChart?.()}catch(e){if(!this.dead)$('#chartLegend').textContent='Matched comparison unavailable; displaying selected replay.'}
 }
 ground(x,y){const {grid,z,meta}=this.w; if(!z)return null;let a=Math.floor((x-grid.x0)/grid.dx),b=Math.floor((y-grid.y0)/grid.dx);if(a<0||a>=grid.nx||b<0||b>=grid.ny)return null;const h=z[b*grid.nx+a];return h===-2147483648?null:h/304.8006096-meta.origin[2]+.75}
 rebuildBasins(){dispose(this.basins);this.basins=new THREE.Group();this.root.add(this.basins);const p=[];for(const basin of this.w.grid.basins){const a=basin.points;for(let i=1;i<a.length;i++){const [x,y]=a[i-1],[u,v]=a[i];const len=Math.hypot(u-x,v-y),n=Math.max(1,Math.ceil(len/10));for(let j=0;j<n;j++){let t=j/n,s=(j+1)/n,x1=x+(u-x)*t,y1=y+(v-y)*t,x2=x+(u-x)*s,y2=y+(v-y)*s,z1=this.ground(x1,y1),z2=this.ground(x2,y2);if(z1!==null&&z2!==null)p.push(x1,z1,-y1,x2,z2,-y2)}}}this.basins.add(lineObj(p,COLORS.basin,.8));this.basins.visible=$('#basinToggle').checked;}
 refresh(){if(this.dead||!this.w.run)return;this.rebuildBasins();this.frame(+$('#weatherSlider').value)}
 frame(i){
  if(this.dead||!this.w.run)return;
  const key=this.w.run.scenario,flow=this.data?.cases[key],stat=this.w.run.stats[i];
  const avg=(stat.received_ft3-(i?this.w.run.stats[i-1].received_ft3:0))/120;
  $('#rainInput').textContent=avg.toFixed(1)+' cfs';$('#upstreamInput').textContent='0 cfs (assumed)';
  dispose(this.flows);this.flows=new THREE.Group();this.root.add(this.flows);dispose(this.boundaries);this.boundaries=new THREE.Group();this.root.add(this.boundaries);
  if(isOpen(key)&&!flow){$('#flowReadout').textContent=this.flowFailed?'Native face-flow archive unavailable.':'Loading native face-flow archive…';$('#flowOut').textContent='—';$('#edgeRates').textContent='';return}
  if(!flow){$('#flowOut').textContent=this.w.run.closed_control?'0 cfs (closed edges)':stat.boundary_ft3!=null?((stat.boundary_ft3-(i?this.w.run.stats[i-1].boundary_ft3:0))/120).toFixed(1)+' cfs avg.':'—';
   $('#flowReadout').textContent=this.w.run.closed_control?'Closed-control case: no boundary discharge. Native open-edge face vectors are available on the HEC-RAS open-edge replays.': 'Original screening: aggregate assumed drainage/outflow only. Select native HEC-RAS open-edge replay for face-resolved velocity and discharge.';$('#edgeRates').textContent='';return}
  const rates=flow.edges.map(a=>a[2][i+1]);$('#flowOut').textContent=rates.reduce((x,y)=>x+y,0).toFixed(1)+' cfs';$('#edgeRates').textContent=flow.edges.map((e,j)=>['South','East','North','West'][j]+' '+rates[j].toFixed(1)).join(' · ');
  $('#flowReadout').textContent='Native HEC-RAS output at this sample. In-domain arrows show signed face-normal velocity (ft/s); orange arrows show outward per-face discharge (cfs). Arrow length is symbolic; not particle tracks.';
  const p=[],q=[],edge=[];function arrow(arr,x,y,z,nx,ny,len){let ux=nx*len,uy=ny*len,tx=x+ux,ty=y+uy,sz=Math.min(7,len*.35),h=z+.7;arr.push(x,h,-y,tx,h,-ty,tx,h,-ty,tx-nx*sz+ny*sz*.55,h,-(ty-ny*sz-nx*sz*.55),tx,h,-ty,tx-nx*sz-ny*sz*.55,h,-(ty-ny*sz+nx*sz*.55))}
  if($('#flowToggle').checked){flow.velocity_faces.forEach((v,j)=>{let d=flow.velocity_ft_s[i][j],z=flow.velocity_wse_local_ft[i][j];if(Math.abs(d)<.15||!Number.isFinite(z)||z<-100)return;const [x,y,nx,ny]=v;arrow(p,x,y,z,nx*Math.sign(d),ny*Math.sign(d),Math.min(35,5+Math.abs(d)*5))});flow.boundary_faces.forEach((v,j)=>{const [cfs,z]=flow.boundary_q_stage[i][j];if(cfs<.04||!Number.isFinite(z))return;arrow(q,v[0],v[1],z,v[2],v[3],Math.min(55,8+Math.sqrt(cfs)*12))});this.flows.add(lineObj(p,COLORS.velocity,.95),lineObj(q,COLORS.outflow,1))}
  if($('#boundaryToggle').checked){for(const seg of flow.edges){const [[x,y],[u,v]]=seg[1],n=Math.ceil(Math.hypot(u-x,v-y)/10);for(let j=0;j<n;j++){let a=j/n,b=(j+1)/n,x1=x+(u-x)*a,y1=y+(v-y)*a,x2=x+(u-x)*b,y2=y+(v-y)*b;const z1=this.ground(Math.min(x1,1599.9),Math.min(y1,699.9)),z2=this.ground(Math.min(x2,1599.9),Math.min(y2,699.9));if(z1!==null&&z2!==null)edge.push(x1,z1,-y1,x2,z2,-y2)}}this.boundaries.add(lineObj(edge,COLORS.outflow,.9))}
 }
 destroy(){this.dead=true;dispose(this.root)}
}
