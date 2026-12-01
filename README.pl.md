# OpenHMM — ThinkPad Doctor

[![CI](https://github.com/twojlogin/openhmm/actions/workflows/ci.yml/badge.svg)](https://github.com/twojlogin/openhmm/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)

OpenHMM to darmowy, lokalny panel sprzętowy dla laptopów Lenovo ThinkPad z Linuxem. Pokazuje stan sprzętu, naprawy FRU/HMM, lokalne testery i narzędzia offline — bez chmury, telemetrii i zewnętrznych API.

## Szybki start

```bash
./install.sh            # instalacja: sprawdza Pythona, tworzy .venv, instaluje zależności
./status                # podsumowanie w terminalu
./dashboard             # lokalny panel web: http://127.0.0.1:5066
```

> Możesz też użyć `./install`. Jeśli pobrałeś ZIP i zgubiły się bity wykonywalności: `bash install.sh`.

## Co dostajesz

- **Co jest w tym komputerze / Pod maską**: model/DMI, BIOS, CPU, RAM, GPU (`/sys/class/drm` + fallback `lspci`), dyski (`lsblk`), temperatury na żywo, RPM wentylatora, osobno zużycie baterii (nie maskuje stanu termicznego/wentylatora).
- **Czy to pójdzie (100% lokalnie)**: porównuje wykryty sprzęt z lokalnymi profilami JSON (`src/data/profiles.json`) dla retro/emulatorów. Bez zewnętrznych API. Wynik zielony/żółty/czerwony.
- **Testery sprzętu (lokalny JS, bez CDN)**:
  - Gamepad (`navigator.getGamepads()` + `requestAnimationFrame`)
  - Audio L/P/Stereo + miernik mikrofonu (Web Audio API)
  - Klawiatura, mysz / TrackPoint (wizualne podświetlanie klawiszy)
  - Martwe piksele (pełnoekranowy cykl kolorów)
- **Emulatory retro offline (sandbox)**: lokalne loadery DOS (`js-dos`), Arcade/Konsole (`Nostalgist.js` z lokalnym `resolveCoreJs`/`resolveCoreWasm`) i Flash (`Ruffle`). Klikalna lista `roms/`, podpowiedzi sterowania. Duże binaria WASM/core nie są w git.
- **FRU / Naprawa**: numery części, opisy/kroki PL/EN, oficjalne linki Lenovo HMM/support.
- **Security Bridge**: integracja read-only z `tools/security-rocket`. Możesz uruchomić checki w aplikacji albo wygenerować raport ręcznie: `./tools/run_security_report.sh`, a potem wczytać JSON w dashboardzie (bez sudo/hasła w UI).

## CLI

```bash
./status                 # podsumowanie (domyślnie EN)
./status --lang pl       # po polsku
./status --json          # surowy JSON
./status --full          # pełny inwentarz sprzętu
./status --sec           # raporty security-rocket (read-only)
./status --check         # werdykt dla skryptów (exit 0/1/2)
```

## API

| Endpoint | Opis |
|---|---|
| `GET /api/hardware` | Maszyna, sensory, wentylator, bateria, CPU, RAM, distro, GPU, storage, batteries_detail |
| `GET /api/health` | Werdykt zdrowia; zużycie baterii osobno od thermals/fan |
| `GET /api/inventory` | Pełny inwentarz sprzętu |
| `GET /api/fru/{model}?lang=en|pl` | Dane FRU/naprawy |
| `GET /api/lang/{lang}` | Teksty UI (`en` lub `pl`) |
| `GET /api/security` | Wynik bridge security-rocket (read-only) |
| `GET /api/profiles` | Lokalne profile Can I Run It |
| `POST /api/can-i-run` | Dopasowanie sprzętu do profilu (`{"profile_id":"..."}`) |
| `GET /api/roms` | Lista plików w allowlistowanym `roms/` |
| `GET /roms/<filename>` | Serwowanie pliku z `roms/` (bez dowolnych ścieżek/URL) |

## Bezpieczeństwo

- Dashboard nasłuchuje domyślnie na **`127.0.0.1`**, `debug=False`.
- Brak `shell=True`, `eval`, `exec` na danych użytkownika. Komendy systemowe przez listy argv.
- Jinja2 autoescaping, bezpieczne renderowanie danych. Zewnętrzne linki Lenovo: `https://` + `rel="noopener noreferrer"`.
- Brakujące pliki `/sys`/`/proc` zwracają `N/A`, nie crash.
- Nagłówki: `X-Content-Type-Options: nosniff`, restrykcyjne CSP (`object-src 'none'`).
- `tools/security-rocket/` jest **read-only**. Skrypty modyfikujące są blokowane przez `src/core/sec_bridge.py`.
- Dla checków wymagających sudo: `./tools/run_security_report.sh` → wczytaj JSON w zakładce Security.

## Emulatory (lokalnie, bez CDN)

Duże binaria nie są w git. Uruchom:

```bash
./tools/setup_emulators.sh
```

Skrypt pobiera lokalnie Ruffle/js-dos/Nostalgist i próbuje pobrać popularne rdzenie libretro (best-effort). Jeśli rdzeń się nie pobierze, włóż go ręcznie do `src/core/static/emulators/nostalgist/cores/`.

ROM-y/bundle (`.jsdos`, `.zip`, `.nes`, `.sfc`, `.gba`, `.swf` itd.) włóż do `roms/` albo wybierz plikiem w UI.

## Rozwój

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m pytest
```

## Licencja

MIT — zobacz [LICENSE](LICENSE).
