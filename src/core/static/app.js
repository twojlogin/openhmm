let lang = localStorage.getItem('openhmm-lang') || 'en';
let L = {};
let audioCtx = null, osc = null, pan = null, micStream = null, micCtx = null, micAnalyser = null, micRaf = null;
let deadColors = ['#000000','#ffffff','#ff0000','#00ff00','#0000ff'], deadIdx = 0;

function mk(tag, cls, text){ const n=document.createElement(tag); if(cls) n.className=cls; if(text!=null) n.textContent=text; return n; }
function safeLink(url,label){ const a=mk('a',null,label); a.href=url; a.target='_blank'; a.rel='noopener noreferrer'; return a; }
function setBadge(target,status){ const s=(status||'unknown').toLowerCase(); const cls=s==='ok'?'ok':s==='warn'?'warn':s==='crit'?'crit':'info'; target.appendChild(document.createTextNode(' ')); target.appendChild(mk('span','badge '+cls,s.toUpperCase())); }

async function loadLang(){
  const r = await fetch('/api/lang/' + lang);
  L = await r.json();
  document.documentElement.lang = lang;
  const set=(id,val)=>{ const el=document.getElementById(id); if(el && val!=null) el.textContent=val; };
  set('title', L.title || 'OpenHMM — ThinkPad Doctor');
  set('subtitle', L.subtitle || '');
  set('checkbtn', L.check_pc || 'Check my computer');
  set('t1', L.tab_hardware || 'Hardware');
  set('t2', L.tab_repair || 'Repair (FRU/HMM)');
  set('t3', L.tab_help || 'Help');
  set('t4', L.tab_security || 'Security');
  set('t5', L.tab_run || 'Can I Run It');
  set('t6', L.tab_test || 'Testers');
  set('t7', L.tab_emu || 'Emulators');
  set('h-sens', L.sensors || 'Sensors');
  set('h-fan', L.fan || 'Fan');
  set('h-bat', L.battery || 'Battery');
  set('langbtn', L.lang_btn || (lang==='en'?'PL':'EN'));
  set('h-help', L.tab_help || 'Help');
  set('h-sec', L.tab_security || 'Security');
  set('sec-note', L.sec_note || '');
  set('hw-summary-title', L.hw_summary_title);
  set('hw-summary-sub', L.hw_summary_sub);
  set('h-under-hood', L.under_hood);
  set('under-hood-sub', L.under_hood_sub);
  set('h-inv', L.inventory);
  set('btn-load-inv', L.inventory_btn);
  set('can-i-run-title', L.can_i_run_title);
  set('can-i-run-sub', L.can_i_run_sub);
  set('btn-can-i-run', L.check_profile);
  set('gamepad-title', L.gamepad_title);
  set('gamepad-sub', L.gamepad_sub);
  set('audio-title', L.audio_title);
  set('audio-sub', L.audio_sub);
  set('kbd-title', L.kbd_title);
  set('kbd-sub', L.kbd_sub);
  set('dead-title', L.dead_title);
  set('dead-sub', L.dead_sub);
  set('emu-title', L.emu_title);
  set('emu-sub', L.emu_sub);
  set('doom-title', L.doom_title);
  set('doom-sub', L.doom_sub);
  set('btn-load-doom', L.doom_load);
  set('btn-load-doom-roms', L.doom_roms);
  set('btn-emu-setup-info', L.emu_setup_btn);
  set('btn-refresh-roms', L.emu_refresh_roms);
  set('emu-setup-info', L.emu_setup_info);
  set('emu-controls-summary', L.emu_controls);
  set('diag-title', L.diag_title || 'Computer check');
  set('diag-sub', L.diag_sub || 'Local diagnostic summary (no external APIs).');
  set('exportbtn', L.export_json || 'Export JSON');
  set('copydiagbtn', L.copy_diagnostics || 'Copy diagnostics');
  set('t8', L.tab_browser || 'Browser detect');
  set('browser-detect-title', L.browser_detect_title || 'Browser hardware detect');
  set('browser-detect-sub', L.browser_detect_sub || 'Local browser-side check (WebGL/navigator/screen).');
  set('btn-browser-detect', L.browser_detect_btn || 'Scan browser');
}

function toggleLang(){ lang = (lang === 'pl' ? 'en' : 'pl'); localStorage.setItem('openhmm-lang', lang); loadLang().then(updateStats); }
function toggleTheme(){ document.body.classList.toggle('light'); localStorage.setItem('openhmm-theme', document.body.classList.contains('light') ? 'light' : 'dark'); }
function fontSize(d){ const b=document.body; const cur=parseFloat(getComputedStyle(b).fontSize)||15; b.style.fontSize=Math.min(22,Math.max(13,cur+d))+'px'; localStorage.setItem('openhmm-fs', b.style.fontSize); }
(function initView(){ if(localStorage.getItem('openhmm-theme')==='light') document.body.classList.add('light'); const fs=localStorage.getItem('openhmm-fs'); if(fs) document.body.style.fontSize=fs; })();

function tab(w){
  const ids=['hw','fru','help','sec','run','test','emu','browser'];
  ids.forEach(id=>{ const el=document.getElementById(id); if(el) el.style.display = id===w ? 'block':'none'; });
  const map={hw:'t1',fru:'t2',help:'t3',sec:'t4',run:'t5',test:'t6',emu:'t7',browser:'t8'};
  Object.entries(map).forEach(([k,v])=>{ const b=document.getElementById(v); if(b) b.className = k===w?'active':''; });
  if(w==='help') loadHelp();
  if(w==='sec') { /* wait for user action */ }
  if(w==='run') loadProfiles();
  if(w==='test') buildKeyboard();
  if(w==='emu') loadRomsList();
}

