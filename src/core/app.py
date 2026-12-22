#!/usr/bin/env python3
import hmac
import json
import logging
import os
import re
from pathlib import Path
from urllib.parse import urlencode

from flask import Flask, jsonify, make_response, redirect, render_template, request, send_file, send_from_directory

try:
    import sys_reader
except ImportError:
    from src.core import sys_reader

try:
    import distro as distro_mod
except ImportError:
    from src.core import distro as distro_mod

try:
    import token_store
except ImportError:
    from src.core import token_store

BASE = Path(__file__).resolve().parent
DATA_DIR = BASE.parent / "data"
ROOT_DIR = BASE.parent.parent
ROMS_DIR = ROOT_DIR / "roms"
ALLOWED_ROM_EXT = {".zip", ".7z", ".nes", ".sfc", ".smc", ".gb", ".gbc", ".gba", ".bin", ".iso", ".cue", ".chd", ".a26", ".swf", ".dosz", ".jsdos"}

app = Flask(__name__, template_folder=str(BASE / "templates"), static_folder=str(BASE / "static"))
app.config["JSON_AS_ASCII"] = False
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0

OPENHMM_TOKEN_COOKIE = "openhmm_token"

OPENHMM_TOKEN, OPENHMM_TOKEN_SOURCE = token_store.resolve_openhmm_token()


class _RedactTokenFilter(logging.Filter):
    def filter(self, record):
        try:
            msg = record.getMessage()
            if "token=" in msg.lower():
                record.msg = re.sub(r"([?&]token=)[^&\s]+", r"\1[REDACTED]", msg)
                record.args = ()
        except Exception:
            pass
        return True


logging.getLogger("werkzeug").addFilter(_RedactTokenFilter())


def _token_ok(provided: str | None) -> bool:
    if not OPENHMM_TOKEN:
        return True
    if not provided:
        return False
    return hmac.compare_digest(provided, OPENHMM_TOKEN)


def _same_origin_request() -> bool:
    # Browser CSRF hardening: prefer Sec-Fetch-Site, then Origin.
    sfs = (request.headers.get("Sec-Fetch-Site") or "").lower().strip()
    if sfs:
        return sfs in ("same-origin", "same-site", "none")
    origin = (request.headers.get("Origin") or "").strip()
    if origin:
        try:
            from urllib.parse import urlsplit
            o = urlsplit(origin)
            req_host = (request.host or "").lower()
            origin_host = (o.hostname or "").lower()
            if o.port:
                origin_host = f"{origin_host}:{o.port}"
            # If Origin omits explicit port, compare hostnames only.
            if origin_host != req_host and (o.port or origin_host != req_host.split(":", 1)[0]):
                return False
            return o.scheme in ("http", "https")
        except Exception:
            return False
    return True


def _is_local_host_header(host_header: str) -> bool:
    # Accept localhost/loopback Host headers (with optional port).
    h = (host_header or "").strip().lower()
    if not h:
        return False
    if h.startswith("["):
        # [::1]:8080
        m = re.match(r"^\[([^\]]+)\](?::\d+)?$", h)
        host = m.group(1) if m else ""
    else:
        # hostname[:port] (IPv6 without brackets is uncommon in Host)
        host = h.rsplit(":", 1)[0] if ":" in h else h
    return host in ("localhost", "127.0.0.1", "::1")


