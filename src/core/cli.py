#!/usr/bin/env python3
"""openhmm CLI — quick hardware readout in the terminal. English by default, --lang pl available."""
import argparse, json, os, sys
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sys_reader
import token_store

def load_lang(lang):
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", f"{lang}.json")
    try:
        with open(base, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def max_cpu_temp(sensors):
    m = 0.0
    for s in sensors.values():
        for v in s.get("temperatures", {}).values():
            try:
                m = max(m, float(v))
            except Exception:
                pass
    return m

def _default_token_file() -> Path:
    # Backward-compatible wrapper (used by local code/tests importing this name).
    return token_store.default_token_file()


def _generate_token_file(path: Path) -> str:
    # Backward-compatible wrapper (used by local code/tests importing this name).
    return token_store.generate_token_file(path)


def _openhmm_version() -> str:
    try:
        here = Path(__file__).resolve()
        pyproject = here.parents[2] / "pyproject.toml"
        for line in pyproject.read_text(encoding="utf-8").splitlines():
            if line.startswith("version ="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    except Exception:
        pass
    return "unknown"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", default="en", choices=["pl", "en"])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--sec", action="store_true",
                    help="Include read-only security-rocket reports (preflight/system/report). Does not modify the system.")
    ap.add_argument("--full", action="store_true",
                    help="Full hardware inventory (GPU/disks/RAM/network/USB/displays/audio/DMI).")
    ap.add_argument("--check", action="store_true",
                    help="Script mode: one-line verdict + exit code (0=ok, 1=warn, 2=crit).")
    ap.add_argument("--diagnose", action="store_true",
                    help="Full local computer check (CPU/RAM/GPU/disk/temps/battery/fan) with verdicts. No external APIs.")
    ap.add_argument("--version", action="store_true",
                    help="Print OpenHMM version and exit.")
    ap.add_argument("--token-generate", action="store_true",
                    help="Generate a strong dashboard token, save it to the token file (0600), print it once, and exit.")
    ap.add_argument("--token-path", action="store_true",
                    help="Print the default dashboard token file path and exit.")
    a = ap.parse_args()
    if a.version:
        print(_openhmm_version())
        raise SystemExit(0)
    if a.token_path:
        print(token_store.default_token_file())
        raise SystemExit(0)
    if a.token_generate:
        target = token_store.configured_token_file()
        token = token_store.generate_token_file(target)
        print(f"Token saved: {target}")
        print("Permissions: 0600 (owner read/write only)")
        print("Token (shown once; store safely; do not paste into logs/screenshots/issues):")
        print(token)
        print("\nUse:")
        print(f"  OPENHMM_TOKEN_FILE={target} ./dashboard")
        print("or rely on default auto-load from ~/.config/openhmm/dashboard.token")
        raise SystemExit(0)
    L = load_lang(a.lang)
    import distro as _distro
    print(_distro.BANNER)
    di = _distro.detect()
    if a.lang == "pl":
        print(f"Distro: {di['name']} → menedżer: {di['pkg_manager']} ({di['install_cmd']}) | firewall: {di['firewall']}")
    else:
        print(f"Distro: {di['name']} | package manager: {di['pkg_manager']} ({di['install_cmd']}) | firewall: {di['firewall']}")
    d = sys_reader.get_all()
    d["distro"] = di
    m = d["machine"]

    sup = L.get("supported", "supported") if m["supported"] else L.get("unsupported", "unsupported")
    print(f"{m['vendor']} -> {m['model']} [{m['product_code']}] {sup}")
    print(f"BIOS {m['bios_version']} ({m['bios_date']})")
    print(f"CPU: {d['cpu']['model']} ({d['cpu']['cores']}C/{d['cpu']['threads']}T)")
    print(f"\n-- {L.get('sensors', 'Temperatures')} --")
    for name, s in d["sensors"].items():
        for lbl, val in s["temperatures"].items():
            print(f"  {name}/{lbl}: {val}C")

    tmax = max_cpu_temp(d["sensors"])
    print("" if tmax <= 85 else L.get("temp_warn", "HOT"), end="")
    if tmax <= 85:
        print(L.get("temp_ok", "OK"))
    else:
        print()

    fan = d["fan"]
    print(f"\n-- {L.get('fan', 'Fan')}: {L.get('level','Level')}={fan['level']} {L.get('speed','Speed')}={fan['speed']} RPM")
    print(L.get("fan_ok", "OK") if fan["enabled"] else L.get("fan_warn", "WARN"))
    h = sys_reader.assess_health(d)
    tmax_h = h["temp"]["max"]
    print(f"\n-- HEALTH: {h['overall'].upper()} "
          f"(temp={tmax_h if tmax_h is not None else '?'}C/{h['temp']['status']} "
          f"fan={h['fan']['status']} battery={h.get('battery_overall','?')} "
          f"wear={h['worst_wear_pct'] if h['worst_wear_pct'] is not None else '?'}%) --")
    for bn, bi in h["batteries"].items():
        print(f"  {bn}: wear={bi['wear_pct'] if bi['wear_pct'] is not None else '?'}% [{bi['status']}]")
    if a.diagnose:
        diag = sys_reader.diagnose(d)
        diag["distro"] = di
        label = "DIAGNOSTYKA" if a.lang == "pl" else "DIAGNOSE"
        notes_label = "Uwagi" if a.lang == "pl" else "Notes"
        print(f"\n-- {label}: {diag['overall'].upper()} --")
        for k, v in (diag.get("checks") or {}).items():
            print(f"  [{(v.get('status') or '?').upper():>7}] {k}: {v.get('detail','')}")
        if diag.get("notes"):
            print(f"  {notes_label}:")
            for n in diag["notes"]:
                print(f"   - {n}")
        d["diagnose"] = diag
    if a.check:
        print(f"CHECK: {h['overall']}")
        raise SystemExit({"ok": 0, "warn": 1, "crit": 2, "unknown": 3}[h["overall"]])
    if not a.diagnose:
        print(f"\n-- {L.get('battery', 'Battery')} --")
        for bn, bi in d["battery"].items():
            print(f"  {bn}: {bi.get('capacity','?')}% status={bi.get('status','?')}")
    if a.sec:
        import sec_bridge
        print(f"\n-- {L.get('tab_security', 'Security')} (read-only, security-rocket) --")
        for key, res in sec_bridge.run_all().items():
            if res.get("status") == "not_configured":
                mark = "ℹ️"
            else:
                mark = "✅" if res["ok"] else "⚠️"
            print(f"\n[{mark} {key}]")
            print(res["output"][:3000])
        d["security_note"] = "read-only bridge; modifying scripts are blocked"
    if a.full:
        inv = sys_reader.get_inventory()
        d["inventory"] = inv
        print(f"\n-- INVENTORY --")
        print(f"DMI: {inv['dmi']['sys_vendor']} {inv['dmi']['product_name']} | board: {inv['dmi']['board_name']} | BIOS: {inv['dmi']['bios_version']}")
        print("GPU:")
        for g in inv["pci"]["gpu"]:
            print(f"  {g}")
        print("Disks:")
        for disk in inv["disks"]:
            if isinstance(disk, dict) and "name" in disk:
                print(f"  {disk['name']}: {disk.get('size','?')} {disk.get('model','?')} [{disk.get('type','?')}]")
        print(f"RAM: {inv['ram'].get('mem_total','?')} (method: {inv['ram'].get('method','?')})")
        print("Network:")
        for name, ni in inv["net"].items():
            print(f"  {name}: {ni['state']} {ni['driver']} {','.join(ni['ipv4']) or 'no IP'}")
        print(f"USB: {len(inv['usb'])} devices")
        for u in inv["usb"][:12]:
            print(f"  {u}")
        print(f"Display: {inv['displays']['lid']} | docked={inv['displays']['docked']}")
        for c in inv["displays"]["connected"]:
            print(f"  {c}")
        print("Audio:")
        for acard in inv["audio"]:
            print(f"  {acard}")
    if a.json:
        print(json.dumps(d, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
