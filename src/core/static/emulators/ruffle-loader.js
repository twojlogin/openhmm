function msg(t){ document.getElementById('msg').textContent=t; }
function loadScript(src){ return new Promise((res,rej)=>{ const s=document.createElement('script'); s.src=src; s.onload=res; s.onerror=()=>rej(new Error('missing '+src)); document.head.appendChild(s); }); }
window.addEventListener('message', async (ev)=>{
  const d=ev.data||{}; if(d.type!=='ruffle') return;
  try{
    if(!window.RufflePlayer){
      await loadScript('/static/emulators/ruffle/ruffle.js');
    }
    const rp = window.RufflePlayer;
    if(!rp){ msg('Ruffle not found. Place self-hosted Ruffle files in /static/emulators/ruffle/.'); return; }
    const r = rp.newest();
    const player = r.createPlayer();
    const container=document.getElementById('player'); container.innerHTML=''; container.appendChild(player);
    await player.load(d.url);
    msg('Loaded: '+d.name);
  }catch(e){ msg('Ruffle unavailable. Place self-hosted Ruffle files in src/core/static/emulators/ruffle/. Error: '+e.message); }
});
msg('Ready. Place Ruffle self-hosted build in src/core/static/emulators/ruffle/ (not bundled in git).');