#!/usr/bin/env python3
"""FRU/local profile helpers (pure-ish, no Flask route binding)."""
from __future__ import annotations

import json
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA_DIR = BASE.parent / "data"


def load_json(name: str, default):
    p = DATA_DIR / name
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def local_fru_file() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    root = Path(base) if base else Path.home() / ".config"
    return root / "openhmm" / "fru_local.json"


def support_search_url(*parts: str) -> str:
    q = " ".join(p.strip() for p in parts if p and p.strip()).strip().replace(" ", "+")
    return f"https://pcsupport.lenovo.com/us/en/search?query={q}&searchLocation=PSP_DOCS"


def parts_lookup_url() -> str:
    return "https://pcsupport.lenovo.com/us/en/products"


def write_json_private(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
    except Exception:
        try:
            os.close(fd)
        except Exception:
            pass
        raise
    try:
        os.chmod(path, 0o600)
    except Exception:
        pass


def load_local_fru_db() -> dict:
    p = local_fru_file()
    if p.is_file() and p.stat().st_size <= 2_000_000:
        try:
            db = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(db, dict):
                models = db.get("models") if isinstance(db.get("models"), dict) else db
                return models if isinstance(models, dict) else {}
        except Exception:
            return {}
    return {}


def load_fru_db() -> dict:
    db = load_json("fru_db.json", {})
    if not isinstance(db, dict):
        db = {}
    local = load_local_fru_db()
    for k, v in local.items():
        if isinstance(k, str) and isinstance(v, dict):
            db[k] = v
    return db


def save_local_fru_entry(model: str, entry: dict, *, force: bool = False) -> dict:
    p = local_fru_file()
    db = load_local_fru_db()
    if model in db and not force:
        return {"ok": False, "exists": True, "path": str(p), "model": model, "error": "entry already exists (use force=true to overwrite)"}
    db[model] = entry
    write_json_private(p, db)
    return {"ok": True, "path": str(p), "model": model, "merged": True}

def find_fru_entry(db: dict, model: str, machine_info: dict | None = None) -> dict | None:
    """Find best FRU entry for model/MTM. Returns entry dict or None."""
    if not isinstance(db, dict):
        return None
    entry = db.get(model)
    if isinstance(entry, dict):
        return entry

    mlow = (model or "").lower().strip()
    for k, v in db.items():
        if isinstance(k, str) and k.lower() == mlow and isinstance(v, dict):
            return v

    # If request refers to this machine (by model name or MTM), try alternate local keys.
    mi = machine_info or {}
    machine_ids = {
        (mi.get("product_code") or "").lower().strip(),
        (mi.get("model") or "").lower().strip(),
        (mi.get("product_version") or "").lower().strip(),
    }
    machine_ids.discard("")
    if mlow and mlow in machine_ids:
        for k, v in db.items():
            if isinstance(k, str) and k.lower().strip() in machine_ids and isinstance(v, dict):
                return v

    # Prefer longer keys to avoid short accidental matches.
    for k in sorted((k for k in db.keys() if isinstance(k, str)), key=len, reverse=True):
        kl = k.lower()
        v = db.get(k)
        if isinstance(v, dict) and (mlow.startswith(kl) or kl.startswith(mlow)):
            return v
    return None



def localize_fru_entry(entry: dict, lang: str) -> dict:
    lang = lang if lang in ("pl", "en") else "en"
    localized = json.loads(json.dumps(entry))
    for part in localized.get("parts", {}).values():
        if not isinstance(part, dict):
            continue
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
    return localized


def generic_fru_entry(model: str) -> dict:
    m = (model or "Lenovo").strip()
    is_thinkpad = "thinkpad" in m.lower()
    brand = "ThinkPad" if is_thinkpad else "Lenovo"
    support = support_search_url(m)
    parts_lookup = parts_lookup_url()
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
