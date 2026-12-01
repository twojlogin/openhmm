function msg(t){ document.getElementById('msg').textContent = t; }
function loadScript(src){ return new Promise((res,rej)=>{ const s=document.createElement('script'); s.src=src; s.onload=res; s.onerror=()=>rej(new Error('missing '+src)); document.head.appendChild(s); }); }
window.addEventListener('message', async (ev)=>{
  const d=ev.data||{}; if(d.type!=='dos') return;
  try{
    if(!window.Dos){
      await loadScript('/static/emulators/js-dos/js-dos.js');
    }
    if(!window.Dos){ msg('js-dos engine not found. Place js-dos files in /static/emulators/js-dos/.'); return; }
    document.getElementById('dos').innerHTML='';
    window.Dos(document.getElementById('dos'), { url: d.url });
    msg('Loaded: '+d.name);
  }catch(e){ msg('DOS engine unavailable. Place js-dos self-hosted files in src/core/static/emulators/js-dos/. Error: '+e.message); }
});
msg('Ready. Place js-dos engine files in src/core/static/emulators/js-dos/ (not bundled in git).');