#!/usr/bin/env python3
import json, os
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
try:
    import sys_reader
except ImportError:
    from src.core import sys_reader

app = FastAPI(title="OpenHMM — ThinkPad Doctor")
BASE = os.path.dirname(os.path.abspath(__file__))

def load_lang(lang):
    p = os.path.join(BASE, "..", "data", f"{lang}.json")
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

@app.get("/api/lang/{lang}")
def api_lang(lang: str):
    return JSONResponse(load_lang(lang if lang in ("pl", "en") else "en"))

@app.get("/api/hardware")
def get_hardware_status():
    d = sys_reader.get_all()
    try:
        import distro as _distro
    except ImportError:
        from src.core import distro as _distro
    return {"machine": d["machine"], "sensors": d["sensors"], "fan": d["fan"],
            "battery": d["battery"], "cpu": d["cpu"], "memory": d["memory"],
            "distro": _distro.detect()}

@app.get("/api/fru/{model}")
def api_fru(model: str, lang: str = "en"):
    p = os.path.join(BASE, "..", "data", "fru_db.json")
    try:
        with open(p, encoding="utf-8") as f:
            db = json.load(f)
        entry = db.get(model)
        if not entry:
            return JSONResponse({"error": "model not in db", "models": list(db.keys())})
        lang = lang if lang in ("pl", "en") else "en"
        localized = json.loads(json.dumps(entry))  # deep copy
        for part in localized.get("parts", {}).values():
            if lang == "en":
                if part.get("desc_en"):
                    part["desc"] = part["desc_en"]
                if part.get("steps_en"):
                    part["steps_localized"] = part["steps_en"]
            else:
                if part.get("desc_pl"):
                    part["desc"] = part["desc_pl"]
                if part.get("steps"):
                    part["steps_localized"] = part["steps"]
        return JSONResponse(localized)
    except Exception:
        return JSONResponse({"error": "Failed to load FRU database"})

@app.get("/api/readme/{lang}")
def api_readme(lang: str):
    lang = lang if lang in ("pl", "en") else "en"
    fname = "README.md" if lang == "en" else "README.pl.md"
    for cand in (os.path.join(BASE, "..", "..", fname), os.path.join(BASE, "..", fname)):
        if os.path.exists(cand):
            try:
                with open(cand, encoding="utf-8") as f:
                    return JSONResponse({"lang": lang, "file": fname, "content": f.read()})
            except Exception:
                return JSONResponse({"error": "Failed to read README"})
    # Fallback: serve the main README
    for cand in (os.path.join(BASE, "..", "..", "README.md"), os.path.join(BASE, "..", "README.md")):
        if os.path.exists(cand):
            try:
                with open(cand, encoding="utf-8") as f:
                    return JSONResponse({"lang": lang, "file": "README.md", "content": f.read()})
            except Exception:
                pass
    return JSONResponse({"error": "README not found"})

@app.get("/api/inventory")
def api_inventory(show_serial: bool = False):
    try:
        import sys_reader as _sr
    except ImportError:
        from src.core import sys_reader as _sr
    return JSONResponse(_sr.get_inventory(redact=not show_serial))

@app.get("/api/health")
def api_health():
    try:
        import sys_reader as _sr
    except ImportError:
        from src.core import sys_reader as _sr
    return JSONResponse(_sr.assess_health(_sr.get_all()))

@app.get("/api/security")
async def api_security():
    # Run in parallel on threads: 3x60s sequentially would block the loop for ~3 min.
    # Now the ceiling is ~60s and the server keeps responding to other requests.
    import asyncio
    try:
        import sec_bridge
    except ImportError:
        from src.core import sec_bridge
    names = list(sec_bridge.READONLY_SCRIPTS)
    results = await asyncio.gather(
        *(asyncio.to_thread(sec_bridge.run_check, n, 60) for n in names))
    return JSONResponse(dict(zip(names, results)))

@app.get("/")
def get_dashboard():
    html = r"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>OpenHMM — ThinkPad Doctor</title>
