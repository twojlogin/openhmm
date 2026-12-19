# OpenHMM — ThinkPad Doctor

[![CI](https://github.com/twojlogin/openhmm/actions/workflows/ci.yml/badge.svg)](https://github.com/twojlogin/openhmm/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)

OpenHMM is a free, local, read-only hardware dashboard for Lenovo ThinkPad laptops running Linux. It shows live hardware health, repair info, local hardware testers, and offline tools — without cloud, telemetry, or external API calls.

> Optional: record a demo GIF for GitHub with `./demo.sh` (requires X11 + `ffmpeg`). By default it starts `./dashboard`, opens it, and records `demo.gif` (20s). Options: `./demo.sh -h`.

## Quick start

```bash
./install.sh            # bootstrap: checks Python, creates .venv, installs deps
# ./install.sh --clean  # optional: remove .venv/caches and reinstall from scratch
./status                # terminal summary (or ./status.sh)
./start.sh              # start dashboard (same as ./dashboard)
./dashboard             # local web UI: http://127.0.0.1:5066
./stop.sh               # stop dashboard started from this repo
```

> You can also run `./install` (same as `./install.sh`). If you downloaded a ZIP and lost executable bits, use `bash install.sh`.
> If Python >= 3.10 / venv is missing, OpenHMM prints manual install commands and exits — it does **not** install system packages with `sudo` automatically.

## What you get

- **Under the Hood**: DMI/model, BIOS, CPU, RAM, GPU (`/sys/class/drm` + `lspci` fallback), storage (`lsblk`), live temps, fan RPM, and per-battery wear/health reported separately from thermals/fan.
- **Computer Diagnose (100% local)**: full local check (`CPU/RAM/disk/GPU/temp/fan/battery`) with verdicts and notes. Available as `./status --diagnose`, `GET /api/diagnose`, and in the dashboard ("Check my computer" + Export JSON).
- **Can I Run It (100% local)**: compares detected hardware against local JSON profiles (`src/data/profiles.json`) for classic/retro and emulator scenarios. No external API calls. Select a profile and get a green/yellow/red verdict.
- **Interactive Hardware Testers (local JS, no CDN)**:
  - Gamepad tester (`navigator.getGamepads()` + `requestAnimationFrame`)
  - Audio L/R/stereo test tones + mic meter (Web Audio API, no external audio files)
  - Keyboard/mouse/TrackPoint event tester
  - Display dead-pixel fullscreen color cycler
- **Browser Detect tab**: optional browser-side check (WebGL/navigator/screen/WebGPU/battery). Useful as a quick view, but it can be masked by privacy settings; real Linux hardware data stays in Diagnose.
- **Sandboxed Offline Retro Emulators**: local loader pages for DOS (`js-dos`), Arcade/Consoles (`Nostalgist.js` with local `resolveCoreJs`/`resolveCoreWasm`), and Flash (`Ruffle`). Collapsible engine cards, local `roms/` loader, and local setup script. Large WASM/core binaries are not bundled in git.
- **FRU / Repair**: local FRU/HMM entries with official Lenovo links. Unknown models return an honest fallback (no fake FRU numbers) with MTM/Parts Lookup guidance.
- **Local machine profile**: download your machine JSON template or save a local FRU override to `~/.config/openhmm/fru_local.json` (merged automatically, offline).
- **Security Bridge**: read-only integration with `tools/security-rocket`. You can run checks in-app or generate a report manually with `./tools/run_security_report.sh` and load the JSON in the dashboard (no sudo/password prompt in the web UI).

## CLI

```bash
./status                 # human-readable summary (English default)
./status --lang pl       # Polish output
./status --json          # include raw JSON payload
./status --full          # full hardware inventory
./status --sec           # read-only security-rocket reports
./status --check         # script-friendly health verdict (exit 0/1/2)
./status --diagnose      # full local computer check (CPU/RAM/GPU/disk/temps/battery/fan)

# Dashboard token helpers
./status --token-generate  # generate strong token, save to default token file (0600), print once
./status --token-path      # print default token file path
./dashboard --token-generate
./dashboard --token-path

# Cloudflare Tunnel helpers
./dashboard --tunnel                 # quick tunnel (ephemeral trycloudflare URL)
./dashboard --tunnel quick           # same as above
./dashboard --tunnel named --tunnel-name <name>  # named tunnel (stable hostname)
./dashboard --tunnel named --tunnel-config ~/.cloudflared/config.yml
```

## Dashboard authentication (token)

The dashboard is local-first. By default it binds to `127.0.0.1` and does not require a token. For any non-local exposure, use a token.

### Token sources (priority)

1. `OPENHMM_TOKEN` environment variable
2. `OPENHMM_TOKEN_FILE` environment variable (path to a file containing the token)
3. Default file: `$XDG_CONFIG_HOME/openhmm/dashboard.token` or `~/.config/openhmm/dashboard.token`

If a token is configured, all routes are protected (`/`, `/static/*`, `/api/*`, `/roms/*`).

Accepted credentials:

- `Authorization: Bearer <token>`
- `X-OpenHMM-Token: <token>`
- `openhmm_token` HttpOnly cookie
- `?token=<token>` once (sets cookie and redirects to a clean URL)

### Generate and use a token

```bash
./status --token-generate
# Token saved: ~/.config/openhmm/dashboard.token
# Permissions: 0600 (owner read/write only)

OPENHMM_TOKEN_FILE=~/.config/openhmm/dashboard.token ./dashboard
# or just ./dashboard if you use the default token file path
```

Browser bootstrap: `http://127.0.0.1:5066/?token=<token>`  
API example:

```bash
curl -H "Authorization: Bearer <token>" http://127.0.0.1:5066/api/health
```

## Safe remote access (recommended: localhost + token + Cloudflare Tunnel)

Do **not** expose the dashboard directly to the internet on `0.0.0.0` unless you fully understand the risk. The preferred pattern is:

1. Keep OpenHMM bound to `127.0.0.1`.
2. Set a strong token.
3. Use a tunnel/VPN that provides TLS and access control.

### Option A: Cloudflare Tunnel (good practical default)

Cloudflare Tunnel (`cloudflared`) creates an outbound tunnel from your machine. You do not need router port forwarding.

#### Quick tunnel (easy, URL changes each run)

```bash
./dashboard --tunnel
# or explicitly:
./dashboard --tunnel quick
```

The helper checks for `cloudflared`, ensures a dashboard token exists (generates one into the default 0600 token file if missing), starts OpenHMM on `127.0.0.1`, and runs `cloudflared tunnel --url ...`. Treat the printed `trycloudflare.com` URL as sensitive.

Manual equivalent:

```bash
OPENHMM_TOKEN='long-random-secret' ./dashboard
cloudflared tunnel --url http://127.0.0.1:5066
```

#### Named tunnel (stable, same address)

Use a named Cloudflare Tunnel when you want the same hostname every time (for example `openhmm.example.com`). This requires a one-time Cloudflare Zero Trust setup.

```bash
# after you create/configure a named tunnel in Cloudflare
OPENHMM_CLOUDFLARE_TUNNEL='openhmm' ./dashboard --tunnel named

# or with an explicit config file
./dashboard --tunnel named --tunnel-config ~/.cloudflared/config.yml
./dashboard --tunnel named --tunnel-config ~/.cloudflared/config.yml --tunnel-name openhmm
```

Named tunnel gives you a stable address. **Better:** protect it with [Cloudflare Access](https://developers.cloudflare.com/cloudflare-one/access-controls/policies/) (SSO/MFA/policies). The OpenHMM app token is still useful as a second layer.

### Option B: Tailscale / VPN / SSH tunnel

These are also good options when you want private access without a public URL:

```bash
# SSH local port forward from another machine
ssh -L 5066:127.0.0.1:5066 user@your-thinkpad
# then open http://127.0.0.1:5066 locally
```

### If you really must bind non-localhost

OpenHMM refuses non-local binds by default. Remote bind requires both:

```bash
OPENHMM_ALLOW_REMOTE=1 OPENHMM_TOKEN='long-random-secret' OPENHMM_HOST=0.0.0.0 ./dashboard
```

This is **not** the recommended default. Prefer localhost + tunnel/VPN.

## API endpoints

| Endpoint | Description |
|---|---|
| `GET /api/hardware` | Machine, sensors, fan, battery, CPU, memory, distro, GPU, storage, batteries_detail |
| `GET /api/health` | Health verdict; battery wear reported separately from system thermals/fan |
| `GET /api/diagnose` | Full local computer check (CPU/RAM/GPU/disk/temps/battery/fan, no external APIs) |
| `GET /api/inventory` | Full hardware inventory |
| `GET /api/inventory?show_serial=true` | Inventory including serials/UUIDs |
| `GET /api/fru/{model}?lang=en|pl` | FRU/repair data with localized fields; unknown model returns `404` with honest fallback (no fake FRU numbers) |
| `GET /api/my-machine-profile` | Export current machine template (MTM/model + support links) as JSON |
| `POST /api/fru-local/save` | Save local FRU template/override to `~/.config/openhmm/fru_local.json` |
| `GET /api/lang/{lang}` | UI strings (`en` or `pl`) |
| `GET /api/readme/{lang}` | README content (`en` or `pl`) |
| `GET /api/security` | Read-only security-rocket bridge output |
| `GET /api/profiles` | Local Can I Run It profiles |
| `POST /api/can-i-run` | Match detected hardware against a local profile (`{"profile_id":"..."}`) |
| `GET /api/roms` | List allowlisted files in local `roms/` directory |
| `GET /roms/<filename>` | Serve allowlisted local ROM/SWF file (no arbitrary path/URL fetch) |

When `OPENHMM_TOKEN` is configured, send `Authorization: Bearer <token>` or `X-OpenHMM-Token`.

## Security notes

- Dashboard binds to **`127.0.0.1`** by default, `debug=False`.
- Non-local bind requires `OPENHMM_ALLOW_REMOTE=1` **and** `OPENHMM_TOKEN`. This is an explicit opt-in, not the default.
- Token auth can be enabled on localhost too via `OPENHMM_TOKEN` / `OPENHMM_TOKEN_FILE` / default token file.
- No `shell=True`, no `eval`, no `exec` on user-supplied input. System commands use argv lists.
- Jinja2 autoescaping is enabled; dynamic data is rendered safely. External Lenovo links use `https://` with `rel="noopener noreferrer"`.
- Missing `/sys`/`/proc` sensors/files return `N/A` instead of crashing views.
- Security headers include `X-Content-Type-Options: nosniff` and a restrictive CSP (`default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; ...; object-src 'none'`).
- `tools/security-rocket/` integration is **read-only** through the web bridge. Modifying scripts are blocked by `src/core/sec_bridge.py`. `OPENHMM_SEC_DIR` is accepted only when it resolves to the bundled `tools/security-rocket` directory.
- For sudo-requiring checks, run `./tools/run_security_report.sh` manually and load the generated JSON in the dashboard.
- `./install.sh` and `_ensure_env.sh` do not auto-install system packages with `sudo`; they print manual instructions if Python/venv is missing.
- `tools/setup_emulators.sh` validates archive members before extraction (blocks path traversal, absolute paths, links/devices). It still downloads "latest" artifacts without checksum pinning — review/pin before use in high-trust environments.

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