async function loadHealth(){
  const bar=document.getElementById('health-bar');
  try{
    const h=await (await fetch('/api/health')).json();
    const t=h.temp||{}; const f=h.fan||{};
    bar.textContent='Health:';
    setBadge(bar,h.overall);
    bar.appendChild(mk('span','small',' temp '+(t.max==null?'?':t.max+'°C')+' / fan '+(f.status||'?')+' / battery '+(h.battery_overall||'?')+' / wear '+(h.worst_wear_pct==null?'?':h.worst_wear_pct+'%')));
  }catch(e){ bar.textContent='Health: unavailable'; }
}

function renderFru(f){
  const box=document.getElementById('fru-info'); box.textContent='';
  const links=document.getElementById('fru-links'); links.textContent='';
  if(f && f.hmm_pdf) links.appendChild(safeLink(f.hmm_pdf,'Official HMM / PDF'));
  if(f && f.support_search) links.appendChild(safeLink(f.support_search,'Lenovo Support (this model)'));
  if(f && f.parts_lookup) links.appendChild(safeLink(f.parts_lookup,'Parts Lookup'));
  links.appendChild(safeLink('https://pcsupport.lenovo.com/','Lenovo Support'));
  const isFallback = !!(f && (f.fallback || f.status === 'fallback' || f.status === 'unknown_model' || f.error === 'model not in db'));
  if(isFallback){
    const b=mk('div');
    b.appendChild(mk('span','badge warn','UNKNOWN MODEL / MTM LOOKUP'));
    b.appendChild(mk('span','small','  No exact FRU in local DB. Use support links; do not guess FRU numbers.'));
    b.style.marginBottom='10px';
    box.appendChild(b);
  }
  if(f && f.note) { const n=mk('div','small',f.note); n.style.marginBottom='10px'; box.appendChild(n); }
  if(!f || f.error){
    const hasParts = !!(f && f.parts && Object.keys(f.parts).length);
    // Generic fallback may include backward-compatible error='model not in db' but still provides useful parts/links.
    if(f && f.error === 'model not in db' && !isFallback && !hasParts){
      box.appendChild(mk('div','small','No local FRU entry for this model yet. Use the Lenovo Support links above with your exact MTM.'));
      return;
    }
    if(f && f.error && !isFallback){
      box.textContent=JSON.stringify(f,null,2);
      return;
    }
  }
  const parts=f.parts||{}; const names=Object.keys(parts);
  if(!names.length){ if(!f.note) box.textContent=JSON.stringify(f,null,2); return; }
  const grid=mk('div','fru-grid');
  names.forEach(name=>{
    const p=parts[name]||{}; const card=mk('div','fru-part');
    card.appendChild(mk('h4',null,name.replace(/_/g,' ')));
    card.appendChild(mk('div','fru-meta','FRU: '+(p.fru||'N/A')));
    const desc=p.desc || p.desc_en || p.desc_pl || '';
    if(desc) card.appendChild(mk('div','small',desc));
    const steps=p.steps_localized || (lang==='en'?p.steps_en:p.steps) || p.steps || [];
    if(Array.isArray(steps) && steps.length){
      const ol=document.createElement('ol'); ol.className='fru-steps';
      steps.forEach(s=>{ const li=document.createElement('li'); li.textContent=String(s); ol.appendChild(li); });
      card.appendChild(ol);
    }
    grid.appendChild(card);
  });
  box.appendChild(grid);
}

function addRawDetails(parent, obj){
  const d=document.createElement('details'); d.className='raw';
  const s=document.createElement('summary'); s.textContent='Raw JSON'; d.appendChild(s);
  const p=document.createElement('pre'); p.textContent=JSON.stringify(obj,null,2); d.appendChild(p);
  parent.appendChild(d);
}

function renderSensors(sensors){
  const el=document.getElementById('sensor-info'); el.textContent='';
  const names=Object.keys(sensors||{});
  if(!names.length){ el.appendChild(mk('div','muted','No sensor data (N/A).')); return; }
  const wrap=mk('div','table-wrap');
  const table=document.createElement('table'); table.className='table';
  const thead=document.createElement('thead'); const hr=document.createElement('tr');
  ['Sensor','Reading','Value','Limit'].forEach(h=>{ const th=document.createElement('th'); th.textContent=h; hr.appendChild(th); }); thead.appendChild(hr); table.appendChild(thead);
  const tb=document.createElement('tbody');
  names.forEach(name=>{
    const s=sensors[name]||{}; const temps=s.temperatures||{}; const limits=s.limits||{};
    const keys=Object.keys(temps);
    if(!keys.length){ return; }
    keys.forEach(k=>{
      const tr=document.createElement('tr');
      const lim=limits[k]||{};
      const limTxt = lim.crit?`crit ${lim.crit}°C`: lim.max?`max ${lim.max}°C`:'—';
      [name,k,`${temps[k]}°C`,limTxt].forEach(v=>{ const td=document.createElement('td'); td.textContent=v; tr.appendChild(td); });
      tb.appendChild(tr);
    });
  });
  table.appendChild(tb); wrap.appendChild(table); el.appendChild(wrap); addRawDetails(el,sensors);
}

