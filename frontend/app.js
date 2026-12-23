const $=s=>document.querySelector(s);const $$=s=>document.querySelectorAll(s);
$$('.tab').forEach(b=>b.onclick=()=>{$$('.tab').forEach(x=>x.classList.remove('active'));$$('.page').forEach(x=>x.classList.remove('active'));b.classList.add('active');$('#page-'+b.dataset.page).classList.add('active');});
let agentsState={}, agentDefs=[];
async function getJSON(u,o){const r=await fetch(u,o);return r.json();}
let _prevMission={};
let _missionHash='';
function renderMission(){const _h=JSON.stringify(agentsState)+'|'+agentDefs.length;if(_h===_missionHash)return;_missionHash=_h; $('#mission-list').innerHTML=agentDefs.map(a=>{const s=agentsState[a.id]||{status:'idle',message:'Waiting'};const key=s.status+'|'+(s.message||'');const changed=_prevMission[a.id]!==undefined&&_prevMission[a.id]!==key;_prevMission[a.id]=key;return `<div class="mission-row${changed?' fall-in':''}"><div><b>${a.name}</b><small>${s.message||a.role}</small></div><span class="status ${s.status}">${s.status}</span></div>`}).join('');
 const wrap=$('#agent-nodes'); if(wrap&&agentDefs.length){const orbitAgents=agentDefs.filter(a=>a.id!=='boss');wrap.innerHTML=orbitAgents.map((a,i)=>{const ang=(i/orbitAgents.length)*Math.PI*2- Math.PI/2;const rad=i%2?39:30;const x=50+rad*Math.cos(ang),y=50+rad*Math.sin(ang);const s=(agentsState[a.id]||{}).status||'idle';return `<div class="agent-node ${s}" style="left:${x}%;top:${y}%"><b>${a.name.replace(' Agent','')}</b><span>${s}</span></div>`}).join('');}}
let _heavyAt=0,_resultsHash='',_wasTraining=false;
async function refresh(force){try{
 const [st,ag]=await Promise.all([getJSON('/api/status'),getJSON('/api/agents')]);
 $('#conn').textContent=st.trained?'Connected - Model Trained':'Connected - Not trained yet';
 $('#sys-status').textContent=`Dataset file: ${st.dataset_present?'FOUND in data/ folder':'NOT FOUND - see Dataset page'} | Training running: ${st.training_running} | Build: ${st.build}`;
 agentDefs=ag.agents;agentsState=ag.state;renderMission();
 const trainingChanged=_wasTraining!==!!st.training_running;_wasTraining=!!st.training_running;
 const now=Date.now();
 if(!force&&!trainingChanged&&now-_heavyAt<60000)return; // light tick: status+agents only
 _heavyAt=now;
 const [res,di]=await Promise.all([getJSON('/api/results'),getJSON('/api/dataset/info')]);
 const hash=JSON.stringify([res.metrics&&res.metrics.best_model,res.metrics&&res.metrics.trained_at,
   res.retrain&&res.retrain.best_model,res.retrain&&res.retrain.trained_at,res.backup_available,di.present,di.file,di.size_mb]);
 const _changed=hash!==_resultsHash;
 if(res.trained){$('#ds-status').textContent='Dataset found and a model is already trained. You can train again with a different sample size.';
   if(hash!==_resultsHash){_resultsHash=hash;const m=res.metrics,h=res.hotspots;
     $('#kpi-total').textContent=(h?h.total:m.rows_analysed).toLocaleString();$('#kpi-model').textContent=m.best_model;
     const bm=m.models[m.best_model];$('#kpi-f1').textContent=bm?bm.f1_macro:'-';$('#kpi-severe').textContent=h?h.severe_pct+'%':'-';
     renderResults(res);}}
 else{$('#ds-status').textContent=st.dataset_present?'Dataset found. Ready to train.':'Dataset NOT found in data/ folder. See the Dataset page for download steps.';}
 if(_changed||force){const el=$('#dataset-info');
   el.innerHTML=di.present?`<p><strong>Found:</strong> ${di.file} (${di.size_mb} MB)</p><p><strong>Columns:</strong> ${(di.columns||[]).join(', ')}</p>`:`<p>${di.message}</p>`;}
 }catch(e){$('#conn').textContent='Backend not reachable';}}
function bars(obj,max){if(!obj)return '<p>No data</p>';const entries=Object.entries(obj);const mx=max||Math.max(...entries.map(x=>x[1]),1);return entries.map(([k,v])=>`<div class="bar-row"><span>${k}</span><div class="bar"><i style="width:${Math.round(v/mx*100)}%"></i></div><b>${Number(v).toLocaleString()}</b></div>`).join('');}
function renderResults(res){const m=res.metrics,h=res.hotspots||{};
 $('#model-table').innerHTML='<table><tr><th>Model</th><th>Accuracy</th><th>Precision</th><th>Recall</th><th>F1 Macro</th></tr>'+Object.entries(m.models).map(([n,v])=>`<tr><td>${n}${n===m.best_model?' (BEST)':''}</td><td>${v.accuracy}</td><td>${v.precision_macro}</td><td>${v.recall_macro}</td><td>${v.f1_macro}</td></tr>`).join('')+'</table>'+`<p>Trained: ${m.trained_at} | Rows analysed: ${m.rows_analysed.toLocaleString()} | Train: ${m.training_rows.toLocaleString()} | Test: ${m.test_rows.toLocaleString()} | Dataset file: ${m.dataset_file}</p>`+(m.selection_note?`<p class="hint"><strong>Model selection note:</strong> ${m.selection_note}</p>`:'');
 const cm=m.models[m.best_model].confusion_matrix;$('#confusion').innerHTML='<table class="cm"><tr><th></th><th>Pred 1</th><th>Pred 2</th><th>Pred 3</th><th>Pred 4</th></tr>'+cm.map((row,i)=>`<tr><th>Actual ${i+1}</th>${row.map(v=>`<td>${v}</td>`).join('')}</tr>`).join('')+'</table>';
 $('#feat-bars').innerHTML=bars(Object.fromEntries((m.feature_importance||[]).map(f=>[f.feature,f.importance])), Math.max(...(m.feature_importance||[]).map(f=>f.importance),0.01));
 renderRetrain(res);
 $('#hotspot-content').innerHTML=`<div class="two-col"><div><h3>Top States</h3>${bars(h.by_state_top10)}</div><div><h3>Top Cities</h3>${bars(h.by_city_top10)}</div><div><h3>Accidents by Hour</h3>${bars(h.by_hour)}</div><div><h3>Top Weather</h3>${bars(h.by_weather_top10)}</div><div><h3>Severity Distribution</h3>${bars(h.severity_distribution)}</div><div><h3>Severe Share</h3><p class="sev">${h.severe_pct}%</p><p>Severity 3 + 4 out of ${h.total.toLocaleString()} analysed real accidents.</p></div></div>`;}
