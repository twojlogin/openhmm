#!/usr/bin/env python3
import json
import os
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_from_directory

try:
    import sys_reader
except ImportError:
    from src.core import sys_reader

try:
    import distro as distro_mod
except ImportError:
    from src.core import distro as distro_mod

BASE = Path(__file__).resolve().parent
DATA_DIR = BASE.parent / "data"
ROOT_DIR = BASE.parent.parent
ROMS_DIR = ROOT_DIR / "roms"
ALLOWED_ROM_EXT = {".zip", ".7z", ".nes", ".sfc", ".smc", ".gb", ".gbc", ".gba", ".bin", ".iso", ".cue", ".chd", ".a26", ".swf", ".dosz", ".jsdos"}

app = Flask(__name__, template_folder=str(BASE / "templates"), static_folder=str(BASE / "static"))
app.config["JSON_AS_ASCII"] = False
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0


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


@app.get("/api/fru/<path:model>")
def api_fru(model):
    db = load_json("fru_db.json", {})
    entry = db.get(model)
    if not entry:
        return jsonify({"error": "model not in db", "models": list(db.keys())})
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


@app.get("/api/security")
def api_security():
    try:
        import sec_bridge
    except ImportError:
        from src.core import sec_bridge
    # Read-only checks; run in parallel with short timeout so dashboard doesn't hang.
    import concurrent.futures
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
    return jsonify({name: result.get(name, {"name": name, "ok": False, "output": "Missing result"}) for name in names})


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
    # send_from_directory prevents path traversal; we also enforce extension allowlist.
    safe = Path(filename).name
    if Path(safe).suffix.lower() not in ALLOWED_ROM_EXT:
        return jsonify({"error": "file type not allowed"}), 400
    if not (ROMS_DIR / safe).exists():
        return jsonify({"error": "not found"}), 404
    return send_from_directory(str(ROMS_DIR), safe, as_attachment=False)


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
    # Strict local binding, debug off.
    app.run(host=host, port=port, debug=False, use_reloader=False)


if __name__ == "__main__":
    serve()