@app.before_request
def require_token():
    # DNS-rebinding hardening for default local mode: reject non-local Host headers.
    if os.environ.get("OPENHMM_ALLOW_REMOTE") != "1" and not _is_local_host_header(request.host):
        return jsonify({"error": "invalid host header"}), 421
    # CSRF/DNS-rebinding hardening for browser-initiated mutating requests.
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and not _same_origin_request():
        return jsonify({"error": "forbidden cross-site request"}), 403
    if not OPENHMM_TOKEN:
        return None
    provided = request.cookies.get(OPENHMM_TOKEN_COOKIE)
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        provided = auth[7:].strip() or provided
    provided = request.headers.get("X-OpenHMM-Token") or request.args.get("token") or provided
    if _token_ok(provided):
        # Convenience: /?token=... sets cookie and redirects to a clean local URL.
        if request.args.get("token") and hmac.compare_digest(request.args.get("token", ""), OPENHMM_TOKEN):
            resp = make_response(redirect("/", code=302))
            secure = request.is_secure
            resp.set_cookie(OPENHMM_TOKEN_COOKIE, OPENHMM_TOKEN, httponly=True,
                            samesite="Lax", secure=secure, path="/")
            return resp
        return None

    wants_json = request.path.startswith("/api/") or "application/json" in request.headers.get("Accept", "")
    if wants_json:
        return jsonify({"error": "unauthorized", "hint": "Set OPENHMM_TOKEN and send Authorization: Bearer <token>, X-OpenHMM-Token, or ?token=..."}), 401
    body = """<!doctype html><meta charset=utf-8><title>OpenHMM - token required</title>
<style>body{font-family:system-ui;background:#0b1020;color:#e8eefc;display:grid;place-items:center;height:100vh;margin:0}
.card{background:#141b33;padding:24px;border-radius:12px;max-width:560px;box-shadow:0 10px 30px rgba(0,0,0,.35)}
input,button{font:inherit;padding:10px 12px;border-radius:8px;border:1px solid #2a355f;background:#0f1630;color:#fff}
button{cursor:pointer;background:#2d6cdf;border-color:#2d6cdf}code{background:#0f1630;padding:2px 6px;border-radius:6px}</style>
<div class=card><h2>OpenHMM: wymagany token</h2><p>Ten dashboard jest chroniony tokenem. Ustaw <code>OPENHMM_TOKEN</code> przy starcie i podaj token.</p>
<form method=get action="/"><input name=token type=password placeholder="Token" autofocus> <button type=submit>Wejdź</button></form>
<p style="opacity:.8;font-size:14px">API: <code>Authorization: Bearer &lt;token&gt;</code> lub <code>X-OpenHMM-Token</code>.</p></div>"""
    return make_response(body, 401)


@app.after_request
def add_security_headers(resp):
    resp.headers["Cache-Control"] = "no-store, max-age=0"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'wasm-unsafe-eval'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob:; "
        "font-src 'self' data:; "
        "connect-src 'self' blob:; "
        "media-src 'self' blob:; "
        "worker-src 'self' blob:; "
        "child-src 'self' blob:; "
        "frame-src 'self' blob:; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    )
    return resp


def load_json(name, default):
    p = DATA_DIR / name
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def _local_fru_file() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    root = Path(base) if base else Path.home() / ".config"
    return root / "openhmm" / "fru_local.json"


def load_fru_db() -> dict:
    db = load_json("fru_db.json", {})
    if not isinstance(db, dict):
        db = {}
    p = _local_fru_file()
    try:
        if p.is_file() and p.stat().st_size <= 2_000_000:
            local = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(local, dict):
                models = local.get("models") if isinstance(local.get("models"), dict) else local
                if isinstance(models, dict):
                    for k, v in models.items():
                        if isinstance(k, str) and isinstance(v, dict):
                            db[k] = v
    except Exception:
        pass
    return db


@app.get("/api/lang/<lang>")
def api_lang(lang):
    lang = lang if lang in ("pl", "en") else "en"
    return jsonify(load_json(f"{lang}.json", {}))


@app.get("/api/hardware")
def api_hardware():
    d = sys_reader.get_all()
    d["distro"] = distro_mod.detect()
    d["gpu"] = sys_reader.get_gpu_info()
    d["storage"] = sys_reader.get_storage_info()
    d["batteries_detail"] = sys_reader.get_batteries_detail()
    return jsonify(d)


@app.get("/api/health")
def api_health():
    return jsonify(sys_reader.assess_health(sys_reader.get_all()))


@app.get("/api/diagnose")
def api_diagnose():
    """Full local computer check (no external APIs)."""
    d = sys_reader.get_all()
    d["distro"] = distro_mod.detect()
    return jsonify(sys_reader.diagnose(d))