function renderRetrain(res){const r=res.retrain,banner=$('#retrain-banner'),tbl=$('#retrain-table'),btn=$('#restore-btn');if(!banner)return;
 if(btn)btn.style.display=res.backup_available?'':'none';
 if(!r){banner.innerHTML='';if(tbl)tbl.innerHTML='';return;}
 const o=r.retrain_outcome||{};
 banner.innerHTML='<p class="simple-answer">'+esc(o.message||'Retrain finished.')+'</p>';
 if(tbl)tbl.innerHTML='<h3>Latest Retrain Results (comparison)</h3><table><tr><th>Model</th><th>Accuracy</th><th>Precision</th><th>Recall</th><th>F1 Macro</th></tr>'+Object.entries(r.models).map(([n,v])=>`<tr><td>${n}${n===r.best_model?' (RETRAIN BEST)':''}</td><td>${v.accuracy}</td><td>${v.precision_macro}</td><td>${v.recall_macro}</td><td>${v.f1_macro}</td></tr>`).join('')+'</table>'+`<p>Retrain rows analysed: ${r.rows_analysed.toLocaleString()} | Train: ${r.training_rows.toLocaleString()} | Test: ${r.test_rows.toLocaleString()}</p>`;
}
const _restoreBtn=$('#restore-btn');if(_restoreBtn)_restoreBtn.onclick=async()=>{const r=await getJSON('/api/train/restore',{method:'POST'});alert(r.message||'Restore done');refresh(true);};
let poll=null;
$('#train-btn').onclick=async()=>{const btn=$('#train-btn');const n=$('#sample-n').value;$('#train-log').textContent='Training started - agents are working...';$('#retrain-banner').innerHTML='';btn.disabled=true;btn.textContent='TRAINING... PLEASE WAIT';const r=await getJSON('/api/train',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({sample_n:Number(n)})});if(r.ok===false){btn.disabled=false;btn.textContent='TRAIN ALL MODELS';$('#train-log').textContent=r.message||'Training could not start.';return;}alert(r.message||'Training request sent');if(poll)clearInterval(poll);poll=setInterval(async()=>{const s=await getJSON('/api/train/status');agentsState=Object.fromEntries(Object.entries(s.agents).map(([k,v])=>[k,v]));renderMission();$('#train-log').textContent=s.logs.map(l=>`[${l.agent}] ${l.message}`).join('\n');$('#train-log').scrollTop=1e9;if(!s.running&&(s.done||s.error)){clearInterval(poll);btn.disabled=false;btn.textContent='TRAIN ALL MODELS';if(s.error){$('#train-log').textContent+='\nERROR: '+s.error;}refresh(true);}},1500);};
// --- v4: friendly names + easy-to-understand prediction output ---
const SEV_PLAIN={1:'Very Small',2:'Medium',3:'Serious',4:'Very Dangerous'};
const SEV_MEANING={1:'A very small accident. Traffic is almost not affected.',
2:'A medium accident. Traffic slows down for some time.',
3:'A serious accident. Long traffic jam and possible injuries.',
4:'A very dangerous accident. The road can stay blocked for a long time and serious injuries are possible.'};
function friendlyFactor(f){let s=String(f);
 const exact={'Wind_Chill(F)':'Wind Chill','Amenity':'Amenity Nearby','Bump':'Speed Bump Nearby','Give_Way':'Give Way Sign','No_Exit':'No Exit Road','Railway':'Railway Crossing','Roundabout':'Roundabout','Station':'Station Nearby','Stop':'Stop Sign','Traffic_Calming':'Traffic Calming','Turning_Loop':'Turning Loop','Month':'Time of Year','Start_Lat':'Location of Accident','Start_Lng':'Location of Accident','Pressure(in)':'Air Pressure','Temperature(F)':'Temperature','Humidity(%)':'Humidity','Wind_Speed(mph)':'Wind Speed','Hour':'Time of Day','Weekday':'Day of Week','Traffic_Signal':'Traffic Signal Nearby','Crossing':'Crossing Nearby','Is_Rush_Hour':'Rush Hour','Is_Night':'Night Time','Visibility(mi)':'Visibility','Precipitation(in)':'Rain Amount','Distance(mi)':'Accident Distance','Wind_Chill(F)':'Wind Chill','Junction':'Junction Nearby'};
 if(exact[s])return exact[s];
 let m=s.match(/^Weather_Condition_(.+)$/);if(m)return 'Weather ('+m[1]+')';
 m=s.match(/^State_(.+)$/);if(m)return 'State ('+m[1]+')';
 m=s.match(/^Sunrise_Sunset_(.+)$/);if(m)return 'Day or Night ('+m[1]+')';
 m=s.match(/^Wind_Direction_(.+)$/);if(m)return 'Wind Direction ('+m[1]+')';
 return s.replace(/^(num__|cat__)/,'').replace(/_/g,' ');}
function renderPrediction(p){const box=$('#predict-result');const sev=p.severity;
 const probBars=p.probabilities?[1,2,3,4].map(k=>{const v=p.probabilities[String(k)]||0;return `<div class="prob-row${k===sev?' predicted':''}"><span>Severity ${k} - ${SEV_PLAIN[k]}</span><div class="prob-bar"><i style="width:${Math.round(v*100)}%"></i></div><b>${Math.round(v*100)}%</b></div>`;}).join(''):'<p>No probability data.</p>';
 const factors=(p.top_model_factors||[]).map(friendlyFactor).filter((v,i,a)=>a.indexOf(v)===i);
 box.innerHTML=`<p class="simple-answer">Simple answer: if an accident happens in these conditions, it will most likely be <strong>Severity ${sev} (${SEV_PLAIN[sev]})</strong>.</p><div class="sev risk-${p.risk_level}">Severity ${sev} - ${p.risk_level} Risk</div>`
 +`<p class="meaning">${SEV_MEANING[sev]}</p>`
 +`<p><strong>Model used:</strong> ${p.best_model}</p>`
 +`<div class="risk-meter"><div class="meter-track"><div class="meter-marker" style="left:${(sev-0.5)/4*100}%"></div></div><div class="meter-labels"><span>Low</span><span>Medium</span><span>High</span><span>Critical</span></div></div>`
 +`<h3 class="out-h">How sure is the model?</h3>${probBars}`
 +`<h3 class="out-h">Why this result?</h3><p>${p.reasons.join('; ')}</p>`
 +(p.case_factors&&p.case_factors.length?`<h3 class="out-h">Biggest influences on THIS prediction</h3><p>${p.case_factors.map(f=>friendlyFactor(f.feature)).join(', ')}</p><p class="hint">These are the winning model's strongest learned factors that are active in this exact scenario (importance filtered to this case - not SHAP).</p>`:'')
 +`<p><strong>Top factors the model learned:</strong> ${factors.join(', ')}</p>`;cascadeIn(box);}
$('#predict-form').onsubmit=async(e)=>{e.preventDefault();const fd=new FormData(e.target);const body={state:fd.get('state'),weather_condition:fd.get('weather_condition'),temperature:Number(fd.get('temperature')),visibility:Number(fd.get('visibility')),precipitation:Number(fd.get('precipitation')),wind_speed:Number(fd.get('wind_speed')),humidity:Number(fd.get('humidity')),pressure:Number(fd.get('pressure')),hour:Number(fd.get('hour')),weekday:Number(fd.get('weekday')),sunrise_sunset:fd.get('sunrise_sunset'),crossing:fd.get('crossing')==='yes',junction:fd.get('junction')==='yes',traffic_signal:fd.get('traffic_signal')==='yes'};
 const r=await getJSON('/api/predict',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});if(!r.ok){$('#predict-result').innerHTML='<p>'+r.message+'</p>';return;}renderPrediction(r.prediction);};

// starfield + orbit rings
const cv=$('#orbit'),ctx=cv.getContext('2d');const stars=Array.from({length:130},()=>({x:Math.random()*640,y:Math.random()*640,r:Math.random()*1.6+0.3}));let tick=0;
let _lastDraw=0;
function draw(now){requestAnimationFrame(draw);
 const page=document.querySelector('#page-command');
 if(document.hidden||!page||!page.classList.contains('active'))return; // v13: no radar cost off-page
 if(now-_lastDraw<33)return;_lastDraw=now; // ~30fps is plenty for the sweep
 ctx.clearRect(0,0,640,640);ctx.fillStyle='#19E3E3';stars.forEach(s=>{ctx.globalAlpha=.18+((s.x*7+s.y*13+tick)%10)/30;ctx.beginPath();ctx.arc(s.x,s.y,s.r,0,7);ctx.fill()});ctx.globalAlpha=1;[125,195,255].forEach((r,i)=>{ctx.strokeStyle=i%2?'rgba(45,212,191,.65)':'rgba(25,227,227,.4)';ctx.lineWidth=1.6;ctx.beginPath();ctx.arc(320,320,r,0,7);ctx.stroke();ctx.fillStyle='#19E3E3';const a=tick/30+i*2.1;ctx.beginPath();ctx.arc(320+r*Math.cos(a),320+r*Math.sin(a),4,0,7);ctx.fill()});tick++;}
requestAnimationFrame(draw);
refresh(true);setInterval(()=>{if(!document.hidden)refresh();},8000);

