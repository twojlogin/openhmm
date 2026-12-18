/**
 * Browser-side hardware detection for OpenHMM (separate tab).
 * Adapted from hardware-detect.js (MATRIXHUNT ULTIMATE, MIT, Arkadiusz Slowik).
 * Local-only browser APIs: WebGL, navigator, screen, Gamepad, WebGPU, Battery.
 */
class BrowserHardwareDetector {
  async detectAll() {
    return {
      gpu: this.detectGPU(),
      cpu: this.detectCPU(),
      ram: this.detectRAM(),
      display: await this.detectDisplay(),
      controller: await this.detectController(),
      webgpu: await this.detectWebGPU(),
      browser: this.detectBrowser(),
      os: this.detectOS(),
      battery: await this.detectBattery(),
      timestamp: new Date().toISOString(),
    };
  }
  detectGPU() {
    const canvas = document.createElement('canvas');
    let gl = canvas.getContext('webgl2') || canvas.getContext('webgl');
    if (!gl) return { vendor: 'Unknown', renderer: 'WebGL not supported', supportsWebGL2: false, masked: true };
    const debugInfo = gl.getExtension('WEBGL_debug_renderer_info');
    let vendor = 'Unknown', renderer = 'Unknown';
    if (debugInfo) {
      vendor = gl.getParameter(debugInfo.UNMASKED_VENDOR_WEBGL) || 'Unknown';
      renderer = gl.getParameter(debugInfo.UNMASKED_RENDERER_WEBGL) || 'Unknown';
    } else {
      vendor = gl.getParameter(gl.VENDOR) || 'Unknown';
      renderer = gl.getParameter(gl.RENDERER) || 'Unknown';
    }
    const supportsWebGL2 = !!canvas.getContext('webgl2');
    const rLow = String(renderer || '').toLowerCase().trim();
    const masked = !renderer || rLow === 'unknown' || rLow === 'webgl';
    return { vendor, renderer, supportsWebGL2, masked, viaANGLE: rLow.includes('angle') };
  }
  detectCPU() {
    const cores = navigator.hardwareConcurrency || 0;
    let tier = 'unknown';
    if (cores >= 16) tier = 'excellent';
    else if (cores >= 8) tier = 'good';
    else if (cores >= 6) tier = 'ok';
    else if (cores >= 4) tier = 'fair';
    else if (cores >= 2) tier = 'weak';
    else if (cores > 0) tier = 'very-weak';
    return { cores, tier };
  }
  detectRAM() {
    const gb = navigator.deviceMemory || 0;
    let tier = 'unknown';
    if (gb >= 32) tier = 'excellent';
    else if (gb >= 16) tier = 'good';
    else if (gb >= 8) tier = 'ok';
    else if (gb >= 4) tier = 'fair';
    else if (gb >= 2) tier = 'weak';
    else if (gb > 0) tier = 'very-weak';
    return { gb, tier, available: gb > 0, capped: gb === 8, hidden: gb === 0 };
  }
  measureRefreshRate(frames = 30) {
    return new Promise(resolve => {
      if (typeof requestAnimationFrame !== 'function') { resolve(null); return; }
      const deltas = []; let last = null; let rafId = null; let done = false;
      const finish = () => {
        if (done) return; done = true; if (rafId !== null) cancelAnimationFrame(rafId);
        if (deltas.length < 2) { resolve(null); return; }
        deltas.sort((a,b)=>a-b); const median = deltas[Math.floor(deltas.length/2)];
        resolve(median > 0 ? Math.round(1000/median) : null);
      };
      const tick = (now) => {
        if (last !== null) { deltas.push(now-last); if (deltas.length >= frames) { finish(); return; } }
        last = now; rafId = requestAnimationFrame(tick);
      };
      rafId = requestAnimationFrame(tick); setTimeout(finish, 2000);
    });
  }
  async detectDisplay() {
    const estimatedHz = await this.measureRefreshRate();
    return {
      width: screen.width, height: screen.height,
      availWidth: screen.availWidth, availHeight: screen.availHeight,
      colorDepth: screen.colorDepth,
      pixelRatio: window.devicePixelRatio || 1,
      estimatedHz,
      isRetina: (window.devicePixelRatio || 1) >= 2,
    };
  }
  async detectController() {
    let gamepads = [];
    const read = () => { try { if (navigator.getGamepads) return Array.from(navigator.getGamepads()).filter(Boolean); } catch(e){} return []; };
    gamepads = read();
    if (!gamepads.length && typeof window !== 'undefined' && typeof window.addEventListener === 'function') {
      gamepads = await new Promise((resolve) => {
        let done = false;
        const finish = () => { if (done) return; done = true; window.removeEventListener('gamepadconnected', finish); resolve(read()); };
        window.addEventListener('gamepadconnected', finish);
        setTimeout(finish, 1200);
      });
    }
    const controllers = gamepads.map(gp => {
      const id = String(gp.id || 'Unknown');
      const l = id.toLowerCase();
      let type = 'Unknown';
      if (l.includes('xbox') || l.includes('xinput') || l.includes('microsoft')) type = 'Xbox';
      else if (l.includes('playstation') || l.includes('sony') || l.includes('dualshock') || l.includes('dualsense')) type = 'PlayStation';
      else if (l.includes('nintendo') || l.includes('switch') || l.includes('pro controller')) type = 'Switch Pro';
      else if (l.includes('8bitdo')) type = '8BitDo';
      else if (gp.mapping === 'standard') type = 'Standard (XInput)';
      return { id, type, axes: gp.axes ? gp.axes.length : 0, buttons: gp.buttons ? gp.buttons.length : 0, mapping: gp.mapping || 'standard' };
    });
    return { connected: controllers.length > 0, count: controllers.length, controllers };
  }
  async detectWebGPU() {
    let webgpu = false;
    try { if (navigator.gpu) { const adapter = await navigator.gpu.requestAdapter(); webgpu = !!adapter; } } catch(e) { webgpu = false; }
    const canvas = document.createElement('canvas');
    const webgl2 = !!canvas.getContext('webgl2');
    return { webgpu, webgl2, supported: webgpu, unknown: !webgpu, note: 'Vulkan is not detectable from a browser; WebGPU is used as proxy.' };
  }
  detectBrowser() {
    const ua = navigator.userAgent || '';
    let name = 'Unknown', version = 'Unknown';
    if (ua.includes('OPR/') || ua.includes('Opera')) { name='Opera'; version=(ua.split('OPR/')[1]||ua.split('Opera/')[1]||'').split(' ')[0]||'Unknown'; }
    else if (ua.includes('SamsungBrowser')) { name='Samsung Internet'; version=(ua.split('SamsungBrowser/')[1]||'').split(' ')[0]||'Unknown'; }
    else if (ua.includes('Vivaldi/')) { name='Vivaldi'; version=(ua.split('Vivaldi/')[1]||'').split(' ')[0]||'Unknown'; }
    else if (ua.includes('YaBrowser')) { name='Yandex'; version=(ua.split('YaBrowser/')[1]||'').split(' ')[0]||'Unknown'; }
    else if (ua.includes('Edg/')) { name='Edge'; version=(ua.split('Edg/')[1]||'').split(' ')[0]||'Unknown'; }
    else if (ua.includes('Firefox/')) { name='Firefox'; version=(ua.split('Firefox/')[1]||'').split(' ')[0]||'Unknown'; }
    else if (ua.includes('Chrome/')) { name='Chrome'; version=(ua.split('Chrome/')[1]||'').split(' ')[0]||'Unknown'; }
    else if (ua.includes('Safari/') && ua.includes('Version/')) { name='Safari'; version=(ua.split('Version/')[1]||'').split(' ')[0]||'Unknown'; }
    try { if (navigator.brave && navigator.brave.isBrave) name='Brave'; } catch(e) {}
    return { name, version, userAgent: ua };
  }
  detectOS() {
    const ua = navigator.userAgent || '';
    let name='Unknown', arch='Unknown';
    if (ua.includes('Windows NT 10.0')) name='Windows 10/11';
    else if (ua.includes('Windows')) name='Windows';
    else if (ua.includes('Android')) name='Android';
    else if (/iPhone|iPad|iPod/.test(ua)) name='iOS';
    else if (ua.includes('CrOS')) name='ChromeOS';
    else if (ua.includes('Mac OS X')) name='macOS';
    else if (ua.includes('Linux')) name='Linux';
    if (ua.includes('x64') || ua.includes('x86_64') || ua.includes('Win64') || ua.includes('WOW64')) arch='x64';
    else if (ua.includes('arm64') || ua.includes('aarch64')) arch='arm64';
    else if (ua.includes('arm')) arch='arm32';
    else arch='x86';
    return { name, arch };
  }
  async detectBattery() {
    try {
      if ('getBattery' in navigator) {
        const b = await navigator.getBattery();
        return { available:true, charging:!!b.charging, level:Math.round((b.level||0)*100), chargingTime:b.chargingTime, dischargingTime:b.dischargingTime };
      }
    } catch(e) {}
    return { available:false };
  }
}

