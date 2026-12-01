# OpenHMM — ThinkPad Doctor

[![CI](https://github.com/twojlogin/openhmm/actions/workflows/ci.yml/badge.svg)](https://github.com/twojlogin/openhmm/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)

OpenHMM is a free, local, read-only hardware dashboard for Lenovo ThinkPad laptops running Linux. It shows live hardware health, repair info, local hardware testers, and offline tools — without cloud, telemetry, or external API calls.

> Want to see it in action? Record a quick demo with `./demo.sh` (X11 + ffmpeg) and attach `demo.gif` to your PR/issue.

## Quick start

```bash
./install.sh            # one-command setup: checks Python, creates .venv, installs deps
# ./install.sh --clean  # optional: remove .venv/caches and reinstall from scratch
./status                # terminal summary
./dashboard             # local web UI: http://127.0.0.1:5066
```

> You can also run `./install` (same as `./install.sh`). If you downloaded a ZIP and lost executable bits, use `bash install.sh`.

## What you get

- **Under the Hood**: DMI/model, BIOS, CPU, RAM, GPU (`/sys/class/drm` + `lspci` fallback), storage (`lsblk`), live temps, fan RPM, and per-battery wear/health reported separately from thermals/fan.
- **Can I Run It (100% local)**: compares detected hardware against local JSON profiles (`src/data/profiles.json`) for classic/retro and emulator scenarios. No external API calls. Select a profile and get a green/yellow/red verdict.
- **Interactive Hardware Testers (local JS, no CDN)**:
  - Gamepad tester (`navigator.getGamepads()` + `requestAnimationFrame`)
  - Audio L/R/stereo test tones + mic meter (Web Audio API, no external audio files)
  - Keyboard/mouse/TrackPoint event tester
  - Display dead-pixel fullscreen color cycler
- **Sandboxed Offline Retro Emulators**: local loader pages for DOS (`js-dos`), Arcade/Consoles (`Nostalgist.js` with local `resolveCoreJs`/`resolveCoreWasm`), and Flash (`Ruffle`). Clickable `roms/` list, controls/keybinding hints, and local setup script. Large WASM/core binaries are not bundled in git.
- **FRU / Repair**: part numbers, localized EN/PL descriptions/steps, official Lenovo HMM/support links.
- **Security Bridge**: read-only integration with `tools/security-rocket`. You can run checks in-app or generate a report manually with `./tools/run_security_report.sh` and load the JSON in the dashboard (no sudo/password prompt in the web UI).

## CLI

```bash
./status                 # human-readable summary (English default)
./status --lang pl       # Polish output
./status --json          # include raw JSON payload
./status --full          # full hardware inventory
./status --sec           # read-only security-rocket reports
./status --check         # script-friendly health verdict (exit 0/1/2)
```

## API endpoints

| Endpoint | Description |
|---|---|
| `GET /api/hardware` | Machine, sensors, fan, battery, CPU, memory, distro, GPU, storage, batteries_detail |
| `GET /api/health` | Health verdict; battery wear reported separately from system thermals/fan |
| `GET /api/inventory` | Full hardware inventory |
| `GET /api/inventory?show_serial=true` | Inventory including serials/UUIDs |
| `GET /api/fru/{model}?lang=en|pl` | FRU/repair data with localized fields |
| `GET /api/lang/{lang}` | UI strings (`en` or `pl`) |
| `GET /api/readme/{lang}` | README content (`en` or `pl`) |
| `GET /api/security` | Read-only security-rocket bridge output |
| `GET /api/profiles` | Local Can I Run It profiles |
| `POST /api/can-i-run` | Match detected hardware against a local profile (`{"profile_id":"..."}`) |
| `GET /api/roms` | List allowlisted files in local `roms/` directory |
| `GET /roms/<filename>` | Serve allowlisted local ROM/SWF file (no arbitrary path/URL fetch) |

## Security notes

- Dashboard binds to **`127.0.0.1`** by default, `debug=False`.
- No `shell=True`, no `eval`, no `exec` on user-supplied input. System commands use argv lists.
- Jinja2 autoescaping is enabled; dynamic data is rendered safely. External Lenovo links use `https://` with `rel="noopener noreferrer"`.
- Missing `/sys`/`/proc` sensors/files return `N/A` instead of crashing views.
- Security headers include `X-Content-Type-Options: nosniff` and a restrictive CSP (`default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; ...; object-src 'none'`).
- The bundled `tools/security-rocket/` integration is **read-only**. Modifying scripts are blocked by `src/core/sec_bridge.py`. For sudo-requiring checks, use `./tools/run_security_report.sh` and load the generated JSON in the dashboard.

## Emulator setup (local, no CDN)

Large engine binaries are not committed. Run the best-effort local setup:

```bash
./tools/setup_emulators.sh
```

It downloads Ruffle/js-dos/Nostalgist engine files and attempts to download common libretro cores locally (best-effort). If a core cannot be downloaded, place it manually in `src/core/static/emulators/nostalgist/cores/`.

Manual layout:
- **DOS (js-dos)**: `js-dos/js-dos.js` (+ assets)
- **Nostalgist.js**: `nostalgist/nostalgist.umd.js` and cores in `nostalgist/cores/` (e.g. `fbneo_libretro.js/.wasm`, `mame2003_plus_libretro.js/.wasm`)
- **Ruffle**: `ruffle/ruffle.js` (+ assets)

Nostalgist loaders use local resolvers:
- `resolveCoreJs(core) => /static/emulators/nostalgist/cores/${core}_libretro.js`
- `resolveCoreWasm(core) => /static/emulators/nostalgist/cores/${core}_libretro.wasm`

ROMs/SWFs can be loaded from the browser file picker (Blob URL) or placed in local `roms/` (allowlisted extensions only).

## Development

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m pytest
```

## License

MIT — see [LICENSE](LICENSE).