<style>
:root{--bg:#090d09;--fg:#d7ffe0;--muted:#93b997;--bright:#f4fff6;--box:#111811;--pre:#0c140c;--bd:#2d5534;--btn:#7dff7d;--btnfg:#072007;--ok:#58d68d;--warn:#f4d03f;--crit:#ff7675;--info:#74b9ff;--link:#8fd3ff}
body.light{--bg:#f6faf6;--fg:#183218;--muted:#4f6f4f;--bright:#0b210b;--box:#ffffff;--pre:#eef4ee;--bd:#9dbf9d;--btn:#1f6b2a;--btnfg:#fff;--ok:#1f8f4a;--warn:#b9770e;--crit:#c0392b;--info:#2471a3;--link:#0b5ea8}
*{box-sizing:border-box} body{background:var(--bg);color:var(--fg);font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;padding:18px;font-size:15px;line-height:1.55;max-width:1240px;margin:0 auto}
a{color:var(--link);text-decoration:none} a:hover{text-decoration:underline}
h1{color:var(--bright);font-size:28px;margin:0} h3{color:var(--bright);font-size:16px;margin:0 0 10px}
.hero{display:grid;grid-template-columns:1fr auto;gap:14px;align-items:start;margin-bottom:14px}
.ascii{margin:0;color:var(--muted);font-size:12px;line-height:1.2;white-space:pre;overflow:auto}
.sub{color:var(--muted);margin-top:6px}.controls{display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end}
.controls button,.tabs button,button.action{background:transparent;color:var(--fg);border:1px solid var(--bd);padding:8px 12px;border-radius:8px;cursor:pointer;font:inherit}
button.primary{background:var(--btn);color:var(--btnfg);border-color:var(--btn);font-weight:700}
.tabs{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0}.tabs button.active{background:var(--btn);color:var(--btnfg);border-color:var(--btn);font-weight:700}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:12px}
.box{border:1px solid var(--bd);padding:14px;margin-bottom:12px;background:var(--box);border-radius:10px}
pre{background:var(--pre);border:1px solid var(--bd);padding:12px;max-height:360px;overflow:auto;font-size:13px;line-height:1.55;white-space:pre-wrap;margin:0;color:var(--fg);border-radius:8px}
.badge{display:inline-block;padding:2px 10px;border-radius:999px;font-size:12px;font-weight:700;border:1px solid var(--bd)}
.ok{color:var(--ok)} .warn{color:var(--warn)} .crit{color:var(--crit)} .info{color:var(--info)}
.kv{display:grid;grid-template-columns:150px 1fr;gap:4px 10px}.k{color:var(--muted)} .small{font-size:12px;color:var(--muted)}
.pills{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}.pill{border:1px solid var(--bd);border-radius:999px;padding:2px 10px;font-size:12px;color:var(--muted)}
.links a{display:inline-block;margin-right:12px;margin-top:6px}
.fru-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px;margin-top:12px}
.fru-part{border:1px solid var(--bd);border-radius:10px;padding:12px;background:var(--pre)}
.fru-part h4{margin:0 0 6px;color:var(--bright);font-size:15px}
.fru-meta{font-size:12px;color:var(--muted);margin-bottom:8px}
.fru-steps{margin:0;padding-left:18px}.fru-steps li{margin:4px 0}
</style></head>
<body>
<div class="hero">
  <div>
<pre class="ascii">  ____                   _   _ __  __ __  __
 / __ \                 | | | |  \/  |  \/  |
| |  | |_ __   ___ _ __ | |_| | \  / | \  / |
| |  | | '_ \ / _ \ '_ \|  _  | |\/| | |\/| |
| |__| | |_) |  __/ | | | | | | |  | | |  | |
 \____/| .__/ \___|_| |_|_| |_|_|  |_|_|  |_|
       | |        ThinkPad Doctor / local dashboard
       |_|        read-only . no cloud . no telemetry</pre>
    <h1 id="title">OpenHMM — ThinkPad Doctor</h1>
    <div class="sub" id="subtitle"></div>
    <div id="health-bar" class="small" style="margin-top:8px">Health: ...</div>
  </div>
  <div class="controls">
    <button id="langbtn" onclick="toggleLang()">PL</button>
    <button id="themebtn" onclick="toggleTheme()" title="Light / dark">☀/☾</button>
    <button onclick="fontSize(1)" title="Larger font">A+</button>
    <button onclick="fontSize(-1)" title="Smaller font">A−</button>
  </div>
