// UI for compatible, precomputed scenario comparisons and field screening.
const $=s=>document.querySelector(s);
const names={blocked:'Blocked',limited:'Limited',open:'Open'};
const fmt=n=>Number(n).toLocaleString('en-US',{maximumFractionDigits:0});
const depth=n=>Number(n).toFixed(2)+' ft';
const esc=s=>String(s??'—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function file(name,value,type){const a=document.createElement('a');const url=URL.createObjectURL(new Blob([value],{type}));a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
export class Inspection {
  constructor(data,onSelect,onScenario,onEvent){
    this.data=data;this.onSelect=onSelect;this.onScenario=onScenario;this.onEvent=onEvent;this.features=data.shortlist.features;this.current=null;
    const select=$('#inspectionSelect');select.replaceChildren(new Option('Select a screening zone',''));
    for(const f of this.features){const p=f.properties;select.add(new Option('#'+p.rank+' · '+p.id+' · '+depth(p.limited.peak_depth_ft)+' peak',p.id))}
    select.onchange=()=>this.choose(select.value,true);
    $('#eventJump').onclick=onEvent;
    $('#inspectionExport').onclick=()=>file('pecos-road-screening.geojson',JSON.stringify(this.exportGeo(),null,2),'application/geo+json');
    $('#inspectionCSV').onclick=()=>this.exportCSV();
    $('#comparisonExport').onclick=()=>this.exportComparison();
    $('#inspectionExport').disabled=$('#inspectionCSV').disabled=!this.features.length;
    $('#comparisonExport').disabled=false;
    $('#inspectionMeta').textContent=this.features.length+' zones · 100 ft bins · '+fmt(data.inferred_mainline_cells)+' interpolated of '+fmt(data.grid_cells)+' mainline cells';
    $('#inspectionPanel').hidden=false;$('#inspectionStatus').textContent='';
    this.render(data.event_index,'limited');
  }
  choose(id,focus=false){
    this.current=this.features.find(x=>x.properties.id===id)||null;
    $('#inspectionSelect').value=this.current?.properties.id||'';
    this.onSelect(this.current,focus);
    this.render(this.index,this.scenario);
  }
  render(index,scenario){
    this.index=index;this.scenario=scenario;
    if(!Number.isInteger(index))return;
    const d=this.data;const local=new Date(d.times[index]).toLocaleTimeString('en-US',{timeZone:'America/Denver',hour:'2-digit',minute:'2-digit',hour12:false});
    $('#comparisonTime').textContent=local+' MDT · same replay time';
    const table=$('#comparisonRows');table.replaceChildren();
    for(const key of d.scenario_order){
      const r=d.scenarios[key],s=r.stats[index];let tr=document.createElement('tr');
      tr.classList.toggle('active',key===scenario);
      let td=document.createElement('td'),b=document.createElement('button');b.type='button';b.textContent=names[key];b.className='case-button';b.setAttribute('aria-pressed',String(key===scenario));b.title=r.capacity+' cfs / inlet (assumed)';b.onclick=()=>this.onScenario(key);
      td.append(b);tr.append(td);
      for(const val of [depth(s.road_max_ft),fmt(s.road_area_over_1ft),depth(r.peak_depth_ft),fmt(r.threshold_sample_minutes)+(r.still_above_at_end?'*':'')]){let t=document.createElement('td');t.textContent=val;tr.append(t)}
      table.append(tr)
    }
    const b=d.scenarios.blocked.stats[index].road_area_over_1ft,o=d.scenarios.open.stats[index].road_area_over_1ft;
    $('#scenarioFinding').textContent=b>0?fmt(b-o)+' ft² less mainline ≥1 ft with open vs blocked ('+Math.round((b-o)/b*100)+'% modeled change).': 'At this time no blocked-case mainline cell reaches 1 ft.';
    const p=this.current?.properties;
    if(!p){$('#inspectionDetail').innerHTML='<p class="sub">Choose a ranked zone or click a numbered screening marker. These are modeled inspection candidates, not work orders.</p>';return}
    const r=p[scenario];
    $('#inspectionDetail').innerHTML='<div class="inspection-id">'+esc(p.id)+' · Rank '+p.rank+'</div><p class="sub">100-ft roadway screening bin · '+esc(p.zone_from_ft)+'–'+esc(p.zone_to_ft)+' ft along local grid</p>'+
      '<div class="inspect-metrics"><div><strong>'+depth(r.frame_depth_ft[index])+'</strong><span>zone max now</span></div><div><strong>'+fmt(r.frame_area_ft2[index])+' ft²</strong><span>area ≥1 ft now</span></div></div>'+
      '<p><b>'+esc(names[scenario])+' case</b> · '+depth(r.peak_depth_ft)+' sampled zone peak · '+fmt(r.threshold_sample_minutes)+' sample-min '+(r.still_above_at_end?'(still ≥1 ft at end)':'')+'</p>'+
      '<p><b>Evidence:</b> '+esc(p.representative_terrain)+' representative cell; '+p.inferred_exposed_cells+' of '+p.exposed_cells_any_scenario+' exposed cells interpolated. E '+p.easting_ft.toFixed(2)+' / N '+p.northing_ft.toFixed(2)+' ftUS.<br>Nearest mapped inlet: '+esc(p.nearest_inlet_id)+' · '+esc(p.nearest_inlet_distance_ft)+' ft away (proximity only).</p>'+
      '<p class="notice">'+esc(p.inspection)+'</p>';
  }
  exportGeo(){
    return {type:'FeatureCollection',name:'Pecos modeled road screening candidates',features:this.features.map(f=>{
      const p=f.properties;let v={...p};for(const k of this.data.scenario_order){let {frame_depth_ft,frame_area_ft2,...metrics}=p[k];delete v[k];for(const [key,val] of Object.entries(metrics))v[k+'_'+key]=val}
      return {type:'Feature',geometry:f.geometry,properties:v}
    })}
  }
  exportCSV(){
    const geo=this.exportGeo(),rows=geo.features.map(f=>({...f.properties,longitude:f.geometry.coordinates[0],latitude:f.geometry.coordinates[1]}));
    if(!rows.length)return;
    const keys=Object.keys(rows[0]),q=v=>{let s=String(v??'');if(typeof v==='string'&&/^[=+\-@]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"'};
    file('pecos-road-screening.csv',[keys.map(q).join(','),...rows.map(r=>keys.map(k=>q(r[k])).join(','))].join('\r\n'),'text/csv;charset=utf-8');
  }
  exportComparison(){
    const {shortlist,...comparison}=this.data;file('pecos-comparison.json',JSON.stringify(comparison,null,2),'application/json')
  }
}
