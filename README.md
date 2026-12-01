# OpenHMM — ThinkPad Doctor

[![CI](https://github.com/twojlogin/openhmm/actions/workflows/ci.yml/badge.svg)](https://github.com/twojlogin/openhmm/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)

OpenHMM is a free, local, read-only hardware dashboard for Lenovo ThinkPad laptops running Linux. It shows what matters at a glance: temperatures, fan status, battery health, model information, FRU part numbers, and repair steps.

> Want to see it in action? Record a quick demo with `./demo.sh` (X11 + ffmpeg) and attach `demo.gif` to your PR/issue.

No accounts, no telemetry, no cloud. Just Python and your hardware.

## Quick start

```bash
./install.sh          # one-command setup: checks Python, creates .venv, installs deps
# ./install.sh --clean  # optional: remove .venv/caches and reinstall from scratch
./status              # terminal summary: ✅ / ⚠️ / ❌
./dashboard           # web UI: http://localhost:5066 (Hardware / Repair tabs)
```

> You can also run `./install` (same as `./install.sh`). If you downloaded a ZIP and lost executable bits, use `bash install.sh`.

## What you get

- **Model detection** from DMI (for example `20AN -> ThinkPad T440p`)
- **Live sensors** from `hwmon` (temperatures, limits from the kernel)
- **Fan status** from `thinkpad_acpi` / thinkfan
- **Battery status** including capacity, wear estimate, and cycle count when available
- **CPU and memory** summary
- **FRU / repair info** with part numbers and disassembly steps from Lenovo HMM references
- **Security bridge** (read-only) to external security-rocket scripts, if configured

## Health check

```bash
./status --check   # prints CHECK: ok/warn/crit, exit code 0/1/2
```

`./status` also reports battery wear (`wear%` = current full capacity vs. factory design capacity). Temperature thresholds come from kernel-reported limits when available, with safe fallbacks otherwise.

The same verdict is exposed as JSON at `http://localhost:5066/api/health`.

## CLI options

```bash
./status                 # human-readable summary (English by default)
./status --lang pl       # Polish output
./status --json          # include raw JSON payload
./status --full          # full hardware inventory
./status --sec           # read-only security-rocket reports
./status --check         # script-friendly health verdict
```

## API endpoints

| Endpoint | Description |
|---|---|
| `GET /api/hardware` | Machine, sensors, fan, battery, CPU, memory, distro |
| `GET /api/health` | Health verdict (ok/warn/crit/unknown) |
| `GET /api/inventory` | Full hardware inventory |
| `GET /api/inventory?show_serial=true` | Inventory including serials/UUIDs |
| `GET /api/fru/{model}` | FRU / repair data for a model |
| `GET /api/lang/{lang}` | UI strings (`en` or `pl`) |
| `GET /api/readme/{lang}` | README content (`en` or `pl`) |
| `GET /api/security` | Read-only security-rocket bridge output |

## Language

English is the default. Polish is available via `--lang pl` in the CLI and the language toggle in the web UI.

## Safety notes

- The hardware dashboard is **read-only** — it does not modify your system.
- The bundled `tools/security-rocket/` integration is **read-only**: OpenHMM only runs `preflight_check.sh`, `system_check.sh`, and `security_report.sh`. Modifying scripts are intentionally blocked by `src/core/sec_bridge.py`.
- `security-rocket` hardening scripts can change SSH/UFW/system settings. Run them manually, keep physical/console access, and read `tools/security-rocket/README.md` first.
- Override auto-detection with `OPENHMM_SEC_DIR=/path/to/security-rocket`.

## Development

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m pytest
```

## License

MIT — see [LICENSE](LICENSE).
