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
  document.getElementById('title').textContent = L.title || 'OpenHMM — ThinkPad Doctor';
  document.getElementById('subtitle').textContent = L.subtitle || '';
  document.getElementById('checkbtn').textContent = L.check_pc || 'Check my computer';
  document.getElementById('t1').textContent = L.tab_hardware || 'Hardware';
  document.getElementById('t2').textContent = L.tab_repair || 'Repair (FRU/HMM)';
  document.getElementById('t3').textContent = L.tab_help || 'Help';
  document.getElementById('t4').textContent = L.tab_security || 'Security';
  document.getElementById('h-sens').textContent = L.sensors || 'Sensors';
  document.getElementById('h-fan').textContent = L.fan || 'Fan';
  document.getElementById('h-bat').textContent = L.battery || 'Battery';
  document.getElementById('langbtn').textContent = L.lang_btn || (lang==='en'?'PL':'EN');
  document.getElementById('h-help').textContent = L.tab_help || 'Help';
  document.getElementById('h-sec').textContent = L.tab_security || 'Security';
  document.getElementById('sec-note').textContent = L.sec_note || '';
}

function toggleLang(){ lang = (lang === 'pl' ? 'en' : 'pl'); localStorage.setItem('openhmm-lang', lang); loadLang().then(updateStats); }
function toggleTheme(){ document.body.classList.toggle('light'); localStorage.setItem('openhmm-theme', document.body.classList.contains('light') ? 'light' : 'dark'); }
function fontSize(d){ const b=document.body; const cur=parseFloat(getComputedStyle(b).fontSize)||15; b.style.fontSize=Math.min(22,Math.max(13,cur+d))+'px'; localStorage.setItem('openhmm-fs', b.style.fontSize); }
(function initView(){ if(localStorage.getItem('openhmm-theme')==='light') document.body.classList.add('light'); const fs=localStorage.getItem('openhmm-fs'); if(fs) document.body.style.fontSize=fs; })();

