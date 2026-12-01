function msg(t){ document.getElementById('msg').textContent=t; }
function loadScript(src){ return new Promise((res,rej)=>{ const s=document.createElement('script'); s.src=src; s.onload=res; s.onerror=()=>rej(new Error('missing '+src)); document.head.appendChild(s); }); }
function coreFromName(name){
  const n=name.toLower();
  if(n.endsWith('.nes')) return 'fceumm';
  if(n.endsWith('.sfc')||n.endsWith('.smc')) return 'snes9x';
  if(n.endsWith('.gb')||n.endsWith('.gbc')) return 'gambatte';
  if(n.endsWith('.gba')) return 'mgba';
  if(n.endsWith('.zip')||n.endsWith('.7z')) return 'fbneo'; // arcade default; user can adjust
  return 'fbneo';
}
window.addEventListener('message', async (ev)=>{
  const d=ev.data||{}; if(d.type!=='nostalgist') return;
  try{
    if(!window.Nostalgist){
      await loadScript('/static/emulators/nostalgist/nostalgist.umd.js');
    }
    if(!window.Nostalgist){ msg('Nostalgist not found. Place files in /static/emulators/nostalgist/.'); return; }
    msg('Launching '+d.name+'...');
    const core = coreFromName(d.name);
    await window.Nostalgist.launch({
      element: document.getElementById('root'),
      core,
      rom: d.url,
      resolveCoreJs(core){ return `/static/emulators/nostalgist/cores/${core}_libretro.js`; },
      resolveCoreWasm(core){ return `/static/emulators/nostalgist/cores/${core}_libretro.wasm`; },
    });
    msg('Running: '+d.name+' ('+core+')');
  }catch(e){ msg('Nostalgist unavailable or core missing. Place nostalgist.umd.js and cores in src/core/static/emulators/nostalgist/. Error: '+e.message); }
});
msg('Ready. Nostalgist uses local resolveCoreJs/resolveCoreWasm under /static/emulators/nostalgist/cores/.');