function renderBatteries(bats){
  const el=document.getElementById('bat-info'); el.textContent='';
  const names=Object.keys(bats||{});
  if(!names.length){ el.appendChild(mk('div','muted','No battery detected (N/A).')); return; }
  const cards=mk('div','cards');
  names.forEach(name=>{
    const b=bats[name]||{}; const card=mk('div','mini');
    card.appendChild(mk('div',null,name+' — '+(b.model_name||'Battery')));
    const kv=mk('div','kv'); kv.style.marginTop='8px';
    const row=(k,v)=>{ kv.appendChild(mk('div','k',k)); kv.appendChild(mk('div',null,String(v??'N/A'))); };
    row('Status', b.status||'N/A');
    row('Charge', (b.capacity_pct??b.capacity??'N/A')+'%');
    row('Wear', (b.wear_pct!=null?b.wear_pct+'%':'N/A'));
    row('Health', (b.health_pct!=null?b.health_pct+'%':'N/A'));
    row('Cycles', b.cycle_count??'N/A');
    row('Power', (b.power_now!=null?b.power_now+' W':'N/A'));
    card.appendChild(kv);
    const wear = typeof b.wear_pct==='number'?b.wear_pct:null;
    const bar=mk('div','bar '+(b.wear_status==='crit'?'crit':b.wear_status==='warn'?'warn':''));
    const fill=document.createElement('span'); fill.style.width=(wear!=null?Math.max(0,Math.min(100,100-wear)):0)+'%'; bar.appendChild(fill);
    card.appendChild(mk('div','small','Health remaining')); card.appendChild(bar);
    card.appendChild(mk('div','small','Wear status: '+(b.wear_status||'unknown')));
    cards.appendChild(card);
  });
  el.appendChild(cards); addRawDetails(el,bats);
}

function renderUnderHood(d){
  const el=document.getElementById('under-hood'); el.textContent='';
  const grid=mk('div','cards');
  const mkCard=(title,obj)=>{ const c=mk('div','mini'); c.appendChild(mk('h4',null,title)); const kv=mk('div','kv'); Object.entries(obj||{}).forEach(([k,v])=>{ kv.appendChild(mk('div','k',k)); kv.appendChild(mk('div',null, typeof v==='object'?JSON.stringify(v):String(v??'N/A'))); }); c.appendChild(kv); grid.appendChild(c); };
  mkCard('Machine', {Model:d.machine?.model, Vendor:d.machine?.vendor, BIOS:d.machine?.bios_version, Date:d.machine?.bios_date, Board:d.machine?.board_name});
  mkCard('CPU / Memory', {CPU:d.cpu?.model, Cores:`${d.cpu?.cores??'N/A'}/${d.cpu?.threads??'N/A'}`, MHz:d.cpu?.mhz??'N/A', RAM_GiB:d.memory?.MemTotal?Math.round(d.memory.MemTotal/1024/1024*10)/10:'N/A'});
  mkCard('GPU', (d.gpu||[]).reduce((a,g,i)=>{a[`GPU${i}`]=g.name||'N/A'; return a;},{}) || {GPU:'N/A'});
  mkCard('Storage', (d.storage||[]).reduce((a,s,i)=>{a[s.name||`disk${i}`]=`${s.size||'N/A'} ${s.type||''} ${s.model||''}`.trim(); return a;},{}) || {Storage:'N/A'});
  mkCard('Fan / Distro', {Fan:`${d.fan?.level??'N/A'} / ${d.fan?.speed??'N/A'} RPM`, Distro:d.distro?.name, Pkg:d.distro?.pkg_manager});
  el.appendChild(grid); addRawDetails(el,d);
}

function renderHwSummary(d){
  const el=document.getElementById('hw-summary'); if(!el) return;
  el.textContent='';
  const ram = d.memory?.MemTotal ? (d.memory.MemTotal/1024/1024).toFixed(1)+' GiB' : 'N/A';
  const gpus = (d.gpu||[]).map(g=>g.name).filter(n=>n && n!=='N/A');
  const gpu = gpus.length ? gpus.join(', ') : 'N/A';
  const disks = (d.storage||[]).filter(s=>s.type==='disk').map(s=>`${s.size} ${s.model||s.name||''}`.trim());
  const disk = disks.length ? disks.join(' | ') : 'N/A';
  const bat = d.batteries_detail || d.battery || {};
  const batNames = Object.keys(bat);
  const batTxt = batNames.length ? batNames.map(n=>`${n}: ${bat[n].capacity_pct??bat[n].capacity??'?'}% (${bat[n].status||'?'})`).join(', ') : 'No battery / N/A';
  const maxTemp = Object.values(d.sensors||{}).flatMap(s=>Object.values(s.temperatures||{})).reduce((m,v)=>v>m?v:m, null);
  const items=[
    ['Model', ((d.machine?.vendor||'')+' '+(d.machine?.model||'')).trim() || 'N/A', d.machine?.product_code||''],
    ['CPU', d.cpu?.model||'N/A', `${d.cpu?.cores??'?'} cores / ${d.cpu?.threads??'?'} threads`],
    ['RAM', ram, d.memory?.MemAvailable ? `Available: ${(d.memory.MemAvailable/1024/1024).toFixed(1)} GiB` : ''],
    ['GPU', gpu, ''],
    ['Storage', disk, ''],
    ['Battery', batTxt, batNames[0] && bat[batNames[0]].wear_pct!=null ? `Wear: ${bat[batNames[0]].wear_pct}%` : ''],
    ['Fan / Temp', `${d.fan?.speed??'N/A'} RPM (${d.fan?.level??'N/A'})`, maxTemp!=null ? `Max temp: ${maxTemp}°C` : ''],
    ['OS', d.distro?.name||'N/A', d.distro?.pkg_manager||''],
  ];
  items.forEach(([label,value,subv])=>{
    const c=mk('div','hw-card');
    c.appendChild(mk('div','label',label));
    c.appendChild(mk('div','value',value));
    if(subv) c.appendChild(mk('div','subv',subv));
    el.appendChild(c);
  });
}