def _generic_fru_entry(model: str) -> dict:
    m = (model or "Lenovo").strip()
    is_thinkpad = "thinkpad" in m.lower()
    brand = "ThinkPad" if is_thinkpad else "Lenovo"
    support = f"https://pcsupport.lenovo.com/us/en/search?query={m.replace(' ', '+')}&searchLocation=PSP_DOCS"
    parts_lookup = "https://pcsupport.lenovo.com/us/en/products"
    return {
        "fallback": True,
        "status": "fallback",
        "model": m,
        "hmm_pdf": None,
        "support_search": support,
        "parts_lookup": parts_lookup,
        "note_en": f"No exact FRU/HMM entry for '{m}' in local DB yet. Use Lenovo Support search with your exact model/MTM (from label or DMI) to find the official Hardware Maintenance Manual and FRU part numbers.",
        "note_pl": f"Brak dokładnego wpisu FRU/HMM dla '{m}' w lokalnej bazie. Użyj wyszukiwarki Lenovo Support z dokładnym modelem/MTM (z etykiety lub DMI), aby znaleźć oficjalny Hardware Maintenance Manual i numery FRU.",
        "parts": {
            "official_support": {
                "fru": "N/A",
                "desc_en": f"{brand} support search (HMM/FRU by exact model/MTM)",
                "desc_pl": f"Wyszukiwarka wsparcia {brand} (HMM/FRU po dokładnym modelu/MTM)",
                "steps_en": [
                    f"Open Lenovo Support and search for: {m}",
                    "Check the product label / DMI for exact MTM (Machine Type Model).",
                    "Download the Hardware Maintenance Manual (HMM) for your exact MTM.",
                    "Use FRU numbers from HMM/parts lookup - do not guess by similar model name.",
                ],
                "steps": [
                    f"Otwórz Lenovo Support i wyszukaj: {m}",
                    "Sprawdź etykietę produktu / DMI, aby poznać dokładny MTM (Machine Type Model).",
                    "Pobierz Hardware Maintenance Manual (HMM) dla dokładnego MTM.",
                    "Używaj numerów FRU z HMM/parts lookup - nie zgaduj po podobnej nazwie modelu.",
                ],
            },
            "battery": {
                "fru": "N/A (model-specific)",
                "desc_en": "Battery (FRU depends on exact MTM)",
                "desc_pl": "Bateria (FRU zależy od dokładnego MTM)",
                "steps_en": ["Power off, disconnect AC.", "Use HMM for your exact model before disassembly.", "Internal batteries require bottom cover removal; disconnect battery first."],
                "steps": ["Wyłącz laptop, odłącz zasilacz.", "Użyj HMM dla dokładnego modelu przed rozkręceniem.", "Baterie wewnętrzne wymagają zdjęcia dolnej pokrywy; najpierw odłącz baterię."],
            },
            "ram_ssd_fan": {
                "fru": "N/A (model-specific)",
                "desc_en": "RAM / SSD / fan (common service parts)",
                "desc_pl": "RAM / SSD / wentylator (typowe części serwisowe)",
                "steps_en": ["Check HMM for screw map and connectors.", "Disconnect internal battery before service.", "Use correct FRU for fan/heatsink assembly."],
                "steps": ["Sprawdź HMM: mapa śrub i złącz.", "Odłącz baterię wewnętrzną przed serwisem.", "Użyj właściwego FRU dla modułu wentylator/radiator."],
            },
        },
    }