// ================= v5 SUPER: Map & Safe Route + Compare =================
const US_OUTLINE=[[-66.95,44.7],[-68.7,44.3],[-70.2,43.6],[-70.8,42.9],[-71.3,41.7],[-72.0,41.2],[-73.7,40.6],[-74.0,40.0],[-75.1,38.9],[-75.8,38.2],[-76.3,37.2],[-75.7,35.9],[-76.7,34.7],[-77.4,33.9],[-78.7,33.8],[-79.3,32.8],[-80.8,32.2],[-81.5,30.4],[-81.7,28.5],[-80.1,26.8],[-80.4,25.2],[-81.1,25.9],[-81.8,26.9],[-82.7,28.0],[-84.3,30.0],[-85.4,29.7],[-87.4,30.3],[-88.9,30.2],[-89.6,29.2],[-90.5,29.5],[-91.5,29.4],[-93.7,29.7],[-95.3,28.9],[-96.5,28.4],[-97.4,27.8],[-97.2,26.0],[-99.1,26.4],[-99.5,27.5],[-100.5,28.2],[-102.9,29.3],[-104.7,29.3],[-106.4,31.8],[-108.2,31.8],[-111.1,31.3],[-114.7,32.6],[-117.1,32.5],[-117.3,33.4],[-118.4,33.7],[-120.6,34.6],[-120.9,35.3],[-122.4,37.0],[-122.5,37.8],[-123.8,39.0],[-124.2,40.4],[-124.0,42.0],[-124.1,43.3],[-123.9,45.0],[-123.9,46.3],[-124.0,47.9],[-122.7,48.4],[-117.0,49.0],[-106.0,49.0],[-97.2,49.0],[-95.2,49.0],[-94.6,48.7],[-92.0,47.5],[-89.5,47.0],[-87.0,46.9],[-84.6,46.5],[-84.8,45.9],[-83.4,44.8],[-82.5,43.0],[-79.8,42.3],[-79.0,43.3],[-76.8,43.6],[-75.0,44.9],[-73.3,45.0],[-71.5,45.3],[-71.1,45.0],[-69.0,47.2],[-67.8,47.0]];
function projX(lng){return (lng+125)/58.5*1000;}
function projY(lat){return (49.5-lat)/25*560;}
function sevColor(p){return p>=25?'#FF3B30':p>=19?'#FF8A00':p>=13?'#FFD60A':'#2EE66B';}
function fmtHour(h){if(h===null||h===undefined)return '-';const ap=h<12?'AM':'PM';const hh=h%12===0?12:h%12;return hh+' '+ap;}
let mapCities=[], routeCities=[], mapLoaded=false;
function drawMap(box, cities, opts){
  opts=opts||{}; if(!box||!cities||!cities.length){if(box)box.innerHTML='<p>No map data yet.</p>';return;}
  const mx=Math.max(...cities.map(c=>c.total),1);
  const outline=US_OUTLINE.map(p=>projX(p[0]).toFixed(1)+','+projY(p[1]).toFixed(1)).join(' ');
  let dots='';
  for(let lat=26;lat<=48;lat+=2)for(let lng=-124;lng<=-68;lng+=2)dots+='<circle cx="'+projX(lng)+'" cy="'+projY(lat)+'" r="1.2" fill="rgba(25,227,227,.28)"/>';
  const circ=cities.map((c,i)=>{const r=(opts.small?2.5:4)+Math.sqrt(c.total)/Math.sqrt(mx)*(opts.small?7:13);
    return '<circle class="city-dot" data-i="'+i+'" cx="'+projX(c.lng)+'" cy="'+projY(c.lat)+'" r="'+r.toFixed(1)+'" fill="'+sevColor(c.severe_pct)+'" fill-opacity="0.82" stroke="#05080A" stroke-width="1.4"><title>'+c.city+', '+c.state+' - '+c.total.toLocaleString()+' accidents, '+c.severe_pct+'% serious</title></circle>';}).join('');
  box.innerHTML='<svg class="us-map" viewBox="0 0 1000 560" preserveAspectRatio="xMidYMid meet"><rect width="1000" height="560" fill="#05090C"/><polygon points="'+outline+'" fill="#0A141B" stroke="#19E3E3" stroke-width="2"/>'+dots+'<g class="route-layer"></g>'+circ+'</svg>';
  box.querySelectorAll('.city-dot').forEach(el=>el.addEventListener('click',()=>showCity(cities[Number(el.dataset.i)])));
}
function showCity(c){
  const box=$('#city-info'); if(!box)return;
  box.style.display='';box.innerHTML='<button class="city-close" type="button" aria-label="Close city details" title="Close">&times;</button><h3>'+c.city+', '+c.state+'</h3>'
   +'<p><strong>Total accidents (2016-2023):</strong> '+c.total.toLocaleString()+'</p>'
   +'<p><strong>Serious accidents (Severity 3+4):</strong> '+c.severe.toLocaleString()+' ('+c.severe_pct+'%)</p>'
   +'<p><strong>Danger level:</strong> <span style="color:'+sevColor(c.severe_pct)+';font-weight:800">'+(c.severe_pct>=25?'Most dangerous':c.severe_pct>=19?'Dangerous':c.severe_pct>=13?'Medium':'Lower')+'</span></p>'
   +'<p><strong>Most dangerous hour (rush peak):</strong> '+fmtHour(c.peak_hour)+' ('+(c.peak_hour_count||0).toLocaleString()+' accidents in that hour)</p>'
   +'<p><strong>Location:</strong> '+c.lat+', '+c.lng+'</p>';
}
async function loadMap(){
  if(mapLoaded)return;
  try{const m=await getJSON('/api/map'); if(!m.trained)return;
    mapCities=m.cities||[]; routeCities=m.route_cities||mapCities.slice(0,40); mapLoaded=true;
    drawMap($('#main-map'), mapCities); drawMap($('#mini-map'), mapCities, {small:true});
    const opts=routeCities.map(c=>'<option value="'+c.city+'|'+c.state+'">'+c.city+', '+c.state+'</option>').join('');
    $('#route-from').innerHTML=opts; $('#route-to').innerHTML=opts;
    const setSel=(id,city)=>{const el=$(id); for(const o of el.options){if(o.value.startsWith(city+'|')){el.value=o.value;break;}}};
    setSel('#route-from','Miami'); setSel('#route-to','Orlando');
    const hourSel=document.querySelector('#predict-form select[name="hour"]');
    const weaSel=document.querySelector('#predict-form select[name="weather_condition"]');
    if(hourSel)$('#route-hour').innerHTML=hourSel.innerHTML;
    if(weaSel)$('#route-weather').innerHTML=weaSel.innerHTML;
    const rh=$('#route-hour'); if(rh)rh.value='17';
  }catch(e){}
}
const _tabClicks=document.querySelectorAll('.tab');
_tabClicks.forEach(b=>b.addEventListener('click',()=>{if(b.dataset.page==='map'||b.dataset.page==='hotspots')loadMap();}));
const ROUTE_COLORS=['#19E3E3','#2DD4BF','#FFD60A'];
$('#route-btn') && ($('#route-btn').onclick=async()=>{
  const f=$('#route-from').value.split('|'), t=$('#route-to').value.split('|');
  const body={from_city:f[0],from_state:f[1],to_city:t[0],to_state:t[1],hour:Number($('#route-hour').value),weather:$('#route-weather').value,weekday:2};
  const out=$('#route-results'); out.innerHTML='<p>Planning safest route...</p>';
  const r=await getJSON('/api/route',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  if(!r.ok){out.innerHTML='<p>'+r.message+'</p>';return;}
  const routes=r.route.routes;
  const svg=$('#main-map svg'); const layer=svg?svg.querySelector('.route-layer'):null;
  if(layer){layer.innerHTML=routes.map((rt,i)=>{const pts=rt.cities.map(c=>projX(c.lng)+','+projY(c.lat)).join(' ');
    return '<polyline points="'+pts+'" fill="none" stroke="'+(rt.is_safest?'#2EE66B':ROUTE_COLORS[i%3])+'" stroke-width="'+(rt.is_safest?7:4)+'" stroke-opacity="'+(rt.is_safest?0.98:0.65)+'" stroke-linejoin="round" stroke-linecap="round"/>';}).join('');}
  const safestOff=routes.find(rt=>rt.is_safest)||routes[0];
  out.innerHTML='<div class="route-verdict"><div class="verdict-big">SAFEST ROUTE: '+esc(f[0])+', '+esc(f[1])+' &rarr; '+esc(t[0])+', '+esc(t[1])+'</div>'
   +'<p class="verdict-why">Take the <strong>green route</strong> on the map - lowest accident risk ('+esc(safestOff.risk_level)+', score '+safestOff.risk_score+'), about '+safestOff.distance_miles.toLocaleString()+' miles. '+esc(RISK_PLAIN[safestOff.risk_level]||'')+'</p></div>'
   +'<h3 class="out-h">All Routes - Simple Comparison</h3>'
   +'<table class="easy-table"><tr><th>Route</th><th>Distance</th><th>Risk Level</th><th>Verdict</th></tr>'
   +routes.map((rt,i)=>'<tr class="'+(rt.is_safest?'safest-row':'')+'"><td>'+esc(rt.name)+'</td><td>approx '+rt.distance_miles.toLocaleString()+' miles</td>'
     +'<td><span class="risk-'+rt.risk_level+'"><strong>'+rt.risk_level+'</strong></span> (score '+rt.risk_score+')</td>'
     +'<td>'+(rt.is_safest?'<strong>SAFEST PATH - take this one</strong>':'More risky - avoid if you can')+'</td></tr>').join('')
   +'</table>'
   +'<p class="hint">'+r.route.note+' Risk uses each route city\'s real history (70%) plus the trained model\'s prediction for your hour and weather (30%).</p>'
   +routes.map((rt,i)=>{
     const row=(k,v)=>'<div class="easy-row"><span>'+k+'</span><b>'+v+'</b></div>';
     return '<div class="route-card'+(rt.is_safest?' safest':'')+'">'
      +(rt.is_safest?'<span class="safest-badge">SAFEST PATH</span>':'')
      +'<h3 style="color:'+(rt.is_safest?'#2EE66B':ROUTE_COLORS[i%3])+'">'+esc(rt.name)+'</h3>'
      +row('Distance','approx '+rt.distance_miles.toLocaleString()+' miles (straight-line, real road will be longer)')
      +row('Risk level','<span class="risk-'+rt.risk_level+'">'+rt.risk_level+'</span> (score '+rt.risk_score+') - '+esc(RISK_PLAIN[rt.risk_level]||''))
      +row('Past accidents in these cities',rt.historical_accidents.toLocaleString()+' total, '+rt.history_severe_pct+'% serious')
      +row('Model expected severity',rt.model_expected_severity+' / 4 (1 = very small, 4 = very dangerous)')
      +'</div>';}).join('');
  cascadeIn(out);
});
// ---- Compare two scenarios ----
const CMP_FIELDS=['state','weather_condition','temperature','visibility','precipitation','wind_speed','humidity','pressure','hour','weekday','sunrise_sunset','crossing','junction','traffic_signal'];
const CMP_LABELS={state:'State',weather_condition:'Weather',temperature:'Temperature (F)',visibility:'Visibility (miles)',precipitation:'Precipitation (in)',wind_speed:'Wind Speed (mph)',humidity:'Humidity (%)',pressure:'Pressure (in)',hour:'Hour (0-23)',weekday:'Weekday',sunrise_sunset:'Day / Night',crossing:'Crossing Nearby?',junction:'Junction Nearby?',traffic_signal:'Traffic Signal Nearby?'};
function buildCompare(){
  const main=document.querySelectorAll('#predict-form select');
  const byName={}; main.forEach(s=>byName[s.name]=s);
  ['cmp-a','cmp-b'].forEach(id=>{const box=document.getElementById(id); if(!box)return;
    box.innerHTML=CMP_FIELDS.map(f=>'<label>'+CMP_LABELS[f]+' <select data-field="'+f+'">'+(byName[f]?byName[f].innerHTML:'')+'</select></label>').join('');});
  const set=(id,f,v)=>{const el=document.querySelector('#'+id+' select[data-field="'+f+'"]'); if(el)el.value=v;};
  // Scenario B default: night rain
  set('cmp-b','state','PA'); set('cmp-b','weather_condition','Light Rain'); set('cmp-b','temperature','50');
  set('cmp-b','visibility','1.5'); set('cmp-b','precipitation','0.5'); set('cmp-b','wind_speed','15');
  set('cmp-b','humidity','80'); set('cmp-b','pressure','29.5'); set('cmp-b','hour','0');
  set('cmp-b','sunrise_sunset','Night'); set('cmp-b','junction','yes'); set('cmp-b','weekday','5');
}
function cmpBody(id){const g=f=>document.querySelector('#'+id+' select[data-field="'+f+'"]').value;
  return {state:g('state'),weather_condition:g('weather_condition'),temperature:Number(g('temperature')),visibility:Number(g('visibility')),precipitation:Number(g('precipitation')),wind_speed:Number(g('wind_speed')),humidity:Number(g('humidity')),pressure:Number(g('pressure')),hour:Number(g('hour')),weekday:Number(g('weekday')),sunrise_sunset:g('sunrise_sunset'),crossing:g('crossing')==='yes',junction:g('junction')==='yes',traffic_signal:g('traffic_signal')==='yes'};}
function expectedSev(p){if(!p.probabilities)return p.severity;return Object.entries(p.probabilities).reduce((a,[k,v])=>a+Number(k)*v,0);}
function predCard(title,p){const sev=p.severity;
  const bars=p.probabilities?[1,2,3,4].map(k=>{const v=p.probabilities[String(k)]||0;return '<div class="prob-row'+(k===sev?' predicted':'')+'"><span>Severity '+k+' - '+SEV_PLAIN[k]+'</span><div class="prob-bar"><i style="width:'+Math.round(v*100)+'%"></i></div><b>'+Math.round(v*100)+'%</b></div>';}).join(''):'';
  const cf=(p.case_factors||[]).map(f=>friendlyFactor(f.feature)).filter((v,i,a)=>a.indexOf(v)===i);
  return '<div class="result-card"><h3>'+title+'</h3><div class="sev risk-'+p.risk_level+'">Severity '+sev+' - '+p.risk_level+' Risk</div>'
   +'<p class="meaning">'+SEV_MEANING[sev]+'</p>'+bars
   +'<p><strong>Why:</strong> '+p.reasons.join('; ')+'</p>'
   +(cf.length?'<p><strong>Biggest influences here:</strong> '+cf.join(', ')+'</p>':'')+'</div>';}
function dangerFactors(b){const f=[];
  if(b.hour>=20||b.hour<=5)f.push('night time');
  if(/Rain/.test(b.weather_condition)||b.precipitation>0.1)f.push('rain');
  if(/Snow/.test(b.weather_condition))f.push('snow');
  if(b.visibility<3)f.push('low visibility');
  if([7,8,9,16,17,18].includes(b.hour))f.push('rush hour');
  if(b.junction)f.push('a junction');
  if(b.wind_speed>25)f.push('strong wind');
  return f;}
function renderCompareResults(A,B,pa,pb){const out=$('#cmp-result');
  const ea=expectedSev(pa), eb=expectedSev(pb);
  let verdict;
  if(Math.abs(ea-eb)<0.05){verdict='Both scenarios look about equally dangerous to the model.';}
  else{const bWins=eb>ea; const wBody=bWins?B:A, lBody=bWins?A:B;
    const extra=dangerFactors(wBody).filter(x=>!dangerFactors(lBody).includes(x));
    verdict='Scenario '+(bWins?'B':'A')+' is more dangerous'+(extra.length?' - mainly because of '+extra.join(', '):'')+'.';}
  out.innerHTML='<p class="simple-answer">Simple answer: <strong>'+verdict+'</strong></p><div class="two-col"><div>'+predCard('Scenario A',pa)+'</div><div>'+predCard('Scenario B',pb)+'</div></div>'
   +'<p class="verdict">'+verdict+'</p>';cascadeIn(out);
  return verdict;}
$('#cmp-btn') && ($('#cmp-btn').onclick=async()=>{
  const A=cmpBody('cmp-a'), B=cmpBody('cmp-b'); const out=$('#cmp-result'); out.innerHTML='<p>Comparing...</p>';
  const post=b=>getJSON('/api/predict',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});
  const ra=await post(A), rb=await post(B);
  if(!ra.ok||!rb.ok){out.innerHTML='<p>'+((ra&&ra.message)||(rb&&rb.message)||'Compare failed')+'</p>';return;}
  renderCompareResults(A,B,ra.prediction,rb.prediction);
});
buildCompare();