function renderBrowserDetect(hw, containerId) {
  const el = document.getElementById(containerId);
  if (!el) return;
  const esc = (v) => String(v == null ? '' : v).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const gpuColor = hw.gpu && !hw.gpu.masked ? 'var(--ok)' : 'var(--warn)';
  const ramText = hw.ram.hidden ? 'Unknown (browser hides it)' : (hw.ram.capped ? '8 GB (Chromium cap, may be more)' : hw.ram.gb + ' GB');
  const ctrl = hw.controller.connected
    ? `<span style="color:var(--ok)">${esc(hw.controller.count)} connected (${esc(hw.controller.controllers.map(c=>c.type).join(', '))})</span>`
    : '<span style="color:var(--muted)">None detected (press a button and re-scan)</span>';
  const webgpuText = hw.webgpu.supported ? 'YES (WebGPU)' : (hw.webgpu.webgl2 ? 'WebGL2 only (Vulkan unknown)' : 'NO');
  const webgpuColor = hw.webgpu.supported ? 'var(--ok)' : 'var(--warn)';
  const bat = hw.battery.available ? `${hw.battery.level}% ${hw.battery.charging ? '(charging)' : '(discharging)'}` : 'N/A';
  el.innerHTML = `
    <div class="kv">
      <div class="k">GPU (WebGL)</div><div style="color:${gpuColor}">${esc(hw.gpu.renderer)} ${hw.gpu.masked?'<span class="small">(masked/estimated)</span>':''}</div>
      <div class="k">GPU vendor</div><div>${esc(hw.gpu.vendor)}</div>
      <div class="k">CPU cores</div><div>${hw.cpu.cores || 'Unknown'} <span class="small">[${esc(hw.cpu.tier)}]</span></div>
      <div class="k">RAM (browser)</div><div>${esc(ramText)} <span class="small">[${esc(hw.ram.tier)}]</span></div>
      <div class="k">Display</div><div>${esc(hw.display.width)}x${esc(hw.display.height)} @ ${esc(hw.display.pixelRatio)}x DPR, ${hw.display.estimatedHz ? esc(hw.display.estimatedHz)+' Hz (measured)' : 'Hz unknown'}</div>
      <div class="k">Gamepad</div><div>${ctrl}</div>
      <div class="k">WebGPU/Vulkan proxy</div><div style="color:${webgpuColor}">${webgpuText}</div>
      <div class="k">Browser</div><div>${esc(hw.browser.name)} ${esc(hw.browser.version)}</div>
      <div class="k">OS (UA)</div><div>${esc(hw.os.name)} ${esc(hw.os.arch)}</div>
      <div class="k">Battery (browser)</div><div>${esc(bat)}</div>
    </div>
    <div class="small" style="margin-top:10px">Browser-side check uses WebGL/navigator APIs and may be masked by privacy settings. For real Linux hardware data use the main "Check my computer" / diagnose.</div>`;
}