@app.get("/api/fru/<path:model>")
def api_fru(model):
    db = load_fru_db()
    entry = db.get(model)
    if not entry:
        # Try case-insensitive / prefix match to a known family (e.g. T480s -> T480).
        mlow = (model or "").lower().strip()
        for k, v in db.items():
            if k.lower() == mlow:
                entry = v
                break
        if not entry:
            # If request refers to this machine (by model name or MTM), try alternate local keys.
            try:
                mi = sys_reader.get_thinkpad_model()
                machine_ids = {(mi.get("product_code") or "").lower().strip(),
                               (mi.get("model") or "").lower().strip(),
                               (mi.get("product_version") or "").lower().strip()}
                machine_ids.discard("")
            except Exception:
                machine_ids = set()
            if mlow in machine_ids:
                for k, v in db.items():
                    if k.lower().strip() in machine_ids:
                        entry = v
                        break
        if not entry:
            # Prefer longer keys to avoid short accidental matches.
            for k in sorted(db.keys(), key=len, reverse=True):
                kl = k.lower()
                if mlow.startswith(kl) or kl.startswith(mlow):
                    entry = v = db[k]
                    break
        if not entry:
            # Unknown model: return honest fallback (no fake FRU numbers) with clear status.
            entry = _generic_fru_entry(model)
            lang = request.args.get("lang", "en")
            lang = lang if lang in ("pl", "en") else "en"
            localized = json.loads(json.dumps(entry))
            # Backward-compatible fields for older clients/scripts.
            localized["error"] = "model not in db"
            localized["models"] = list(db.keys())
            localized["status"] = "unknown_model"
            localized["fallback"] = True
            localized["note"] = localized.get("note_pl" if lang == "pl" else "note_en", "")
            for part in localized.get("parts", {}).values():
                if lang == "en":
                    if part.get("desc_en"):
                        part["desc"] = part["desc_en"]
                    if part.get("steps_en"):
                        part["steps_localized"] = part["steps_en"]
                else:
                    if part.get("desc_pl"):
                        part["desc"] = part["desc_pl"]
                    if part.get("steps"):
                        part["steps_localized"] = part["steps"]
            return jsonify(localized), 404
    lang = request.args.get("lang", "en")
    lang = lang if lang in ("pl", "en") else "en"
    localized = json.loads(json.dumps(entry))
    for part in localized.get("parts", {}).values():
        if lang == "en":
            if part.get("desc_en"):
                part["desc"] = part["desc_en"]
            if part.get("steps_en"):
                part["steps_localized"] = part["steps_en"]
        else:
            if part.get("desc_pl"):
                part["desc"] = part["desc_pl"]
            if part.get("steps"):
                part["steps_localized"] = part["steps"]
    return jsonify(localized)


@app.get("/api/readme/<lang>")
def api_readme(lang):
    lang = lang if lang in ("pl", "en") else "en"
    fname = "README.md" if lang == "en" else "README.pl.md"
    for cand in (ROOT_DIR / fname, BASE / fname):
        if cand.exists():
            try:
                return jsonify({"lang": lang, "file": fname, "content": cand.read_text(encoding="utf-8")})
            except Exception:
                return jsonify({"error": "Failed to read README"})
    fallback = ROOT_DIR / "README.md"
    if fallback.exists():
        return jsonify({"lang": lang, "file": "README.md", "content": fallback.read_text(encoding="utf-8")})
    return jsonify({"error": "README not found"})


@app.get("/api/inventory")
def api_inventory():
    show_serial = request.args.get("show_serial", "false").lower() == "true"
    return jsonify(sys_reader.get_inventory(redact=not show_serial))


_SECURITY_LOCK = __import__("threading").Lock()
_SECURITY_LAST_TS = 0.0
_SECURITY_LAST_RESULT = None
_SECURITY_RUNNING = False