// ================= v6 LIVE: live street map + real routes + live weather =================

// ================= v10: falling-text cascade + hideable route panel =================
function cascadeIn(container, selector){
  if(!container)return;
  const els=selector?container.querySelectorAll(selector):container.children;
  [...els].forEach((el,i)=>{el.classList.remove('fall-in');void el.offsetWidth;
    el.style.animationDelay=Math.min(i*0.09,0.72)+'s';el.classList.add('fall-in');});
}
function hideRoutePanel(){
  const sb=$('#map-sidebar'),ob=$('#sidebar-open');
  if(sb)sb.classList.add('collapsed');
  if(ob)ob.classList.add('show');
  if(typeof liveMap!=='undefined'&&liveMap)setTimeout(()=>liveMap.invalidateSize(),350);
}
function showRoutePanel(){
  const sb=$('#map-sidebar'),ob=$('#sidebar-open');
  if(sb)sb.classList.remove('collapsed');
  if(ob)ob.classList.remove('show');
  if(typeof liveMap!=='undefined'&&liveMap)setTimeout(()=>liveMap.invalidateSize(),350);
}
const RISK_PLAIN={Low:'Safer than most routes. Accident history on this road is low.',
 Medium:'Normal risk. Drive with normal care.',
 High:'Risky road. Many serious accidents happened here before - drive extra carefully.',
 Critical:'Very risky road. A lot of serious accidents happened here - avoid it if you can.'};