async function updateStats(){
  if(updateStats.busy) return; updateStats.busy=true;
  await loadLang(); await loadHealth();
  try{
    const d=await (await fetch('/api/hardware')).json();
    renderHwSummary(d);
    const mi=document.getElementById('machine-info'); mi.textContent='';
    const kv=mk('div','kv');
    const addRow=(k,vNode)=>{ kv.appendChild(mk('div','k',k)); const v=mk('div'); if(typeof vNode==='string') v.textContent=vNode; else v.appendChild(vNode); kv.appendChild(v); };
    const dev=mk('div'); dev.textContent=(d.machine.vendor||'N/A')+' - '+(d.machine.model||'N/A')+' ['+(d.machine.product_code||'N/A')+'] '; dev.appendChild(mk('span','badge '+(d.machine.supported?'ok':'warn'), d.machine.supported?'OK':'WARN'));
    addRow(L.device||'Device', dev);
    addRow('BIOS', (d.machine.bios_version||'N/A')+' ('+(d.machine.bios_date||'N/A')+')');
    addRow('CPU', (d.cpu.model||'N/A')+' ('+(d.cpu.cores??'N/A')+'C/'+(d.cpu.threads??'N/A')+'T)');
    addRow('Memory', d.memory && d.memory.MemTotal ? (Math.round(d.memory.MemTotal/1024/1024*10)/10+' GiB') : 'N/A');
    addRow('GPU', (d.gpu&&d.gpu[0]&&d.gpu[0].name)||'N/A');
    addRow('Distro', (d.distro.name||'N/A')+' / '+(d.distro.pkg_manager||'N/A'));
    mi.appendChild(kv);
    mi.appendChild(mk('div','small', d.machine.supported ? (L.supported||'supported') : (L.unsupported||'unsupported')));
    const links=document.getElementById('lenovo-links'); links.textContent='';
    const q=encodeURIComponent((d.machine.model||d.machine.product_code||'ThinkPad'));
    links.appendChild(safeLink('https://pcsupport.lenovo.com/us/en/search?query='+q+'&searchLocation=PSP_DOCS','Lenovo Support Search'));
    links.appendChild(safeLink('https://support.lenovo.com/','Lenovo Support'));
    document.getElementById('fan-note').textContent='thinkpad_acpi /proc/acpi/ibm/fan';
    renderSensors(d.sensors||{});
    document.getElementById('fan-info').textContent=(L.level||'Level')+': '+(d.fan.level??'N/A')+' | '+(L.speed||'Speed')+': '+(d.fan.speed??'N/A')+' RPM';
    renderBatteries(d.batteries_detail||d.battery||{});
    const under={machine:d.machine,cpu:d.cpu,memory:{MemTotal:d.memory?.MemTotal,MemAvailable:d.memory?.MemAvailable,SwapTotal:d.memory?.SwapTotal},gpu:d.gpu,storage:d.storage,fan:d.fan,batteries:d.batteries_detail,distro:d.distro,sources:{dmi:'/sys/class/dmi/id/*',hwmon:'/sys/class/hwmon/*',fan:'/proc/acpi/ibm/fan',battery:'/sys/class/power_supply/BAT*',gpu:'/sys/class/drm/*',storage:'lsblk'}};
    renderUnderHood(under);
    const f=await (await fetch('/api/fru/'+encodeURIComponent(d.machine.model)+'?lang='+lang)).json();
    renderFru(f);
  }catch(e){ document.getElementById('machine-info').textContent='ERR: '+e+' — is the dashboard running?'; }
  finally{ updateStats.busy=false; }
}

async function loadInv(){ const el=document.getElementById('inv-info'); el.textContent='...'; try{ el.textContent=JSON.stringify(await (await fetch('/api/inventory')).json(),null,2);}catch(e){ el.textContent='ERR '+e; } }
async function loadHelp(){ const el=document.getElementById('help-info'); try{ const d=await (await fetch('/api/readme/'+lang)).json(); el.textContent=d.content||JSON.stringify(d);}catch(e){ el.textContent='ERR '+e; } }
async function loadSec(){ const el=document.getElementById('sec-info'); el.textContent='Running in-app checks...'; try{ const d=await (await fetch('/api/security')).json(); let out=''; Object.keys(d).forEach(k=>{ const st=d[k].status==='not_configured'?'[INFO] ':(d[k].ok?'[OK] ':'[WARN] '); out+=st+k+'\n'+(d[k].output||'').slice(0,4000)+'\n\n'; }); el.textContent=out || 'No output.'; }catch(e){ el.textContent='ERR '+e; } }
function loadSecFromFile(){
  const inp=document.getElementById('sec-file'); const el=document.getElementById('sec-info');
  if(!inp.files || !inp.files[0]){ el.textContent='Select a report file first (.json/.txt/.log).'; return; }
  const f=inp.files[0];
  const reader=new FileReader();
  reader.onload=()=>{
    const text=String(reader.result||'');
    try{
      const d=JSON.parse(text);
      if(d && typeof d==='object' && !Array.isArray(d)){
        let out='Loaded: '+f.name+'\n\n';
        Object.keys(d).forEach(k=>{
          const v=d[k]||{};
          const st=v.status==='not_configured'?'[INFO] ':(v.ok?'[OK] ':'[WARN] ');
          out+=st+k+'\n'+(v.output||JSON.stringify(v,null,2)).slice(0,4000)+'\n\n';
        });
        el.textContent=out; return;
      }
    }catch(e){}
    el.textContent='Loaded: '+f.name+'\n\n'+text.slice(0,60000);
  };
  reader.readAsText(f);
}

