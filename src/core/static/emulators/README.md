# Local Emulator Engines (not bundled in git)

This directory contains local loader pages. Large WASM/core binaries are intentionally **not** committed.
Place self-hosted engine files locally under this directory. No CDN is used.

## DOS (js-dos)
- Put js-dos self-hosted build in `js-dos/` (at least `js-dos.js` and required assets).
- Loader: `dos.html` / `dos-loader.js`

## Arcade/Consoles (Nostalgist.js)
- Put `nostalgist.umd.js` in `nostalgist/`.
- Put libretro cores in `nostalgist/cores/`, e.g.:
  - `fbneo_libretro.js` + `fbneo_libretro.wasm`
  - `mame2003_plus_libretro.js` + `mame2003_plus_libretro.wasm`
  - `fceumm_libretro.js` + `fceumm_libretro.wasm`
- Loader uses local resolvers:
  - `resolveCoreJs(core) => /static/emulators/nostalgist/cores/${core}_libretro.js`
  - `resolveCoreWasm(core) => /static/emulators/nostalgist/cores/${core}_libretro.wasm`

## Flash (Ruffle)
- Put Ruffle self-hosted build in `ruffle/` (e.g. `ruffle.js` and associated wasm/assets).
- Loader: `ruffle.html` / `ruffle-loader.js`

## Security
- Emulators are loaded in sandboxed iframes.
- No external CDN scripts/styles.
- ROM/SWF files are loaded from local file picker (Blob URL) or allowlisted `roms/` directory via Flask `send_from_directory`.