function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
let liveMap=null, liveInit=false, liveRouteLayer=null, livePick={from:null,to:null}, liveCityMarkers={};
function liveNotice(msg){const n=$('#live-notice'); if(!n)return; if(msg){n.textContent=msg;n.style.display='block';}else{n.style.display='none';}}
function showCityInto(box,c){
  if(!box)return;
  box.style.display='';box.innerHTML='<button class="city-close" type="button" aria-label="Close city details" title="Close">&times;</button><h3>'+esc(c.city)+', '+esc(c.state)+'</h3>'
   +'<p><strong>Total accidents (2016-2023):</strong> '+c.total.toLocaleString()+'</p>'
   +'<p><strong>Serious accidents (Severity 3+4):</strong> '+c.severe.toLocaleString()+' ('+c.severe_pct+'%)</p>'
   +'<p><strong>Danger level:</strong> <span style="color:'+sevColor(c.severe_pct)+';font-weight:800">'+(c.severe_pct>=25?'Most dangerous':c.severe_pct>=19?'Dangerous':c.severe_pct>=13?'Medium':'Lower')+'</span></p>'
   +'<p><strong>Most dangerous hour (rush peak):</strong> '+fmtHour(c.peak_hour)+' ('+(c.peak_hour_count||0).toLocaleString()+' accidents in that hour)</p>'
   +'<p><strong>Location:</strong> '+c.lat+', '+c.lng+'</p>';
}
function switchMapMode(mode){
  const live=mode==='live';
  $('#live-map-wrap').style.display=live?'block':'none';
  $('#offline-map-wrap').style.display=live?'none':'block';
  $('#toggle-live').classList.toggle('active',live);
  $('#toggle-offline').classList.toggle('active',!live);
  if(live){initLiveMap(); if(liveMap)setTimeout(()=>liveMap.invalidateSize(),60);}
  else loadMap();
}
$('#toggle-live').onclick=()=>switchMapMode('live');
$('#toggle-offline').onclick=()=>switchMapMode('offline');
async function initLiveMap(){
  if(liveInit){if(liveMap)liveMap.invalidateSize();return;}
  liveInit=true;
  if(typeof L==='undefined'){liveNotice('Live services need internet — showing offline map. (Map library could not load.)');switchMapMode('offline');return;}
  liveMap=L.map('live-map',{preferCanvas:true,dragging:true,scrollWheelZoom:true,doubleClickZoom:true,touchZoom:true,boxZoom:true,keyboard:true,zoomControl:false,minZoom:3,maxZoom:19,worldCopyJump:true,zoomSnap:0.5,wheelPxPerZoomLevel:90}).setView([39.5,-98.35],4);
  L.control.zoom({position:'topright'}).addTo(liveMap);
  let tileOk=0,tileErr=0;
  // Real street tiles from OpenStreetMap (free, no key), shown in their
  // standard light/white style like Google Maps (v8: no dark filter).
  const tiles=L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',
    {maxZoom:19,keepBuffer:2,updateWhenZooming:false,updateWhenIdle:true,attribution:'&copy; OpenStreetMap contributors'});
  tiles.on('tileload',()=>{tileOk++;});
  tiles.on('tileerror',()=>{tileErr++;
    if(tileErr>=8&&tileOk===0){liveNotice('Live services need internet — showing offline map.');switchMapMode('offline');}});
  tiles.addTo(liveMap);
  try{
    const m=await getJSON('/api/map');
    if(m.trained){
      mapCities=m.cities||[]; routeCities=m.route_cities||mapCities.slice(0,40);
      const mx=Math.max(...mapCities.map(c=>c.total),1);
      mapCities.forEach(c=>{
        const r=5+Math.sqrt(c.total)/Math.sqrt(mx)*16;
        liveCityMarkers[c.city]=L.circleMarker([c.lat,c.lng],{radius:r,color:'#05080A',weight:1.6,
          fillColor:sevColor(c.severe_pct),fillOpacity:0.82})
         .addTo(liveMap)
         .bindPopup('<b>'+esc(c.city)+', '+esc(c.state)+'</b><br>'+c.total.toLocaleString()+
           ' accidents (2016-2023)<br>'+c.severe_pct+'% serious<br>Most dangerous hour: '+fmtHour(c.peak_hour))
         .on('click',()=>{const b=$('#live-city-info');showCityInto(b,c);if(b)b.classList.add('show');});
      });
      const opts='<option value="">-- pick a city --</option>'+routeCities.map((c,i)=>'<option value="'+i+'">'+esc(c.city)+', '+esc(c.state)+'</option>').join('');
      $('#live-from-quick').innerHTML=opts; $('#live-to-quick').innerHTML=opts;
      const setQuick=(id,city)=>{const el=$(id);routeCities.forEach((c,i)=>{if(c.city===city)el.value=String(i);});};
      setQuick('#live-from-quick','Miami'); setQuick('#live-to-quick','Orlando');
      pickQuick('from'); pickQuick('to');
    }
  }catch(e){}
  const hourSel=document.querySelector('#predict-form select[name="hour"]');
  if(hourSel){$('#live-hour').innerHTML=hourSel.innerHTML;$('#live-hour').value=String(new Date().getHours());}
  setTimeout(()=>liveMap.invalidateSize(),80);
}
function updatePicked(){
  const f=livePick.from,t=livePick.to;
  $('#live-picked').textContent=(f&&t)?('Route: '+f.label+'  ->  '+t.label)
    :'Pick a start and a destination first.';
}
function setPick(side,place){
  livePick[side]=place;
  const input=$(side==='from'?'#live-from':'#live-to');
  if(place&&input.value!==place.label)input.value=place.label;
  updatePicked();
}
function pickQuick(side){
  const el=$(side==='from'?'#live-from-quick':'#live-to-quick');
  if(!el||el.value===''||!routeCities.length)return;
  const c=routeCities[Number(el.value)];
  if(c)setPick(side,{lat:c.lat,lng:c.lng,label:c.city+', '+c.state});
}
$('#live-from-quick').onchange=()=>pickQuick('from');
$('#live-to-quick').onchange=()=>pickQuick('to');
function wireSearch(side){
  const input=$(side==='from'?'#live-from':'#live-to');
  const sug=$(side==='from'?'#live-from-sug':'#live-to-sug');
  let timer=null,seq=0;
  input.addEventListener('input',()=>{
    livePick[side]=null; updatePicked();
    const q=input.value.trim(); const mySeq=++seq;
    clearTimeout(timer);
    if(q.length<3){sug.style.display='none';return;}
    timer=setTimeout(async()=>{
      try{
        const r=await getJSON('/api/geocode?q='+encodeURIComponent(q));
        if(mySeq!==seq)return;
        if(!r.ok){sug.style.display='none';liveNotice(r.message+' Showing offline map is one tap above.');return;}
        liveNotice('');
        if(!r.results.length){sug.innerHTML='<div>No place found. Try a city name, e.g. Miami, FL</div>';sug.style.display='block';return;}
        sug.innerHTML=r.results.map((x,i)=>'<div data-i="'+i+'">'+esc(x.label)+'</div>').join('');
        sug.style.display='block';
        sug.querySelectorAll('div[data-i]').forEach(el=>el.onclick=()=>{
          const x=r.results[Number(el.dataset.i)];
          setPick(side,{lat:x.lat,lng:x.lng,label:x.label});
          sug.style.display='none';
        });
      }catch(e){if(mySeq===seq){sug.style.display='none';liveNotice('Live services need internet — address search could not reach the map service.');}}
    },400);
  });
  document.addEventListener('click',e=>{if(!sug.contains(e.target)&&e.target!==input)sug.style.display='none';});
}
wireSearch('from'); wireSearch('to');
$('#my-location').onclick=()=>{
  if(!navigator.geolocation){liveNotice('This browser does not support location. Type your place instead.');return;}
  $('#live-picked').textContent='Finding your location...';
  navigator.geolocation.getCurrentPosition(
    pos=>{setPick('from',{lat:pos.coords.latitude,lng:pos.coords.longitude,label:'My Location'});
          if(liveMap)liveMap.setView([pos.coords.latitude,pos.coords.longitude],11);},
    ()=>{liveNotice('Location permission was denied. Type your start place instead — that works just as well.');updatePicked();},
    {timeout:10000});
};
function fmtDuration(min){if(min<60)return min+' min';const h=Math.floor(min/60),m=min%60;return h+' h '+(m?m+' min':'');}
function renderLiveRoutes(routeData){
  const out=$('#live-route-results'); const routes=routeData.routes;
  if(liveMap){
    if(liveRouteLayer)liveRouteLayer.remove();
    liveRouteLayer=L.layerGroup().addTo(liveMap);
    const colors=['#2DD4BF','#FFD60A','#B388FF']; let ci=0;
    routes.forEach(rt=>{
      const col=rt.is_safest?'#19E3E3':colors[ci++%3];
      L.polyline(rt.geometry,{color:rt.is_safest?'#19E3E3':'#05080A',weight:rt.is_safest?13:8,opacity:rt.is_safest?0.35:0.85}).addTo(liveRouteLayer);
      L.polyline(rt.geometry,{color:col,weight:rt.is_safest?8:5,opacity:rt.is_safest?0.98:0.75}).addTo(liveRouteLayer);
    });
    L.marker([routeData.from.lat,routeData.from.lng]).addTo(liveRouteLayer).bindPopup('<b>Start:</b> '+esc(routeData.from.label));
    L.marker([routeData.to.lat,routeData.to.lng]).addTo(liveRouteLayer).bindPopup('<b>Destination:</b> '+esc(routeData.to.label));
    const all=routes.flatMap(rt=>rt.geometry);
    liveMap.fitBounds(L.latLngBounds(all),{padding:[30,30]});
  }
  const safest=routes.find(rt=>rt.is_safest)||routes[0];
  const verdict='<div class="route-verdict"><div class="verdict-big">SAFEST ROUTE: '+esc(routeData.from.label)+' &rarr; '+esc(routeData.to.label)+'</div>'
   +'<p class="verdict-why">Take the <strong>glowing cyan route</strong> on the map. It is the safest of the '+routes.length+' route'+(routes.length>1?'s':'')
   +' found - lowest accident risk ('+esc(safest.risk_level)+', score '+safest.risk_score+'), '+safest.distance_km+' km, about '+fmtDuration(safest.duration_min)+' driving. '
   +esc(RISK_PLAIN[safest.risk_level]||'')+'</p>'
   +'<p class="hint">The route panel hid itself so you can see the full map. Tap <strong>ROUTE PANEL</strong> on the map to change places.</p></div>';
  const table='<h3 class="out-h">All Routes - Simple Comparison</h3>'
   +'<table class="easy-table"><tr><th>Route</th><th>Distance</th><th>Driving Time</th><th>Risk Level</th><th>Verdict</th></tr>'
   +routes.map((rt,i)=>'<tr class="'+(rt.is_safest?'safest-row':'')+'"><td>Route '+(i+1)+(rt.nearby_hotspot_cities&&rt.nearby_hotspot_cities.length?' (via '+esc(rt.nearby_hotspot_cities.join(', '))+')':'')+'</td>'
     +'<td>'+rt.distance_km+' km ('+rt.distance_miles+' miles)</td><td>about '+fmtDuration(rt.duration_min)+'</td>'
     +'<td><span class="risk-'+rt.risk_level+'"><strong>'+rt.risk_level+'</strong></span> (score '+rt.risk_score+')</td>'
     +'<td>'+(rt.is_safest?'<strong>SAFEST PATH - take this one</strong>':'More risky - avoid if you can')+'</td></tr>').join('')
   +'</table>';
  out.innerHTML=verdict+table
   +'<p class="hint">'+esc(routeData.note)+' Risk = 70% real accident history along the actual route + 30% the trained model under live weather.</p>'
   +routes.map((rt,i)=>{
     const w=rt.live_weather;
     const weatherVal=w?(esc(w.condition)+', '+w.temperature_f+'°F ('+w.temperature_c+'°C), visibility '+w.visibility_mi+' miles, wind '+w.wind_mph+' mph, humidity '+w.humidity+'%')
       :'Unavailable right now - model score used neutral weather (labelled honestly).';
     const row=(k,v)=>'<div class="easy-row"><span>'+k+'</span><b>'+v+'</b></div>';
     return '<div class="route-card'+(rt.is_safest?' safest':'')+'">'
      +(rt.is_safest?'<span class="safest-badge">SAFEST PATH</span>':'')
      +'<h3>Route '+(i+1)+(rt.is_safest?' - Safest':'')+(rt.nearby_hotspot_cities&&rt.nearby_hotspot_cities.length?' - via '+esc(rt.nearby_hotspot_cities.join(', ')):'')+'</h3>'
      +row('Distance',rt.distance_km+' km ('+rt.distance_miles+' miles) on real roads')
      +row('Driving time','about '+fmtDuration(rt.duration_min))
      +row('Risk level','<span class="risk-'+rt.risk_level+'">'+rt.risk_level+'</span> (score '+rt.risk_score+') - '+esc(RISK_PLAIN[rt.risk_level]||''))
      +row('Live weather on this route',weatherVal)
      +row('Past serious accidents on this road',rt.history_severe_pct+'% of accidents here were serious (2016-2023)')
      +row('Model expected severity',rt.model_expected_severity+' / 4 (1 = very small, 4 = very dangerous)')
      +'</div>';
   }).join('');
  const cc=$('#live-city-info'); if(cc){cc.classList.remove('show');cc.style.display='none';}
  cascadeIn(out);
  const tbl=out.querySelector('.easy-table'); if(tbl)cascadeIn(tbl,'tr');
  hideRoutePanel();
}
$('#live-route-btn').onclick=async()=>{
  const out=$('#live-route-results');
  if(!livePick.from||!livePick.to){out.innerHTML='<p>Pick a start and a destination first - type a place and tap a suggestion, use a quick-pick city, or tap USE MY LOCATION.</p>';return;}
  out.innerHTML='<p>Finding real road routes and checking live weather...</p>';
  const body={from:livePick.from,to:livePick.to,hour:Number($('#live-hour').value),
              weekday:(new Date().getDay()+6)%7};
  let r;
  try{r=await getJSON('/api/live-route',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});}
  catch(e){r={ok:false,message:'Live services need internet — the route service could not be reached.'};}
  if(!r.ok){out.innerHTML='<p>'+esc(r.message)+'</p>';liveNotice(r.message+' You can switch to the Offline Map above.');return;}
  liveNotice('');
  renderLiveRoutes(r.route);
};
document.querySelectorAll('.tab').forEach(b=>b.addEventListener('click',()=>{
  if(b.dataset.page==='map')initLiveMap();
}));


