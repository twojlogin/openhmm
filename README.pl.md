# OpenHMM — ThinkPad Doctor

[![CI](https://github.com/twojlogin/openhmm/actions/workflows/ci.yml/badge.svg)](https://github.com/twojlogin/openhmm/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)

OpenHMM to darmowy, lokalny, read-only panel sprzętowy dla laptopów Lenovo ThinkPad z Linuxem. Pokazuje stan sprzętu, informacje naprawcze FRU/HMM, lokalne testery i narzędzia offline — bez chmury, telemetrii i zewnętrznych wywołań API.

> Opcjonalnie: nagraj demo GIF na GitHuba przez `./demo.sh` (wymaga X11 + `ffmpeg`). Domyślnie odpala `./dashboard`, otwiera go i nagrywa `demo.gif` (20 s). Opcje: `./demo.sh -h`.

## Szybki start

```bash
./install.sh            # bootstrap: sprawdza Pythona, tworzy .venv, instaluje zależności
# ./install.sh --clean  # opcjonalnie: usuwa .venv/cache i instaluje od nowa
./status                # podsumowanie w terminalu (albo ./status.sh)
./start.sh              # uruchom dashboard (to samo co ./dashboard)
./dashboard             # lokalny panel web: http://127.0.0.1:5066
./stop.sh               # zatrzymaj dashboard z tego repo
```

> Możesz też użyć `./install` (to samo co `./install.sh`). Jeśli pobrałeś ZIP i zgubiły się bity wykonywalności, użyj `bash install.sh`.
> Jeśli brakuje Pythona >= 3.10 / venv, OpenHMM wypisze ręczne komendy instalacji i zakończy działanie — **nie** instaluje pakietów systemowych przez `sudo` automatycznie.

## Co dostajesz

- **Pod maską**: model/DMI, BIOS, CPU, RAM, GPU (`/sys/class/drm` + fallback `lspci`), dyski (`lsblk`), temperatury na żywo, RPM wentylatora oraz osobno zużycie/zdrowie baterii (nie maskuje stanu termicznego/wentylatora).
- **Diagnostyka komputera (100% lokalnie)**: pełne sprawdzenie (`CPU/RAM/dysk/GPU/temp/wentylator/bateria`) z werdyktem i uwagami. Dostępne jako `./status --diagnose`, `GET /api/diagnose` i w dashboardzie („Sprawdź mój komputer” + eksport JSON).
- **Czy to pójdzie (100% lokalnie)**: porównuje wykryty sprzęt z lokalnymi profilami JSON (`src/data/profiles.json`) dla scenariuszy retro/emulatorów. Bez zewnętrznych API. Wynik: zielony/żółty/czerwony.
- **Interaktywne testery sprzętu (lokalny JS, bez CDN)**:
  - tester gamepada (`navigator.getGamepads()` + `requestAnimationFrame`)
  - test audio L/P/stereo + miernik mikrofonu (Web Audio API, bez zewnętrznych plików audio)
  - tester klawiatury/myszy/TrackPointa
  - pełnoekranowy cykl kolorów do martwych pikseli
- **Zakładka wykrywania przeglądarką**: opcjonalny test po stronie przeglądarki (WebGL/navigator/screen/WebGPU/bateria). Przydatny jako szybki podgląd, ale może być maskowany przez prywatność; prawdziwe dane Linuksa są w Diagnostyce.
- **Sandboxowane emulatory retro offline**: lokalne loadery DOS (`js-dos`), Arcade/Konsole (`Nostalgist.js` z lokalnym `resolveCoreJs`/`resolveCoreWasm`) i Flash (`Ruffle`). Składane karty silników, lokalny loader `roms/`, skrypt setupu. Duże binaria WASM/core nie są w git.
- **FRU / Naprawa**: lokalne wpisy FRU/HMM z oficjalnymi linkami Lenovo. Dla nieznanych modeli jest uczciwy fallback (bez fake numerów FRU) z wskazówką MTM/Parts Lookup.
- **Lokalny profil maszyny**: pobierz JSON szablon dla swojego komputera albo zapisz lokalny override FRU do `~/.config/openhmm/fru_local.json` (merge automatyczny, offline).
- **Security Bridge**: integracja read-only z `tools/security-rocket`. Możesz uruchomić checki w aplikacji albo wygenerować raport ręcznie: `./tools/run_security_report.sh`, a potem wczytać JSON w dashboardzie (bez sudo/hasła w UI).

## CLI

```bash
./status                 # podsumowanie (domyślnie EN)
./status --lang pl       # po polsku
./status --json          # surowy JSON
./status --full          # pełny inwentarz sprzętu
./status --sec           # raporty security-rocket (read-only)
./status --check         # werdykt dla skryptów (exit 0/1/2)
./status --diagnose      # pełne lokalne sprawdzenie komputera (CPU/RAM/GPU/dysk/temperatury/bateria/fan)

# Token do dashboardu
./status --token-generate  # generuje mocny token, zapisuje do domyślnego pliku (0600), drukuje raz
./status --token-path      # pokazuje domyślną ścieżkę pliku tokena
./dashboard --token-generate
./dashboard --token-path

# Helpery Cloudflare Tunnel
./dashboard --tunnel                 # quick tunnel (efemeryczny URL trycloudflare)
./dashboard --tunnel quick           # to samo
./dashboard --tunnel named --tunnel-name <nazwa>  # named tunnel (stały adres)
./dashboard --tunnel named --tunnel-config ~/.cloudflared/config.yml
```

## Autoryzacja dashboardu (token)

Dashboard jest local-first. Domyślnie nasłuchuje na `127.0.0.1` i nie wymaga tokena. Do każdego wystawienia poza localhost używaj tokena.

### Źródła tokena (priorytet)

1. Zmienna środowiskowa `OPENHMM_TOKEN`
2. Zmienna `OPENHMM_TOKEN_FILE` (ścieżka do pliku z tokenem)
3. Domyślny plik: `$XDG_CONFIG_HOME/openhmm/dashboard.token` albo `~/.config/openhmm/dashboard.token`

Gdy token jest skonfigurowany, chronione są wszystkie ścieżki (`/`, `/static/*`, `/api/*`, `/roms/*`).

Akceptowane formy:

- `Authorization: Bearer <token>`
- `X-OpenHMM-Token: <token>`
- cookie HttpOnly `openhmm_token`
- jednorazowo `?token=<token>` (ustawia cookie i przekierowuje na czysty URL)

### Generowanie i użycie tokena

```bash
./status --token-generate
# Token saved: ~/.config/openhmm/dashboard.token
# Permissions: 0600 (owner read/write only)

OPENHMM_TOKEN_FILE=~/.config/openhmm/dashboard.token ./dashboard
# albo po prostu ./dashboard, jeśli używasz domyślnej ścieżki pliku tokena
```

Bootstrap w przeglądarce: `http://127.0.0.1:5066/?token=<token>`  
Przykład API:

```bash
curl -H "Authorization: Bearer <token>" http://127.0.0.1:5066/api/health
```

## Bezpieczny dostęp zdalny (zalecane: localhost + token + Cloudflare Tunnel)

**Nie** wystawiaj dashboardu bezpośrednio do internetu na `0.0.0.0`, jeśli nie rozumiesz w pełni ryzyka. Zalecany wzorzec:

1. Zostaw OpenHMM na `127.0.0.1`.
2. Ustaw mocny token.
3. Użyj tunelu/VPN z TLS i kontrolą dostępu.

### Opcja A: Cloudflare Tunnel (dobry praktyczny domyślny wybór)

Cloudflare Tunnel (`cloudflared`) tworzy tunel wychodzący z Twojej maszyny. Nie potrzebujesz przekierowania portów na routerze.

#### Quick tunnel (prosty start, URL zmienia się co uruchomienie)

```bash
./dashboard --tunnel
# albo jawnie:
./dashboard --tunnel quick
```

Helper sprawdza, czy jest `cloudflared`, pilnuje tokena dashboardu (jeśli brak, generuje go do domyślnego pliku 0600), uruchamia OpenHMM na `127.0.0.1` i odpala `cloudflared tunnel --url ...`. Wypisany URL `trycloudflare.com` traktuj jako wrażliwy.

Ręczny odpowiednik:

```bash
OPENHMM_TOKEN='dlugi-losowy-sekret' ./dashboard
cloudflared tunnel --url http://127.0.0.1:5066
```

#### Named tunnel (stały, ten sam adres)

Użyj nazwanego Cloudflare Tunnel, gdy chcesz mieć ten sam hostname za każdym razem (np. `openhmm.twojadomena.pl`). Wymaga jednorazowej konfiguracji w Cloudflare Zero Trust.

```bash
# po utworzeniu/skonfigurowaniu nazwanego tunelu w Cloudflare
OPENHMM_CLOUDFLARE_TUNNEL='openhmm' ./dashboard --tunnel named

# albo z jawnym plikiem konfiguracyjnym
./dashboard --tunnel named --tunnel-config ~/.cloudflared/config.yml
./dashboard --tunnel named --tunnel-config ~/.cloudflared/config.yml --tunnel-name openhmm
```

Named tunnel daje stały adres. **Lepiej:** zabezpiecz go przez [Cloudflare Access](https://developers.cloudflare.com/cloudflare-one/access-controls/policies/) (SSO/MFA/polityki). Token aplikacji nadal jest przydatny jako druga warstwa.

### Opcja B: Tailscale / VPN / tunel SSH

Te opcje też są dobre, gdy chcesz prywatny dostęp bez publicznego URL-a:

```bash
# lokalny forward portu SSH z innej maszyny
ssh -L 5066:127.0.0.1:5066 user@twoj-thinkpad
# potem otwórz lokalnie http://127.0.0.1:5066
```

### Jeśli naprawdę musisz bindować poza localhost

OpenHMM domyślnie odmawia bindowania poza localhost. Zdalny bind wymaga obu rzeczy:

```bash
OPENHMM_ALLOW_REMOTE=1 OPENHMM_TOKEN='dlugi-losowy-sekret' OPENHMM_HOST=0.0.0.0 ./dashboard
```

To **nie** jest zalecany domyślny tryb. Lepiej zostać przy localhost + tunel/VPN.

## Endpointy API

| Endpoint | Opis |
|---|---|
| `GET /api/hardware` | Maszyna, sensory, wentylator, bateria, CPU, RAM, distro, GPU, storage, batteries_detail |
| `GET /api/health` | Werdykt zdrowia; zużycie baterii osobno od thermals/fan |
| `GET /api/diagnose` | Pełne lokalne sprawdzenie komputera (bez zewnętrznych API) |
| `GET /api/inventory` | Pełny inwentarz sprzętu |
| `GET /api/inventory?show_serial=true` | Inwentarz z serialami/UUID |
| `GET /api/fru/{model}?lang=en|pl` | Dane FRU/naprawy z lokalizacją; nieznany model zwraca `404` z uczciwym fallbackiem (bez fake numerów FRU) |
| `GET /api/my-machine-profile` | Eksport szablonu JSON dla tego komputera (MTM/model + linki support) |
| `POST /api/fru-local/save` | Zapis lokalnego szablonu/override FRU do `~/.config/openhmm/fru_local.json` |
| `GET /api/lang/{lang}` | Teksty UI (`en` lub `pl`) |
| `GET /api/readme/{lang}` | Treść README (`en` lub `pl`) |
| `GET /api/security` | Wynik bridge security-rocket (read-only) |
| `GET /api/profiles` | Lokalne profile Can I Run It |
| `POST /api/can-i-run` | Dopasowanie sprzętu do profilu (`{"profile_id":"..."}`) |
| `GET /api/roms` | Lista plików w allowlistowanym `roms/` |
| `GET /roms/<filename>` | Serwowanie pliku z `roms/` (bez dowolnych ścieżek/URL) |

Gdy `OPENHMM_TOKEN` jest skonfigurowany, wysyłaj `Authorization: Bearer <token>` albo `X-OpenHMM-Token`.

## Bezpieczeństwo

- Dashboard domyślnie nasłuchuje na **`127.0.0.1`**, `debug=False`.
- Bind poza localhost wymaga `OPENHMM_ALLOW_REMOTE=1` **i** `OPENHMM_TOKEN`. To świadomy opt-in, nie domyślne zachowanie.
- Token można też włączyć lokalnie przez `OPENHMM_TOKEN` / `OPENHMM_TOKEN_FILE` / domyślny plik tokena.
- Brak `shell=True`, `eval`, `exec` na danych użytkownika. Komendy systemowe są uruchamiane przez listy argv.
- Jinja2 autoescaping jest włączony; dane dynamiczne są renderowane bezpiecznie. Zewnętrzne linki Lenovo: `https://` + `rel="noopener noreferrer"`.
- Brakujące pliki `/sys`/`/proc` zwracają `N/A` zamiast crasha.
- Nagłówki bezpieczeństwa: `X-Content-Type-Options: nosniff` i restrykcyjne CSP (`default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; ...; object-src 'none'`).
- Integracja `tools/security-rocket/` jest **read-only** przez web bridge. Skrypty modyfikujące są blokowane przez `src/core/sec_bridge.py`. `OPENHMM_SEC_DIR` jest akceptowany tylko wtedy, gdy po `realpath` wskazuje na bundlowany katalog `tools/security-rocket`.
- Dla checków wymagających sudo uruchom ręcznie `./tools/run_security_report.sh` i wczytaj wygenerowany JSON w dashboardzie.
- `./install.sh` i `_ensure_env.sh` nie instalują automatycznie pakietów systemowych przez `sudo`; gdy brakuje Pythona/venv, wypisują ręczne instrukcje.
- `tools/setup_emulators.sh` waliduje członków archiwum przed rozpakowaniem (blokuje path traversal, ścieżki absolutne, linki/urządzenia). Nadal pobiera artefakty „latest” bez pinowania sum kontrolnych — przed użyciem w środowiskach o wysokim zaufaniu warto przypiąć wersje i SHA256.

## Konfiguracja emulatorów (lokalnie, bez CDN)

Duże binaria nie są w git. Uruchom:

```bash
./tools/setup_emulators.sh
```

Skrypt pobiera lokalnie Ruffle/js-dos/Nostalgist i próbuje pobrać popularne rdzenie libretro (best-effort). Jeśli rdzeń się nie pobierze, włóż go ręcznie do `src/core/static/emulators/nostalgist/cores/`.

Układ ręczny:

- **DOS (js-dos)**: `js-dos/js-dos.js` (+ assety)
- **Nostalgist.js**: `nostalgist/nostalgist.umd.js` i rdzenie w `nostalgist/cores/` (np. `fbneo_libretro.js/.wasm`, `mame2003_plus_libretro.js/.wasm`)
- **Ruffle**: `ruffle/ruffle.js` (+ assety)

Loadery Nostalgist używają lokalnych resolverów:

- `resolveCoreJs(core) => /static/emulators/nostalgist/cores/${core}_libretro.js`
- `resolveCoreWasm(core) => /static/emulators/nostalgist/cores/${core}_libretro.wasm`

ROM-y/SWF można wczytać przez file picker w przeglądarce (Blob URL) albo umieścić w lokalnym `roms/` (tylko allowlistowane rozszerzenia).

## Rozwój

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m pytest
```

## Licencja

MIT — zobacz [LICENSE](LICENSE).