</div>
<p><button id="checkbtn" class="primary" onclick="updateStats()">Check my computer</button></p>
<div class="tabs"><button id="t1" class="active" onclick="tab('hw')">Hardware</button><button id="t2" onclick="tab('fru')">Repair (FRU/HMM)</button><button id="t3" onclick="tab('help')">Help</button><button id="t4" onclick="tab('sec')">Security</button></div>

<div id="hw">
  <div class="grid">
    <div class="box"><h3>Machine</h3><div id="machine-info">...</div><div class="links" id="lenovo-links"></div></div>
    <div class="box"><h3 id="h-fan"></h3><pre id="fan-info"></pre><div class="small" style="margin-top:8px" id="fan-note"></div></div>
  </div>
  <div class="grid">
    <div class="box"><h3 id="h-sens"></h3><pre id="sensor-info"></pre></div>
    <div class="box"><h3 id="h-bat"></h3><pre id="bat-info"></pre></div>
  </div>
  <div class="box"><h3>Under the hood</h3><div class="small">Read-only data from DMI/sysfs/proc/hwmon. Missing values are shown as N/A.</div><pre id="under-hood" style="margin-top:10px"></pre></div>
  <div class="box"><h3 id="h-inv">Inventory</h3><button class="action" onclick="loadInv()">Show full hardware</button><pre id="inv-info" style="max-height:500px;margin-top:10px">Click to load (GPU/disks/RAM/network/USB/displays).</pre></div>
</div>

<div class="box" id="fru" style="display:none"><h3>FRU / HMM</h3><div class="small">Official Lenovo HMM/PDF links are external. OpenHMM does not send telemetry.</div><div id="fru-links" class="links" style="margin:8px 0"></div><div id="fru-info"></div></div>
<div class="box" id="help" style="display:none"><h3 id="h-help"></h3><pre id="help-info" style="max-height:500px"></pre></div>
<div class="box" id="sec" style="display:none"><h3 id="h-sec"></h3><div class="small" id="sec-note"></div><pre id="sec-info" style="max-height:500px;margin-top:10px"></pre></div>