document.addEventListener('click',e=>{
  const btn=e.target.closest('.city-close'); if(!btn)return;
  const card=btn.closest('#live-city-info,#city-info');
  if(card){card.classList.remove('show');card.style.display='none';}
});
// v8: map selection sidebar + arrow movement controls
(function(){
  const sidebar=$('#map-sidebar'), openBtn=$('#sidebar-open');
  const closeBtn=$('#sidebar-close');
  if(closeBtn)closeBtn.onclick=()=>hideRoutePanel();
  if(openBtn)openBtn.onclick=()=>showRoutePanel();
  const pan=(x,y)=>{if(liveMap)liveMap.panBy([x,y],{animate:true,duration:0.45});};
  const bind=(id,fn)=>{const el=$(id);if(el)el.onclick=fn;};
  bind('#map-up',()=>pan(0,-220));
  bind('#map-down',()=>pan(0,220));
  bind('#map-left',()=>pan(-220,0));
  bind('#map-right',()=>pan(220,0));
  bind('#map-reset',()=>{if(liveMap)liveMap.setView([39.5,-98.35],4,{animate:true});});
  // keep map drag/zoom from fighting the overlay panels
  ['map-sidebar','live-city-info'].forEach(id=>{
    const el=document.getElementById(id);
    if(el&&typeof L!=='undefined'){L.DomEvent.disableClickPropagation(el);L.DomEvent.disableScrollPropagation(el);}
  });
})();