@app.get("/api/security")
def api_security():
    global _SECURITY_LAST_TS, _SECURITY_LAST_RESULT, _SECURITY_RUNNING
    try:
        import sec_bridge
    except ImportError:
        from src.core import sec_bridge
    import concurrent.futures
    import time

    now = time.time()
    with _SECURITY_LOCK:
        if _SECURITY_LAST_RESULT is not None and (now - _SECURITY_LAST_TS) < 30:
            return jsonify(_SECURITY_LAST_RESULT)
        if _SECURITY_RUNNING:
            return jsonify({"error": "security scan already running", "retry_after_seconds": 5}), 429
        _SECURITY_RUNNING = True

    try:
        # Read-only checks; run in parallel with short timeout so dashboard doesn't hang.
        names = list(sec_bridge.READONLY_SCRIPTS)
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(names)) as ex:
            futs = {ex.submit(sec_bridge.run_check, name, 20): name for name in names}
            result = {}
            for fut in concurrent.futures.as_completed(futs):
                name = futs[fut]
                try:
                    result[name] = fut.result()
                except Exception as e:
                    result[name] = {"name": name, "ok": False, "output": f"Bridge error: {e}"}
        # Keep stable key order
        out = {name: result.get(name, {"name": name, "ok": False, "output": "Missing result"}) for name in names}
        with _SECURITY_LOCK:
            _SECURITY_LAST_RESULT = out
            _SECURITY_LAST_TS = time.time()
        return jsonify(out)
    finally:
        with _SECURITY_LOCK:
            _SECURITY_RUNNING = False


@app.get("/api/my-machine-profile")
def api_my_machine_profile():
    m = sys_reader.get_thinkpad_model()
    name = m.get("model") or m.get("product_code") or "Unknown"
    code = m.get("product_code") or ""
    q = (name + " " + code).strip().replace(" ", "+")
    profile = {
        "generated_by": "OpenHMM",
        "model": name,
        "product_code": code,
        "vendor": m.get("vendor"),
        "support_search": f"https://pcsupport.lenovo.com/us/en/search?query={q}&searchLocation=PSP_DOCS",
        "parts_lookup": "https://pcsupport.lenovo.com/us/en/products",
        "hmm_pdf": "",
        "notes": "Fill hmm_pdf and FRU numbers from the official HMM for your exact MTM. Do not guess part numbers.",
        "parts": {
            "example_part": {
                "fru": "N/A",
                "desc_en": "Example part (replace with real HMM data)",
                "desc_pl": "Przykładowa część (zamień na dane z HMM)",
                "steps_en": ["Find exact MTM/HMM on Lenovo Support.", "Copy FRU number and steps from HMM."],
                "steps": ["Znajdź dokładny MTM/HMM na Lenovo Support.", "Skopiuj numer FRU i kroki z HMM."]
            }
        }
    }
    return jsonify(profile)


@app.post("/api/fru-local/save")
def api_fru_local_save():
    if not _same_origin_request():
        return jsonify({"error": "forbidden cross-site request"}), 403
    if not request.is_json:
        return jsonify({"error": "expected application/json"}), 415
    body = request.get_json(silent=True) or {}
    model = (body.get("model") or "").strip()
    if not model:
        m = sys_reader.get_thinkpad_model()
        model = (m.get("model") or m.get("product_code") or "").strip()
    if not model:
        return jsonify({"error": "model name required"}), 400
    entry = body.get("entry") if isinstance(body.get("entry"), dict) else None
    if entry is None:
        # Build safe template from machine profile.
        m = sys_reader.get_thinkpad_model()
        name = m.get("model") or m.get("product_code") or "Unknown"
        code = m.get("product_code") or ""
        q = (name + " " + code).strip().replace(" ", "+")
        entry = {
            "support_search": f"https://pcsupport.lenovo.com/us/en/search?query={q}&searchLocation=PSP_DOCS",
            "parts_lookup": "https://pcsupport.lenovo.com/us/en/products",
            "hmm_pdf": "",
            "parts": {},
        }
    p = _local_fru_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    db = {}
    if p.is_file() and p.stat().st_size <= 2_000_000:
        try:
            db = json.loads(p.read_text(encoding="utf-8"))
            if not isinstance(db, dict):
                db = {}
        except Exception:
            db = {}
    # Do not overwrite an existing local entry unless explicitly requested.
    if model in db and not body.get("force"):
        return jsonify({"ok": False, "exists": True, "path": str(p), "model": model, "error": "entry already exists (use force=true to overwrite)"}), 409
    db[model] = entry
    fd = os.open(str(p), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)
        f.write("\n")
    try:
        os.chmod(p, 0o600)
    except Exception:
        pass
    return jsonify({"ok": True, "path": str(p), "model": model, "merged": True})