// Can I Run It
let _profilesCache=null, _hwCache=null;
function renderCanISummary(hw){
  const box=mk('div','verdict');
  box.appendChild(mk('div',null,'Detected hardware (live)'));
  const ram = hw.memory?.MemTotal ? hw.memory.MemTotal/1024/1024 : 0;
  const cores = hw.cpu?.cores || 0;
  const gpuName = (hw.gpu||[]).map(g=>g.name).filter(Boolean).join(', ') || 'N/A';
  const disks = (hw.storage||[]).filter(s=>s.type==='disk').map(s=>`${s.name} ${s.size}`).join(' | ') || 'N/A';
  const kv=mk('div','kv'); kv.style.marginTop='8px';
  const row=(k,v)=>{ kv.appendChild(mk('div','k',k)); kv.appendChild(mk('div',null,String(v||'N/A'))); };
  row('Model', ((hw.machine?.vendor||'')+' '+(hw.machine?.model||'')).trim()||'N/A');
  row('CPU', `${hw.cpu?.model||'N/A'} (${cores}C/${hw.cpu?.threads??'?'}T)`);
  row('RAM', ram ? ram.toFixed(1)+' GiB' : 'N/A');
  row('GPU', gpuName);
  row('Disk', disks);
  box.appendChild(kv);
  return box;
}
function renderCanIResult(d){
  const box=mk('div','verdict');
  const head=mk('div');
  head.textContent=(d.name||d.profile||'Profile')+' ';
  head.appendChild(mk('span','badge '+(d.overall==='green'?'ok':d.overall==='red'?'crit':'warn'), (d.overall||'unknown').toUpperCase()));
  box.appendChild(head);
  const grid=mk('div','verdict-grid');
  Object.entries(d.checks||{}).forEach(([k,v])=>{
    const item=mk('div','verdict-item');
    const st=v.status==='green'?'ok':v.status==='red'?'crit':'warn';
    const label=mk('div'); label.textContent=k.toUpperCase()+': '; label.appendChild(mk('span','badge '+st,(v.status||'?').toUpperCase()));
    item.appendChild(label); item.appendChild(mk('div','small',v.detail||''));
    grid.appendChild(item);
  });
  box.appendChild(grid);
  return box;
}
async function loadProfiles(){
  const sel=document.getElementById('profile-select');
  const out=document.getElementById('can-i-result');
  if(sel.dataset.loaded==='1') return;
  out.textContent='Detecting hardware...';
  try{
    const [pd, hw] = await Promise.all([
      fetch('/api/profiles').then(r=>r.json()),
      fetch('/api/hardware').then(r=>r.json())
    ]);
    _profilesCache=pd.profiles||[]; _hwCache=hw;
    sel.textContent='';
    _profilesCache.forEach(p=>{ const o=document.createElement('option'); o.value=p.id; o.textContent=p.name+' ['+p.category+']'; sel.appendChild(o); });
    sel.dataset.loaded='1';
    out.textContent='';
    out.appendChild(renderCanISummary(hw));
    if(_profilesCache[0]){ sel.value=_profilesCache[0].id; await runCanI(); }
  }catch(e){ out.textContent='ERR '+e; }
}
async function runCanI(){
  const sel=document.getElementById('profile-select');
  const out=document.getElementById('can-i-result');
  const id=sel.value;
  if(!id){ out.textContent='Select a profile.'; return; }
  out.textContent='Checking...';
  try{
    if(!_hwCache) _hwCache=await (await fetch('/api/hardware')).json();
    const r=await fetch('/api/can-i-run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({profile_id:id})});
    const d=await r.json();
    out.textContent='';
    out.appendChild(renderCanISummary(_hwCache));
    out.appendChild(renderCanIResult(d));
  }catch(e){ out.textContent='ERR '+e; }
}

// Gamepad
function pollGamepads(){
  const out=document.getElementById('gamepad-out'); if(!out) return;
  const pads = navigator.getGamepads ? Array.from(navigator.getGamepads()).filter(Boolean) : [];
  if(!pads.length){ out.textContent='No gamepad detected yet. Press any button on your controller.'; }
  else {
    out.textContent=pads.map((p,i)=>`Pad ${i}: ${p.id}\nAxes: ${p.axes.map(a=>a.toFixed(2)).join(', ')}\nButtons: ${p.buttons.map((b,bi)=>b.pressed?bi:null).filter(x=>x!==null).join(', ')||'none'}\nTriggers: ${p.buttons.map((b,bi)=>b.value>0?bi+':'+b.value.toFixed(2):null).filter(Boolean).join(', ')||'none'}`).join('\n\n');
  }
  requestAnimationFrame(pollGamepads);
}

// Audio / Mic
function ensureAudio(){ if(!audioCtx) audioCtx=new (window.AudioContext||window.webkitAudioContext)(); return audioCtx; }
function stopTone(){ try{ if(osc){ osc.stop(); osc.disconnect(); osc=null; } if(pan){ pan.disconnect(); pan=null; } }catch(e){} }
function playTone(mode){ stopTone(); const ctx=ensureAudio(); osc=ctx.createOscillator(); pan=ctx.createStereoPanner ? ctx.createStereoPanner() : null; osc.type='sine'; osc.frequency.value=440; if(pan){ pan.pan.value = mode==='left'?-1:mode==='right'?1:0; osc.connect(pan).connect(ctx.destination);} else { osc.connect(ctx.destination); } osc.start(); }
async function startMic(){ try{ stopMic(); micStream=await navigator.mediaDevices.getUserMedia({audio:true}); micCtx=new (window.AudioContext||window.webkitAudioContext)(); const src=micCtx.createMediaStreamSource(micStream); micAnalyser=micCtx.createAnalyser(); micAnalyser.fftSize=256; src.connect(micAnalyser); const data=new Uint8Array(micAnalyser.frequencyBinCount); const loop=()=>{ micAnalyser.getByteTimeDomainData(data); let sum=0; for(let i=0;i<data.length;i++){ const v=(data[i]-128)/128; sum+=v*v; } const rms=Math.sqrt(sum/data.length); const pct=Math.min(100,Math.round(rms*300)); document.getElementById('mic-level').textContent=pct+'%'; document.getElementById('mic-bar').style.width=pct+'%'; micRaf=requestAnimationFrame(loop); }; loop(); }catch(e){ document.getElementById('mic-level').textContent='ERR: '+e; } }
function stopMic(){ if(micRaf) cancelAnimationFrame(micRaf); micRaf=null; try{ micStream && micStream.getTracks().forEach(t=>t.stop()); }catch(e){} micStream=null; try{ micCtx && micCtx.close(); }catch(e){} micCtx=null; micAnalyser=null; document.getElementById('mic-bar').style.width='0%'; }

// Keyboard
const keyLog=[];
function pushKeyLog(s){ keyLog.unshift(new Date().toLocaleTimeString()+' '+s); if(keyLog.length>40) keyLog.pop(); const el=document.getElementById('key-log'); if(el) el.textContent=keyLog.join('\n'); }
const KBD_ROWS=[
  ['Escape','F1','F2','F3','F4','F5','F6','F7','F8','F9','F10','F11','F12'],
  ['Backquote','Digit1','Digit2','Digit3','Digit4','Digit5','Digit6','Digit7','Digit8','Digit9','Digit0','Minus','Equal','Backspace'],
  ['Tab','KeyQ','KeyW','KeyE','KeyR','KeyT','KeyY','KeyU','KeyI','KeyO','KeyP','BracketLeft','BracketRight','Backslash'],
  ['CapsLock','KeyA','KeyS','KeyD','KeyF','KeyG','KeyH','KeyJ','KeyK','KeyL','Semicolon','Quote','Enter'],
  ['ShiftLeft','KeyZ','KeyX','KeyC','KeyV','KeyB','KeyN','KeyM','Comma','Period','Slash','ShiftRight'],
  ['ControlLeft','MetaLeft','AltLeft','Space','AltRight','ControlRight','ArrowLeft','ArrowUp','ArrowDown','ArrowRight']
];
const KEY_LABELS={Escape:'Esc',Backquote:'`',Minus:'-',Equal:'=',Backspace:'Bksp',BracketLeft:'[',BracketRight:']',Backslash:'\\',CapsLock:'Caps',Semicolon:';',Quote:"'",Enter:'Enter',ShiftLeft:'Shift',ShiftRight:'Shift',ControlLeft:'Ctrl',ControlRight:'Ctrl',MetaLeft:'Win',AltLeft:'Alt',AltRight:'Alt',Space:'Space',ArrowLeft:'←',ArrowUp:'↑',ArrowDown:'↓',ArrowRight:'→',Tab:'Tab'};
function keyLabel(code){ return KEY_LABELS[code] || code.replace(/^(Key|Digit)/,''); }
function buildKeyboard(){
  const root=document.getElementById('kbd-visual'); if(!root || root.dataset.built) return;
  root.dataset.built='1';
  KBD_ROWS.forEach(row=>{
    const r=mk('div','kbd-row');
    row.forEach(code=>{
      const k=mk('div','kbd-key',keyLabel(code));
      k.dataset.code=code;
      if(['Backspace','CapsLock','Enter','ShiftLeft','ShiftRight'].includes(code)) k.classList.add('wide');
      if(code==='Space') k.classList.add('space');
      if(code==='Tab') k.classList.add('wide');
      r.appendChild(k);
    });
    root.appendChild(r);
  });
  const mp=mk('div','mouse-pad');
  [['0','Left Click'],['1','Middle'],['2','Right Click']].forEach(([b,l])=>{
    const m=mk('div','mouse-btn',l); m.dataset.mbtn=b; mp.appendChild(m);
  });
  root.appendChild(mp);
}
function setKeyVisual(code,down){
  const root=document.getElementById('kbd-visual'); if(!root) return;
  const k=root.querySelector(`[data-code="${CSS.escape(code)}"]`);
  if(k){ k.classList.toggle('active',!!down); if(down) k.classList.add('seen'); }
}
function setMouseVisual(btn,down){
  const root=document.getElementById('kbd-visual'); if(!root) return;
  const m=root.querySelector(`[data-mbtn="${btn}"]`);
  if(m){ m.classList.toggle('active',!!down); if(down) m.classList.add('seen'); }
}
window.addEventListener('keydown',e=>{
  if(document.getElementById('test').style.display==='none') return;
  pushKeyLog('keydown: '+e.code+' ('+e.key+')');
  setKeyVisual(e.code,true);
  const last=document.getElementById('key-last'); if(last) last.textContent=e.code+' ('+e.key+')';
});
window.addEventListener('keyup',e=>{
  if(document.getElementById('test').style.display==='none') return;
  pushKeyLog('keyup: '+e.code);
  setKeyVisual(e.code,false);
});
window.addEventListener('mousedown',e=>{
  if(document.getElementById('test').style.display==='none') return;
  pushKeyLog('mousedown: button='+e.button);
  setMouseVisual(String(e.button),true);
  const last=document.getElementById('mouse-last'); if(last) last.textContent='button '+e.button;
});
window.addEventListener('mouseup',e=>{
  if(document.getElementById('test').style.display==='none') return;
  setMouseVisual(String(e.button),false);
});
function clearKeyLog(){
  keyLog.length=0;
  const el=document.getElementById('key-log'); if(el) el.textContent='Waiting for input...';
  const root=document.getElementById('kbd-visual');
  if(root){ root.querySelectorAll('.active,.seen').forEach(n=>n.classList.remove('active','seen')); }
  const kl=document.getElementById('key-last'); if(kl) kl.textContent='none';
  const ml=document.getElementById('mouse-last'); if(ml) ml.textContent='none';
}

// Dead pixel
function paintDeadPixel(){ const el=document.getElementById('dead-pixel'); el.style.background=deadColors[deadIdx]; el.textContent=deadColors[deadIdx]; el.style.color = deadColors[deadIdx]==='#ffffff' ? '#000' : '#fff'; }
function startDeadPixel(){ deadIdx=0; paintDeadPixel(); const el=document.getElementById('dead-pixel'); if(el.requestFullscreen) el.requestFullscreen(); }
function nextDeadPixel(){ deadIdx=(deadIdx+1)%deadColors.length; paintDeadPixel(); }
document.addEventListener('click',e=>{ if(e.target && e.target.id==='dead-pixel' && document.fullscreenElement) nextDeadPixel(); });

// Emulators - local loaders only
function loadFileToFrame(inputId, frameId, loaderPath, type){
  const inp=document.getElementById(inputId); const frame=document.getElementById(frameId);
  if(!inp.files || !inp.files[0]){ alert('Select a local file first.'); return; }
  const f=inp.files[0]; const url=URL.createObjectURL(f);
  frame.style.display='block';
  frame.src=loaderPath;
  frame.onload=()=>{ frame.contentWindow.postMessage({type, name:f.name, url}, '*'); };
}
function loadDos(){ loadFileToFrame('dos-file','dos-frame','/static/emulators/dos.html','dos'); }
function loadNostalgist(){ loadFileToFrame('nost-file','nost-frame','/static/emulators/nostalgist.html','nostalgist'); }
function loadRuffle(){ loadFileToFrame('swf-file','ruffle-frame','/static/emulators/ruffle.html','ruffle'); }
function loadDoom(){ loadFileToFrame('doom-file','doom-frame','/static/emulators/dos.html','dos'); }
async function loadDoomFromRoms(){
  const frame=document.getElementById('doom-frame');
  const candidates=['/roms/doom.jsdos','/roms/DOOM.jsdos','/roms/freedoom.jsdos'];
  for(const p of candidates){
    try{
      const r=await fetch(p);
      if(!r.ok) continue;
      const blob=await r.blob();
      const url=URL.createObjectURL(blob);
      frame.style.display='block';
      frame.src='/static/emulators/dos.html';
      frame.onload=()=>{ frame.contentWindow.postMessage({type:'dos', name:p.split('/').pop(), url}, '*'); };
      return;
    }catch(e){}
  }
  alert('No doom.jsdos found in roms/. Place doom.jsdos or freedoom.jsdos in the local roms/ folder, or use file picker.');
}

async function loadRomInto(file, type){
  const map={dos:{frame:'dos-frame',loader:'/static/emulators/dos.html',msg:'dos'},doom:{frame:'doom-frame',loader:'/static/emulators/dos.html',msg:'dos'},nostalgist:{frame:'nost-frame',loader:'/static/emulators/nostalgist.html',msg:'nostalgist'},ruffle:{frame:'ruffle-frame',loader:'/static/emulators/ruffle.html',msg:'ruffle'}};
  const t=map[type]; if(!t) return;
  const frame=document.getElementById(t.frame); if(!frame) return;
  try{
    const r=await fetch('/roms/'+encodeURIComponent(file));
    if(!r.ok) throw new Error('HTTP '+r.status);
    const blob=await r.blob();
    const url=URL.createObjectURL(blob);
    frame.style.display='block';
    frame.src=t.loader;
    frame.onload=()=>{ frame.contentWindow.postMessage({type:t.msg, name:file, url}, '*'); };
  }catch(e){ alert('Failed to load ROM: '+e); }
}
function guessRomType(name){
  const n=name.toLowerCase();
  if(n.endsWith('.swf')) return 'ruffle';
  if(n.endsWith('.jsdos') || n.endsWith('.zip')) return 'dos';
  return 'nostalgist';
}
async function loadRomsList(){
  const el=document.getElementById('roms-list'); if(!el) return;
  try{
    const d=await (await fetch('/api/roms')).json();
    const files=d.files||[];
    el.textContent='';
    if(!files.length){ el.textContent='(empty - put allowed files in roms/)'; return; }
    files.forEach(f=>{
      const wrap=document.createElement('span'); wrap.style.marginRight='8px';
      const a=document.createElement('button'); a.className='action'; a.style.padding='2px 8px'; a.style.margin='2px';
      a.textContent=f;
      a.title='Load '+f;
      a.addEventListener('click',()=>{
        if(f.toLowerCase().includes('doom')) return loadRomInto(f,'doom');
        loadRomInto(f, guessRomType(f));
      });
      wrap.appendChild(a); el.appendChild(wrap);
    });
  }catch(e){ el.textContent='ERR '+e; }
}
function toggleEmuSetup(){
  const el=document.getElementById('emu-setup-info'); if(!el) return;
  el.style.display = el.style.display==='none' ? 'block' : 'none';
}

async function loadDiagnose(){
  const box=document.getElementById('diag-box'); const out=document.getElementById('diag-result');
  if(!box||!out) return;
  box.style.display='block';
  out.textContent='Checking...';
  try{
    const d=await (await fetch('/api/diagnose')).json();
    out.textContent='';
    const head=mk('div');
    head.appendChild(mk('span',null,(L.diag_result||'Result')+': '));
    head.appendChild(mk('span','badge '+(d.overall==='ok'?'ok':d.overall==='crit'?'crit':'warn'), (d.overall||'unknown').toUpperCase()));
    out.appendChild(head);
    const grid=mk('div','verdict-grid');
    Object.entries(d.checks||{}).forEach(([k,v])=>{
      const item=mk('div','verdict-item');
      const st=(v.status==='ok'||v.status==='green')?'ok':(v.status==='crit'||v.status==='red')?'crit':'warn';
      const label=mk('div'); label.textContent=k.toUpperCase()+': '; label.appendChild(mk('span','badge '+st,(v.status||'?').toUpperCase()));
      item.appendChild(label); item.appendChild(mk('div','small',v.detail||''));
      grid.appendChild(item);
    });
    out.appendChild(grid);
    if(Array.isArray(d.notes) && d.notes.length){
      const notes=mk('div','small'); notes.style.marginTop='10px';
      notes.appendChild(mk('div',null,(L.diag_notes||'Notes')+':'));
      const ul=document.createElement('ul'); ul.style.margin='6px 0 0 18px';
      d.notes.forEach(n=>{ const li=document.createElement('li'); li.textContent=n; ul.appendChild(li); });
      notes.appendChild(ul); out.appendChild(notes);
    }
  }catch(e){ out.textContent='ERR '+e; }
}

async function runBrowserDetect(){
  const out=document.getElementById('browser-detect-out');
  if(!out) return;
  out.textContent='Scanning browser APIs...';
  try{
    const det=new BrowserHardwareDetector();
    const hw=await det.detectAll();
    out.textContent='';
    renderBrowserDetect(hw,'browser-detect-out');
  }catch(e){ out.textContent='ERR '+e; }
}

async function exportDiagnostics(){
  try{
    const d = await (await fetch('/api/diagnose')).json();
    const blob = new Blob([JSON.stringify(d, null, 2)], {type:'application/json'});
    const a = document.createElement('a');
    const ts = new Date().toISOString().replace(/[:.]/g,'-');
    a.href = URL.createObjectURL(blob);
    a.download = `openhmm-diagnose-${ts}.json`;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(()=>URL.revokeObjectURL(a.href), 1500);
  }catch(e){ alert('Export failed: '+e); }
}

async function copyDiagnostics(){
  const btn=document.getElementById('copydiagbtn');
  try{
    const d = await (await fetch('/api/diagnose')).json();
    const txt = JSON.stringify(d, null, 2);
    await navigator.clipboard.writeText(txt);
    if(btn){ const old=btn.textContent; btn.textContent='Copied'; setTimeout(()=>{btn.textContent=old;},1200); }
  }catch(e){ alert('Copy failed: '+e); }
}

async function downloadMachineProfile(){
  try{
    const d = await (await fetch('/api/my-machine-profile')).json();
    const blob = new Blob([JSON.stringify(d, null, 2)], {type:'application/json'});
    const a=document.createElement('a');
    a.href=URL.createObjectURL(blob);
    a.download='openhmm-my-machine.json';
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(()=>URL.revokeObjectURL(a.href),1500);
  }catch(e){ alert('Export failed: '+e); }
}

async function saveFruLocal(){
  const st=document.getElementById('fru-local-status');
  if(st) st.textContent='Saving...';
  try{
    const r=await fetch('/api/fru-local/save',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
    const d=await r.json();
    if(st) st.textContent = d.ok ? ('Saved: '+(d.path||'local config')) : ('ERR: '+(d.error||'unknown'));
  }catch(e){ if(st) st.textContent='ERR: '+e; }
}

function bindEvents(){
  const on=(id,fn)=>{ const el=document.getElementById(id); if(el) el.addEventListener('click',fn); };
  on('langbtn', toggleLang);
  on('themebtn', toggleTheme);
  on('font-plus', ()=>fontSize(1));
  on('font-minus', ()=>fontSize(-1));
  on('checkbtn', async ()=>{ await updateStats(); await loadDiagnose(); });
  on('exportbtn', exportDiagnostics);
  on('copydiagbtn', copyDiagnostics);
  on('btn-machine-profile', downloadMachineProfile);
  on('btn-save-fru-local', saveFruLocal);
  on('btn-load-inv', loadInv);
  on('btn-can-i-run', runCanI);
  on('btn-tone-left', ()=>playTone('left'));
  on('btn-tone-right', ()=>playTone('right'));
  on('btn-tone-stereo', ()=>playTone('stereo'));
  on('btn-tone-stop', stopTone);
  on('btn-mic-start', startMic);
  on('btn-mic-stop', stopMic);
  on('btn-clear-keys', clearKeyLog);
  on('btn-dead-start', startDeadPixel);
  on('btn-dead-next', nextDeadPixel);
  on('btn-load-doom', loadDoom);
  on('btn-load-doom-roms', loadDoomFromRoms);
  on('btn-load-dos', loadDos);
  on('btn-load-nost', loadNostalgist);
  on('btn-load-ruffle', loadRuffle);
  on('btn-refresh-roms', loadRomsList);
  on('btn-emu-setup-info', toggleEmuSetup);
  on('btn-sec-run', loadSec);
  on('btn-sec-load', loadSecFromFile);
  on('btn-browser-detect', runBrowserDetect);
  document.querySelectorAll('[data-tab]').forEach(btn=>btn.addEventListener('click',()=>tab(btn.dataset.tab)));
}

bindEvents();
buildKeyboard();
setInterval(updateStats, 5000);
updateStats().then(loadDiagnose);
pollGamepads();