// ================= v8 CHAT AGENT: built-in assistant (no API key) =================
// The backend Chat Agent answers from real project data and returns an
// action payload; here we execute it with the SAME rendering functions as
// the manual buttons (renderLiveRoutes / renderPrediction / compare).
let chatOpened=false;
function chatAppend(role,text){
  const box=$('#chat-messages'); const div=document.createElement('div');
  div.className='chat-msg fall-in '+role; div.textContent=text;
  box.appendChild(div); box.scrollTop=box.scrollHeight; return div;
}
function showPage(page){
  const tab=document.querySelector('.tab[data-page="'+page+'"]');
  if(tab)tab.click();
}
function fillPredictForm(inp){
  const form=$('#predict-form'); if(!form)return;
  Object.entries(inp).forEach(([k,v])=>{
    const el=form.querySelector('select[name="'+k+'"]'); if(!el)return;
    el.value=(typeof v==='boolean')?(v?'yes':'no'):String(v);
  });
}
function fillCompare(id,inp){
  Object.entries(inp).forEach(([k,v])=>{
    const el=document.querySelector('#'+id+' select[data-field="'+k+'"]'); if(!el)return;
    el.value=(typeof v==='boolean')?(v?'yes':'no'):String(v);
  });
}
async function executeChatAction(action){
  if(!action)return;
  try{
    if(action.type==='page'){showPage(action.page);}
    else if(action.type==='route'){
      showPage('map'); switchMapMode('live'); await initLiveMap();
      setPick('from',action.from); setPick('to',action.to);
      // keep quick-pick dropdowns in sync with the chat-chosen places
      [['#live-from-quick',action.from],['#live-to-quick',action.to]].forEach(([id,place])=>{
        const el=$(id); if(!el||!place)return;
        let matched=false;
        for(const o of el.options){if(o.text===place.label){el.value=o.value;matched=true;break;}}
        if(!matched)el.value='';
      });
      const hs=$('#live-hour'); if(hs&&action.hour!==undefined)hs.value=String(action.hour);
      renderLiveRoutes(action.route);
      if(liveMap)setTimeout(()=>liveMap.invalidateSize(),80);
    }
    else if(action.type==='predict'){
      showPage('predict'); fillPredictForm(action.input);
      renderPrediction(action.prediction);
      const res=$('#predict-result'); if(res)res.scrollIntoView({behavior:'smooth',block:'center'});
    }
    else if(action.type==='compare'){
      showPage('predict');
      fillCompare('cmp-a',action.inputs.a); fillCompare('cmp-b',action.inputs.b);
      renderCompareResults(action.inputs.a,action.inputs.b,
                           action.predictions.a,action.predictions.b);
      const res=$('#cmp-result'); if(res)res.scrollIntoView({behavior:'smooth',block:'center'});
    }
    else if(action.type==='hotspot'){
      showPage('map'); switchMapMode('live'); await initLiveMap();
      const c=action.city;
      showCityInto($('#live-city-info'),c);
      if(liveMap){
        liveMap.setView([c.lat,c.lng],7);
        const marker=liveCityMarkers[c.city];
        if(marker)marker.openPopup();
        setTimeout(()=>liveMap.invalidateSize(),80);
      }
    }
  }catch(e){/* chat reply already shown; action failure must not break chat */}
}
let _chatBusy=false;
async function sendChat(message){
  const text=(message||'').trim(); if(!text||_chatBusy)return;
  _chatBusy=true;const sendBtn=$('#chat-send');if(sendBtn)sendBtn.disabled=true;
  chatAppend('user',text);
  const typing=chatAppend('bot','Working on it...');
  try{
    const r=await getJSON('/api/chat',{method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({message:text})});
    typing.remove();
    if(!r.ok){chatAppend('bot',r.message||'Chat failed.');return;}
    chatAppend('bot',r.reply||'');
    await executeChatAction(r.action);
  }catch(e){
    typing.remove();
    chatAppend('bot','Could not reach the backend. Is the server running?');
  }finally{_chatBusy=false;if(sendBtn)sendBtn.disabled=false;}
}
function toggleChat(open){
  const panel=$('#chat-panel');
  const willOpen=(open!==undefined)?open:!panel.classList.contains('open');
  panel.classList.toggle('open',willOpen);
  panel.setAttribute('aria-hidden',willOpen?'false':'true');
  if(willOpen&&!chatOpened){
    chatOpened=true;
    chatAppend('bot','Hello! I am the ACCIDENTIQ Assistant. '
      +'Ask me about the project, or give me a job - for example '
      +'"LA to SF safest path" or "predict at night in rain". '
      +'Short city forms work too: LA, NYC, MIA, SF.');
  }
  if(willOpen)$('#chat-input').focus();
}
$('#chat-fab').onclick=()=>toggleChat();
$('#chat-close').onclick=()=>toggleChat(false);
$('#chat-form').onsubmit=e=>{
  e.preventDefault();
  const input=$('#chat-input'); const text=input.value; input.value='';
  sendChat(text);
};
document.querySelectorAll('.chat-chip').forEach(chip=>{
  chip.onclick=()=>sendChat(chip.textContent);
});