@app.get("/api/profiles")
def api_profiles():
    return jsonify(load_json("profiles.json", {"profiles": []}))


@app.post("/api/can-i-run")
def api_can_i_run():
    body = request.get_json(silent=True) or {}
    profile_id = body.get("profile_id")
    profiles = load_json("profiles.json", {"profiles": []}).get("profiles", [])
    profile = next((p for p in profiles if p.get("id") == profile_id), None)
    if not profile:
        return jsonify({"error": "profile not found"}), 404
    hw = sys_reader.get_all()
    hw["gpu"] = sys_reader.get_gpu_info()
    hw["storage"] = sys_reader.get_storage_info()
    return jsonify(sys_reader.match_profile(hw, profile))


@app.get("/api/roms")
def api_roms():
    # Strict allowlist: only list files in local roms/ dir with safe extensions.
    if not ROMS_DIR.exists() or not ROMS_DIR.is_dir():
        return jsonify({"roms": []})
    roms = []
    for p in sorted(ROMS_DIR.iterdir()):
        if p.is_file() and p.suffix.lower() in ALLOWED_ROM_EXT:
            roms.append({"name": p.name, "size": p.stat().st_size, "ext": p.suffix.lower()})
    return jsonify({"roms": roms})


@app.get("/roms/<path:filename>")
def serve_rom(filename):
    # Enforce extension allowlist and serve an already-opened fd to reduce TOCTOU.
    safe = Path(filename).name
    if Path(safe).suffix.lower() not in ALLOWED_ROM_EXT:
        return jsonify({"error": "file type not allowed"}), 400
    full = ROMS_DIR / safe
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0)
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    if not nofollow:
        return jsonify({"error": "unsupported platform"}), 500
    try:
        fd = os.open(str(full), flags | nofollow)
    except Exception:
        return jsonify({"error": "not found"}), 404
    try:
        st = os.fstat(fd)
        import stat as _stat
        if not _stat.S_ISREG(st.st_mode):
            raise ValueError("not regular file")
        # Verify the opened fd resolves inside ROMS_DIR (Linux /proc).
        fd_path = Path(f"/proc/self/fd/{fd}")
        real = fd_path.resolve(strict=True)
        roms_real = ROMS_DIR.resolve()
        if not real.is_relative_to(roms_real):
            raise ValueError("outside roms dir")
        f = os.fdopen(fd, "rb")
    except Exception:
        try:
            os.close(fd)
        except Exception:
            pass
        return jsonify({"error": "not found"}), 404
    return send_file(f, conditional=True, download_name=safe, etag=False, max_age=0)


@app.get("/favicon.ico")
def favicon():
    return ("", 204)


@app.get("/")
def index():
    # No-store + CSP headers applied globally via after_request.
    return render_template("index.html")


def serve():
    host = os.environ.get("OPENHMM_HOST", "127.0.0.1")
    port = int(os.environ.get("OPENHMM_PORT", "5066"))
    local_hosts = {"127.0.0.1", "localhost", "::1"}
    if host not in local_hosts and os.environ.get("OPENHMM_ALLOW_REMOTE") != "1":
        raise SystemExit(
            f"[!] Refusing to bind dashboard to non-local host {host!r}.\n"
            "    Default is 127.0.0.1. If you really want remote access, set "
            "OPENHMM_ALLOW_REMOTE=1 and understand the security risk."
        )
    if host not in local_hosts and not OPENHMM_TOKEN:
        raise SystemExit(
            "[!] Refusing remote bind without OPENHMM_TOKEN.\n"
            "    Set OPENHMM_TOKEN to a strong secret before exposing the dashboard."
        )
    if host not in local_hosts:
        print(f"[!] WARNING: binding to non-local host {host!r} because OPENHMM_ALLOW_REMOTE=1.")
    # Strict local binding by default, debug off.
    app.run(host=host, port=port, debug=False, use_reloader=False)


if __name__ == "__main__":
    serve()