<script>
let lang = localStorage.getItem('openhmm-lang') || 'en';
let L = {};
function mk(tag, cls, text){ const n=document.createElement(tag); if(cls) n.className=cls; if(text!=null) n.textContent=text; return n; }
function safeLink(url, label){ const a=mk('a',null,label); a.href=url; a.target='_blank'; a.rel='noopener noreferrer'; return a; }
function setLinks(el, items){ el.textContent=''; items.forEach(it=>el.appendChild(safeLink(it.url,it.label))); }
function setBadge(target, status){ const s=(status||'unknown').toLowerCase(); const cls=s==='ok'?'ok':s==='warn'?'warn':s==='crit'?'crit':'info'; target.appendChild(document.createTextNode(' ')); target.appendChild(mk('span','badge '+cls,s.toUpperCase())); }
async function loadLang(){
  let r = await fetch('/api/lang/' + lang); L = await r.json();
  document.documentElement.lang = lang;
  document.getElementById('title').textContent = L.title;
  document.getElementById('subtitle').textContent = L.subtitle;
  document.getElementById('checkbtn').textContent = L.check_pc;
  document.getElementById('t1').textContent = L.tab_hardware;
  document.getElementById('t2').textContent = L.tab_repair;
  document.getElementById('h-sens').textContent = L.sensors;
  document.getElementById('h-fan').textContent = L.fan;
  document.getElementById('h-bat').textContent = L.battery;
  document.getElementById('langbtn').textContent = L.lang_btn;
  document.getElementById('t3').textContent = L.tab_help || 'Help';
  document.getElementById('h-help').textContent = L.tab_help || 'Help';
  document.getElementById('t4').textContent = L.tab_security || 'Security';
  document.getElementById('h-sec').textContent = L.tab_security || 'Security';
  document.getElementById('sec-note').textContent = L.sec_note || '';
}
function toggleLang(){ lang = (lang === 'pl' ? 'en' : 'pl'); localStorage.setItem('openhmm-lang', lang); loadLang().then(updateStats); }
function toggleTheme(){ document.body.classList.toggle('light'); localStorage.setItem('openhmm-theme', document.body.classList.contains('light') ? 'light' : 'dark'); }
function fontSize(d){ const b=document.body; const cur=parseFloat(getComputedStyle(b).fontSize)||15; b.style.fontSize=Math.min(22,Math.max(13,cur+d))+'px'; localStorage.setItem('openhmm-fs', b.style.fontSize); }
(function initView(){ if(localStorage.getItem('openhmm-theme')==='light') document.body.classList.add('light'); const fs=localStorage.getItem('openhmm-fs'); if(fs) document.body.style.fontSize=fs; })();
function tab(w){
  for (const id of ['hw','fru','help','sec']) document.getElementById(id).style.display = id===w ? 'block':'none';
  document.getElementById('t1').className = w==='hw'?'active':'';
  document.getElementById('t2').className = w==='fru'?'active':'';
  document.getElementById('t3').className = w==='help'?'active':'';
  document.getElementById('t4').className = w==='sec'?'active':'';
  if(w==='help') loadHelp();
  if(w==='sec') loadSec();
}
async function loadHealth(){
  const bar=document.getElementById('health-bar');
  try{
    let h=await (await fetch('/api/health')).json();
    const t=h.temp||{}; const f=h.fan||{};
    bar.textContent='Health:';
    setBadge(bar,h.overall);
    bar.appendChild(mk('span','small',' temp '+(t.max==null?'?':t.max+'°C')+' / fan '+(f.status||'?')+' / wear '+(h.worst_wear_pct==null?'?':h.worst_wear_pct+'%')));
  }catch(e){ bar.textContent='Health: unavailable'; }
}
async function loadSec(){
  document.getElementById('sec-info').textContent='...';
  try{
    let r=await fetch('/api/security'); let d=await r.json(); let out='';
    for (const k of Object.keys(d)) { const st=d[k].status==='not_configured'?'[INFO] ':(d[k].ok?'[OK] ':'[WARN] '); out+=st+k+'\n'+d[k].output.slice(0,4000)+'\n\n'; }
    document.getElementById('sec-info').textContent=out;
  }catch(e){ document.getElementById('sec-info').textContent='ERR '+e; }
}
async function loadInv(){
  document.getElementById('inv-info').textContent='...';
  try{ let d=await (await fetch('/api/inventory')).json(); document.getElementById('inv-info').textContent=JSON.stringify(d,null,2); }
  catch(e){ document.getElementById('inv-info').textContent='ERR '+e; }
}
async function loadHelp(){
  try{ let d=await (await fetch('/api/readme/'+lang)).json(); document.getElementById('help-info').textContent=d.content||JSON.stringify(d); }
  catch(e){ document.getElementById('help-info').textContent='ERR '+e; }
}
function renderFru(f){
  const box=document.getElementById('fru-info'); box.textContent='';
  const links=document.getElementById('fru-links'); links.textContent='';
  if(f && f.hmm_pdf) links.appendChild(safeLink(f.hmm_pdf,'Official HMM / PDF'));
  links.appendChild(safeLink('https://pcsupport.lenovo.com/','Lenovo Support'));
  if(!f || f.error){ box.textContent=JSON.stringify(f||{},null,2); return; }
  const parts=f.parts||{};
  const names=Object.keys(parts);
  if(!names.length){ box.textContent=JSON.stringify(f,null,2); return; }
  const grid=mk('div','fru-grid');
  names.forEach(name=>{
    const p=parts[name]||{};
    const card=mk('div','fru-part');
    card.appendChild(mk('h4',null,name.replace(/_/g,' ')));
    const meta=mk('div','fru-meta');
    meta.textContent='FRU: '+(p.fru||'N/A');
    card.appendChild(meta);
    const desc=p.desc || p.desc_en || p.desc_pl || '';
    if(desc) card.appendChild(mk('div','small',desc));
    const steps=p.steps_localized || (lang==='en' ? p.steps_en : p.steps) || p.steps || [];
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
    let d=await (await fetch('/api/hardware')).json();
    if(!d.machine) throw new Error('bad hardware payload');
    const mi=document.getElementById('machine-info'); mi.textContent='';
    const kv=mk('div','kv');
    const addRow=(k,vNode)=>{ kv.appendChild(mk('div','k',k)); const v=mk('div'); if(typeof vNode==='string') v.textContent=vNode; else v.appendChild(vNode); kv.appendChild(v); };
    const dev=mk('div'); dev.textContent=d.machine.vendor+' - '+d.machine.model+' ['+d.machine.product_code+'] '; dev.appendChild(mk('span','badge '+(d.machine.supported?'ok':'warn'), d.machine.supported?'OK':'WARN'));
    addRow(L.device||'Device', dev);
    addRow('BIOS', (d.machine.bios_version||'N/A')+' ('+(d.machine.bios_date||'N/A')+')');
    addRow('CPU', (d.cpu.model||'N/A')+' ('+(d.cpu.cores??'N/A')+'C/'+(d.cpu.threads??'N/A')+'T)');
    addRow('Memory', d.memory.MemTotal ? Math.round(d.memory.MemTotal/1024/1024*10)/10+' GiB' : 'N/A');
    addRow('Distro', (d.distro.name||'N/A')+' / '+(d.distro.pkg_manager||'N/A'));
    mi.appendChild(kv);
    mi.appendChild(mk('div','small', d.machine.supported ? (L.supported||'supported') : (L.unsupported||'unsupported')));
    const links=document.getElementById('lenovo-links'); links.textContent='';
    const q=encodeURIComponent((d.machine.model||d.machine.product_code||'ThinkPad'));
    links.appendChild(safeLink('https://pcsupport.lenovo.com/us/en/search?query='+q+'&searchLocation=PSP_DOCS','Lenovo Support Search'));
    links.appendChild(safeLink('https://support.lenovo.com/','Lenovo Support'));
    document.getElementById('fan-note').textContent='thinkpad_acpi /proc/acpi/ibm/fan';
    document.getElementById('sensor-info').textContent=JSON.stringify(d.sensors,null,2);
    document.getElementById('fan-info').textContent=(L.level||'Level')+': '+(d.fan.level??'N/A')+' | '+(L.speed||'Speed')+': '+(d.fan.speed??'N/A')+' RPM';
    document.getElementById('bat-info').textContent=JSON.stringify(d.battery,null,2);
    const under={
      machine:d.machine, cpu:d.cpu, memory:{MemTotal:d.memory.MemTotal,MemAvailable:d.memory.MemAvailable,SwapTotal:d.memory.SwapTotal},
      fan:d.fan, distro:d.distro, sources:{dmi:'/sys/class/dmi/id/*', hwmon:'/sys/class/hwmon/*', fan:'/proc/acpi/ibm/fan', battery:'/sys/class/power_supply/BAT*'}
    };
    document.getElementById('under-hood').textContent=JSON.stringify(under,null,2);
    let f=await (await fetch('/api/fru/'+encodeURIComponent(d.machine.model)+'?lang='+lang)).json();
    renderFru(f);
  }catch(e){ document.getElementById('machine-info').textContent='ERR: '+e+' — is the dashboard running?'; }
  finally{ updateStats.busy=false; }
}
setInterval(updateStats, 5000); updateStats();
</script></body></html>"""
    # Prevent browsers from caching an old version of the page (missing tabs, etc.).
    return HTMLResponse(content=html, headers={"Cache-Control": "no-store, max-age=0"})

def serve():
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=5066)