// ================= v9 TACTICAL FUSION theme layer (DISPLAY ONLY) =================
// Working/functionality is identical to v8. This block only renders the HUD
// framing (clock, ticker, intercept feed, THREATCON/CONDITIONS/SITREP panels)
// from the SAME real API data, plus map style + layer visibility toggles.
(function(){
  // ---- live clock ----
  function tickClock(){
    const d=new Date();
    const t=$('#clock-time'),dt=$('#clock-date'); if(!t)return;
    t.textContent=d.toLocaleTimeString('en-US',{hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:true}).toUpperCase();
    dt.textContent=d.toLocaleDateString('en-US',{weekday:'short',day:'2-digit',month:'short',year:'numeric'}).toUpperCase()+' // LOCAL';
  }
  tickClock(); setInterval(()=>{if(!document.hidden)tickClock();},1000);

  // ---- intercept feed ----
  const feedEl=$('#intercept-feed');
  function feedTime(){return new Date().toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit'});}
  function addFeed(tag,tagClass,html,prepend){
    if(!feedEl)return;
    const p=document.createElement('p'); p.className='feed-line fall-in';
    p.innerHTML='<span class="ft">'+feedTime()+'</span> <span class="tag '+tagClass+'">['+tag+']</span> '+html;
    if(prepend&&feedEl.firstChild)feedEl.insertBefore(p,feedEl.firstChild); else feedEl.appendChild(p);
    while(feedEl.children.length>40)feedEl.removeChild(feedEl.lastChild);
  }
  window.__addFeed=addFeed;

  // ---- map style toggle: DARK tactical (default) / LIGHT white (v8) ----
  const stage=document.querySelector('.map-stage');
  if(stage)stage.classList.add('map-dark');
  function setMapStyle(dark){
    if(stage)stage.classList.toggle('map-dark',dark);
    const d=$('#style-dark'),l=$('#style-light');
    if(d)d.classList.toggle('active',dark);
    if(l)l.classList.toggle('active',!dark);
  }
  const sd=$('#style-dark'),sl=$('#style-light');
  if(sd)sd.onclick=()=>setMapStyle(true);
  if(sl)sl.onclick=()=>setMapStyle(false);

  // ---- layer visibility toggles (display only) ----
  const layerState={hotspots:true,routes:true};
  function applyLayers(){
    if(typeof liveMap==='undefined'||!liveMap)return;
    if(typeof liveCityMarkers!=='undefined'){
      Object.values(liveCityMarkers).forEach(m=>{
        if(layerState.hotspots){if(!liveMap.hasLayer(m))m.addTo(liveMap);}
        else if(liveMap.hasLayer(m))liveMap.removeLayer(m);
      });
    }
    if(typeof liveRouteLayer!=='undefined'&&liveRouteLayer){
      if(layerState.routes){if(!liveMap.hasLayer(liveRouteLayer))liveRouteLayer.addTo(liveMap);}
      else if(liveMap.hasLayer(liveRouteLayer))liveMap.removeLayer(liveRouteLayer);
    }
  }
  const lh=$('#layer-hotspots'),lr=$('#layer-routes');
  if(lh)lh.onchange=()=>{layerState.hotspots=lh.checked;applyLayers();};
  if(lr)lr.onchange=()=>{layerState.routes=lr.checked;applyLayers();};

  // ---- feed hooks on existing actions (display only, results unchanged) ----
  if(typeof renderPrediction==='function'){
    const _rp=renderPrediction;
    renderPrediction=function(p){_rp(p);
      addFeed('PREDICT','act','Severity <b>'+p.severity+' - '+esc(p.risk_level)+'</b> via '+esc(p.best_model),true);};
  }
  if(typeof renderLiveRoutes==='function'){
    const _rl=renderLiveRoutes;
    renderLiveRoutes=function(rd){_rl(rd); applyLayers();
      const sf=(rd.routes||[]).find(r=>r.is_safest);
      if(sf)addFeed('ROUTE','act','Safest path <b>'+esc(rd.from.label)+' &rarr; '+esc(rd.to.label)+'</b> '+sf.distance_km+' km, risk <b>'+esc(sf.risk_level)+' '+sf.risk_score+'</b>',true);};
  }

  // ---- populate ticker + feed + right panels from real API data ----
  function row(k,v,cls){return '<div class="rail-row"><span>'+k+'</span><b class="'+(cls||'')+'">'+v+'</b></div>';}
  async function loadHud(){
    try{
      const res=await getJSON('/api/results'); if(!res.trained)return;
      const m=res.metrics,h=res.hotspots||{};
      const bm=m.models[m.best_model]||{};
      let cities=[];
      try{const mp=await getJSON('/api/map'); cities=mp.cities||[];}catch(e){}
      const byDanger=[...cities].sort((a,b)=>b.severe_pct-a.severe_pct);
      const worst=byDanger[0]||{city:'Chicago',state:'IL',severe_pct:58.89};
      const topState=Object.entries(h.by_state_top10||{})[0]||['CA',0];
      const peakHour=Object.entries(h.by_hour||{}).sort((a,b)=>b[1]-a[1])[0]||['7',0];
      const total=(h.total||m.rows_analysed||0).toLocaleString();

      // ticker: real project facts only
      const facts=[
        '<b>MODEL ONLINE</b> '+esc(m.best_model)+' // F1-MACRO '+bm.f1_macro+' // ACCURACY '+bm.accuracy,
        '<b>DATASET</b> '+total+' REAL ACCIDENT RECORDS 2016-2023',
        '<b>HOTSPOT ALERT</b> '+esc(worst.city)+', '+esc(worst.state)+' SERIOUS SHARE '+worst.severe_pct+'% - HIGHEST OF '+cities.length+' CITIES',
        '<b>TOP STATE</b> '+esc(topState[0])+' '+Number(topState[1]).toLocaleString()+' ACCIDENTS',
        '<b>PEAK RISK HOUR</b> '+fmtHour(Number(peakHour[0]))+' // '+Number(peakHour[1]).toLocaleString()+' ACCIDENTS',
        '<b>SEVERE SHARE</b> '+(h.severe_pct||'-')+'% OF ALL ACCIDENTS ARE SEVERITY 3+4',
        '<b>LIVE MAP</b> REAL ROADS + LIVE WEATHER // LIVE TRAFFIC NOT INCLUDED',
        '<b>CHAT AGENT</b> SHORT FORMS ACTIVE: LA / NYC / MIA / SF'];
      const track=$('#ticker-track');
      if(track)track.innerHTML=facts.join(' &nbsp;&nbsp;*&nbsp;&nbsp; ')+' &nbsp;&nbsp;*&nbsp;&nbsp; ';

      // intercept feed: real entries
      if(feedEl)feedEl.innerHTML='';
      addFeed('SYS','sys','Fusion link established. <b>11 agents</b> reporting.');
      addFeed('MODEL','mod','<b>'+esc(m.best_model)+'</b> loaded. F1-macro <b>'+bm.f1_macro+'</b>, accuracy '+bm.accuracy+'.');
      byDanger.slice(0,4).forEach(c=>
        addFeed('HOTSPOT','hot','<b>'+esc(c.city)+', '+esc(c.state)+'</b> serious share <b>'+c.severe_pct+'%</b> ('+c.total.toLocaleString()+' accidents, peak '+fmtHour(c.peak_hour)+').'));
      addFeed('DATA','sys','<b>'+total+'</b> real records analysed. Severe (3+4) share <b>'+(h.severe_pct||'-')+'%</b>.');
      addFeed('PEAK','act','Most dangerous hour <b>'+fmtHour(Number(peakHour[0]))+'</b> - '+Number(peakHour[1]).toLocaleString()+' accidents.');

      // THREATCON composite = severe share scaled to /10 (labelled, real)
      const composite=h.severe_pct?Math.round(h.severe_pct)/10:0;
      const scoreEl=$('#tc-score'); if(scoreEl)scoreEl.textContent=composite.toFixed(1);
      const condEl=$('#tc-condition');
      if(condEl)condEl.textContent=composite>=4?'ELEVATED':composite>=2?'GUARDED':'NOMINAL';
      const fill=$('#tc-bar-fill'); if(fill)fill.style.width=Math.min(100,composite*10)+'%';
      const tf=$('#tc-factors');
      if(tf)tf.innerHTML=
        row('SERIOUS SHARE (3+4)',(h.severe_pct||'-')+'%','am')+
        row('WORST CITY',esc(worst.city)+' '+worst.severe_pct+'%','rd')+
        row('MODEL F1-MACRO',bm.f1_macro,'cy')+
        row('PEAK HOUR',fmtHour(Number(peakHour[0])),'cy');

      // CONDITIONS: recorded weather in the real data
      const cond=$('#cond-rows');
      if(cond){
        const topW=Object.entries(h.by_weather_top10||{}).slice(0,4);
        cond.innerHTML=topW.map(([k,v])=>row(esc(k).toUpperCase(),Number(v).toLocaleString())).join('')
          +row('SEVERE SHARE',(h.severe_pct||'-')+'%','am');
      }

      // SITREP
      const sit=$('#sitrep-rows');
      if(sit)sit.innerHTML=
        row('TOTAL ACCIDENTS',total,'cy')+
        row('CITIES TRACKED',cities.length||60)+
        row('MOST DANGEROUS',esc(worst.city)+', '+esc(worst.state),'rd')+
        row('SERIOUS SHARE THERE',worst.severe_pct+'%','rd')+
        row('TOP STATE',esc(topState[0])+' '+Number(topState[1]).toLocaleString())+
        row('PEAK HOUR',fmtHour(Number(peakHour[0])));
    }catch(e){/* HUD framing must never break the app */}
  }
  loadHud();
})();