function tab(w){
  const ids=['hw','fru','help','sec','run','test','emu'];
  ids.forEach(id=>{ const el=document.getElementById(id); if(el) el.style.display = id===w ? 'block':'none'; });
  const map={hw:'t1',fru:'t2',help:'t3',sec:'t4',run:'t5',test:'t6',emu:'t7'};
  Object.entries(map).forEach(([k,v])=>{ const b=document.getElementById(v); if(b) b.className = k===w?'active':''; });
  if(w==='help') loadHelp();
  if(w==='sec') loadSec();
  if(w==='run') loadProfiles();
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
  links.appendChild(safeLink('https://pcsupport.lenovo.com/','Lenovo Support'));
  if(!f || f.error){ box.textContent=JSON.stringify(f||{},null,2); return; }
  const parts=f.parts||{}; const names=Object.keys(parts);
  if(!names.length){ box.textContent=JSON.stringify(f,null,2); return; }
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

async function updateStats(){
  if(updateStats.busy) return; updateStats.busy=true;
  await loadLang(); await loadHealth();
  try{
    const d=await (await fetch('/api/hardware')).json();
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
    document.getElementById('sensor-info').textContent=JSON.stringify(d.sensors||{},null,2);
    document.getElementById('fan-info').textContent=(L.level||'Level')+': '+(d.fan.level??'N/A')+' | '+(L.speed||'Speed')+': '+(d.fan.speed??'N/A')+' RPM';
    document.getElementById('bat-info').textContent=JSON.stringify(d.batteries_detail||d.battery||{},null,2);
    const under={machine:d.machine,cpu:d.cpu,memory:{MemTotal:d.memory?.MemTotal,MemAvailable:d.memory?.MemAvailable,SwapTotal:d.memory?.SwapTotal},gpu:d.gpu,storage:d.storage,fan:d.fan,batteries:d.batteries_detail,distro:d.distro,sources:{dmi:'/sys/class/dmi/id/*',hwmon:'/sys/class/hwmon/*',fan:'/proc/acpi/ibm/fan',battery:'/sys/class/power_supply/BAT*',gpu:'/sys/class/drm/*',storage:'lsblk'}};
    document.getElementById('under-hood').textContent=JSON.stringify(under,null,2);
    const f=await (await fetch('/api/fru/'+encodeURIComponent(d.machine.model)+'?lang='+lang)).json();
    renderFru(f);
  }catch(e){ document.getElementById('machine-info').textContent='ERR: '+e+' — is the dashboard running?'; }
  finally{ updateStats.busy=false; }
}

async function loadInv(){ const el=document.getElementById('inv-info'); el.textContent='...'; try{ el.textContent=JSON.stringify(await (await fetch('/api/inventory')).json(),null,2);}catch(e){ el.textContent='ERR '+e; } }
async function loadHelp(){ const el=document.getElementById('help-info'); try{ const d=await (await fetch('/api/readme/'+lang)).json(); el.textContent=d.content||JSON.stringify(d);}catch(e){ el.textContent='ERR '+e; } }
async function loadSec(){ const el=document.getElementById('sec-info'); el.textContent='...'; try{ const d=await (await fetch('/api/security')).json(); let out=''; Object.keys(d).forEach(k=>{ const st=d[k].status==='not_configured'?'[INFO] ':(d[k].ok?'[OK] ':'[WARN] '); out+=st+k+'\n'+(d[k].output||'').slice(0,4000)+'\n\n'; }); el.textContent=out; }catch(e){ el.textContent='ERR '+e; } }

// Can I Run It
async function loadProfiles(){
  const sel=document.getElementById('profile-select'); if(sel.options.length) return;
  try{
    const d=await (await fetch('/api/profiles')).json();
    (d.profiles||[]).forEach(p=>{ const o=document.createElement('option'); o.value=p.id; o.textContent=p.name+' ['+p.category+']'; sel.appendChild(o); });
  }catch(e){ const o=document.createElement('option'); o.textContent='Failed to load profiles'; sel.appendChild(o); }
}
async function runCanI(){
  const id=document.getElementById('profile-select').value; const out=document.getElementById('can-i-result'); out.textContent='Checking...';
  try{
    const r=await fetch('/api/can-i-run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({profile_id:id})});
    const d=await r.json(); out.textContent='';
    const box=mk('div','verdict'); box.appendChild(mk('div',null,d.name||d.profile||'Profile')); box.appendChild(mk('div','small','Overall: '+(d.overall||'unknown').toUpperCase()));
    const grid=mk('div','verdict-grid');
    Object.entries(d.checks||{}).forEach(([k,v])=>{ const item=mk('div','verdict-item'); item.appendChild(mk('div',null,k.toUpperCase()+': '+(v.status||'?'))); item.appendChild(mk('div','small',v.detail||'')); grid.appendChild(item); });
    box.appendChild(grid); out.appendChild(box);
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
const keyLog=[]; function pushKeyLog(s){ keyLog.unshift(new Date().toLocaleTimeString()+' '+s); if(keyLog.length>40) keyLog.pop(); document.getElementById('key-log').textContent=keyLog.join('\n'); }
window.addEventListener('keydown',e=>{ if(document.getElementById('test').style.display!=='none') pushKeyLog('keydown: '+e.code+' ('+e.key+')'); });
window.addEventListener('keyup',e=>{ if(document.getElementById('test').style.display!=='none') pushKeyLog('keyup: '+e.code); });
window.addEventListener('mousedown',e=>{ if(document.getElementById('test').style.display!=='none') pushKeyLog('mousedown: button='+e.button); });
function clearKeyLog(){ keyLog.length=0; document.getElementById('key-log').textContent='Waiting for input...'; }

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
  frame.src=loaderPath;
  frame.onload=()=>{ frame.contentWindow.postMessage({type, name:f.name, url}, '*'); };
}
function loadDos(){ loadFileToFrame('dos-file','dos-frame','/static/emulators/dos.html','dos'); }
function loadNostalgist(){ loadFileToFrame('nost-file','nost-frame','/static/emulators/nostalgist.html','nostalgist'); }
function loadRuffle(){ loadFileToFrame('swf-file','ruffle-frame','/static/emulators/ruffle.html','ruffle'); }

function bindEvents(){
  const on=(id,fn)=>{ const el=document.getElementById(id); if(el) el.addEventListener('click',fn); };
  on('langbtn', toggleLang);
  on('themebtn', toggleTheme);
  on('font-plus', ()=>fontSize(1));
  on('font-minus', ()=>fontSize(-1));
  on('checkbtn', updateStats);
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
  on('btn-load-dos', loadDos);
  on('btn-load-nost', loadNostalgist);
  on('btn-load-ruffle', loadRuffle);
  document.querySelectorAll('[data-tab]').forEach(btn=>btn.addEventListener('click',()=>tab(btn.dataset.tab)));
}

bindEvents();
setInterval(updateStats, 5000);
updateStats();
pollGamepads();
