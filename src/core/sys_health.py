#!/usr/bin/env python3
"""
sys_health.py — health checks, diagnose, profile matching. Internal module.
Use sys_reader.py as the stable facade.
"""
from __future__ import annotations

try:
    from sys_collect import (
        get_all, get_gpu_info, get_storage_info, get_batteries_detail, get_net_ifaces,
        battery_wear, _size_to_gib,
    )
except ImportError:
    from core.sys_collect import (
        get_all, get_gpu_info, get_storage_info, get_batteries_detail, get_net_ifaces,
        battery_wear, _size_to_gib,
    )

# ── Health layer: pure functions, no I/O, 100% testable with mocks ──

# Sensors that actually report CPU temperature (others, e.g. wifi/battery, can cause false alarms).
CPU_SENSOR_HINTS = ("coretemp", "k10temp", "zenpower", "cpu_thermal", "package")


def cpu_temps(sensors: dict) -> list:
    """CPU temperatures only. Fallback: all temperatures when no CPU sensor matches."""
    picked = []
    for name, s in (sensors or {}).items():
        if any(h in name.lower() for h in CPU_SENSOR_HINTS):
            picked.extend(s.get("temperatures", {}).values())
    if not picked:
        for s in (sensors or {}).values():
            picked.extend(s.get("temperatures", {}).values())
    return [float(v) for v in picked]


def effective_thresholds(sensors: dict, fallback_warn: float = 85.0,
                         fallback_crit: float = 95.0) -> tuple:
    """Warn/crit thresholds from the kernel (temp1_max → warn, temp1_crit → crit).
    Takes the minimum from CPU sensors; when the kernel is silent, falls back to 85/95."""
    warns, crits = [], []
    for name, s in (sensors or {}).items():
        if any(h in name.lower() for h in CPU_SENSOR_HINTS):
            for lim in (s.get("limits", {}) or {}).values():
                if isinstance(lim, dict):
                    if lim.get("max"):
                        warns.append(float(lim["max"]))
                    if lim.get("crit"):
                        crits.append(float(lim["crit"]))
    warn = min(warns) if warns else fallback_warn
    crit = min(crits) if crits else fallback_crit
    if crit <= warn:
        crit = warn + 10.0
    return (warn, crit)


def temp_status(tmax: float | None, warn: float = 85.0, crit: float = 95.0) -> str:
    """ok | warn | crit | unknown — one function, one threshold, testable."""
    if tmax is None:
        return "unknown"
    if tmax >= crit:
        return "crit"
    if tmax >= warn:
        return "warn"
    return "ok"



def assess_health(data: dict | None = None) -> dict:
    """One call → full verdict: temp/fan/battery. Used by CLI exit code and API."""
    data = data if data is not None else get_all()
    sensors = data.get("sensors", {})
    cpus = cpu_temps(sensors)
    tmax = max(cpus) if cpus else None
    warn_thr, crit_thr = effective_thresholds(sensors)
    tstat = temp_status(tmax, warn=warn_thr, crit=crit_thr)
    fan = data.get("fan", {})
    fstat = "ok" if fan.get("enabled") else "warn"
    bats = {}
    worst_wear = None
    for name, bat in (data.get("battery", {}) or {}).items():
        w = battery_wear(bat)
        cap = bat.get("capacity")
        try:
            cap = int(str(cap).rstrip("%")) if cap is not None else None
        except (TypeError, ValueError):
            cap = None
        bstat = "unknown"
        if w["wear_pct"] is not None:
            bstat = "crit" if w["wear_pct"] >= 40 else "warn" if w["wear_pct"] >= 20 else "ok"
        elif cap is not None:
            bstat = "ok"
        bats[name] = {**w, "capacity": cap, "status": bstat}
        if w["wear_pct"] is not None and (worst_wear is None or w["wear_pct"] > worst_wear):
            worst_wear = w["wear_pct"]
    # Battery wear is reported separately so it does not mask healthy thermals/fan.
    system_overall = "ok"
    for s in [tstat, fstat]:
        if s == "crit":
            system_overall = "crit"
            break
        if s == "warn":
            system_overall = "warn"
    battery_overall = "ok"
    for b in bats.values():
        bs = b.get("status", "unknown")
        if bs == "crit":
            battery_overall = "crit"
            break
        if bs == "warn":
            battery_overall = "warn"
    return {"overall": system_overall, "system_overall": system_overall,
            "battery_overall": battery_overall,
            "temp": {"max": tmax, "status": tstat,
                     "warn_thr": warn_thr, "crit_thr": crit_thr},
            "fan": {"status": fstat, "level": fan.get("level"), "speed": fan.get("speed")},
            "batteries": bats, "worst_wear_pct": worst_wear}



def match_profile(hw: dict, profile: dict) -> dict:
    """Compare detected hardware against a local profile. 100% local."""
    req = profile.get("requirements", {})
    cpu = hw.get("cpu", {})
    mem = hw.get("memory", {})
    gpus = hw.get("gpu") or []
    storage = hw.get("storage") or []

    ram_gib = None
    if mem.get("MemTotal"):
        try:
            ram_gib = int(mem["MemTotal"]) / 1024 / 1024
        except Exception:
            ram_gib = None
    disk_gib = None
    for d in storage:
        sz = _size_to_gib(d.get("size"))
        if sz and (disk_gib is None or sz > disk_gib):
            disk_gib = sz

    gpu_name = " ".join([g.get("name", "") for g in gpus]).lower()
    cpu_name = (cpu.get("model") or "").lower()
    cores = cpu.get("cores") or 0
    threads = cpu.get("threads") or 0

    checks = {}

    # CPU
    cpu_req = req.get("cpu", {})
    min_cores = cpu_req.get("min_cores", 0)
    cpu_keywords = [k.lower() for k in cpu_req.get("keywords_any", [])]
    cpu_ok = cores >= min_cores if min_cores else True
    cpu_kw_ok = any(k in cpu_name for k in cpu_keywords) if cpu_keywords else True
    if not cpu_req:
        checks["cpu"] = {"status": "unknown", "detail": "No CPU requirement"}
    elif cpu_ok and cpu_kw_ok:
        checks["cpu"] = {"status": "green", "detail": f"{cpu.get('model','N/A')} ({cores}C/{threads}T)"}
    elif cores >= max(1, min_cores - 2):
        checks["cpu"] = {"status": "yellow", "detail": f"{cpu.get('model','N/A')} ({cores}C/{threads}T) - borderline"}
    else:
        checks["cpu"] = {"status": "red", "detail": f"{cpu.get('model','N/A')} ({cores}C/{threads}T)"}

    # RAM
    ram_req = req.get("ram_gib", {})
    min_ram = ram_req.get("min", 0)
    rec_ram = ram_req.get("recommended", min_ram)
    if not ram_req:
        checks["ram"] = {"status": "unknown", "detail": "No RAM requirement"}
    elif ram_gib is None:
        checks["ram"] = {"status": "yellow", "detail": "RAM unknown"}
    elif ram_gib >= rec_ram:
        checks["ram"] = {"status": "green", "detail": f"{ram_gib:.1f} GiB"}
    elif ram_gib >= min_ram:
        checks["ram"] = {"status": "yellow", "detail": f"{ram_gib:.1f} GiB (min {min_ram} GiB)"}
    else:
        checks["ram"] = {"status": "red", "detail": f"{ram_gib:.1f} GiB (need {min_ram} GiB)"}

    # GPU
    gpu_req = req.get("gpu", {})
    gpu_keywords = [k.lower() for k in gpu_req.get("keywords_any", [])]
    gpu_min_vram = gpu_req.get("min_vram_gib")
    if not gpu_req:
        checks["gpu"] = {"status": "unknown", "detail": "No GPU requirement"}
    elif gpu_keywords and any(k in gpu_name for k in gpu_keywords):
        checks["gpu"] = {"status": "green", "detail": ", ".join(g.get("name","N/A") for g in gpus)}
    elif gpus and gpus[0].get("name") not in (None, "N/A"):
        # No keyword match; if profile needs discrete/VRAM, be conservative
        if gpu_min_vram:
            checks["gpu"] = {"status": "yellow", "detail": f"{gpus[0].get('name','N/A')} (VRAM unknown)"}
        else:
            checks["gpu"] = {"status": "yellow", "detail": ", ".join(g.get("name","N/A") for g in gpus)}
    else:
        checks["gpu"] = {"status": "yellow", "detail": "GPU unknown"}

    # Disk
    disk_req = req.get("disk_gib", {})
    min_disk = disk_req.get("min", 0)
    if not disk_req:
        checks["disk"] = {"status": "unknown", "detail": "No disk requirement"}
    elif disk_gib is None:
        checks["disk"] = {"status": "yellow", "detail": "Disk unknown"}
    elif disk_gib >= min_disk:
        checks["disk"] = {"status": "green", "detail": f"{disk_gib:.1f} GiB available/largest disk"}
    else:
        checks["disk"] = {"status": "red", "detail": f"{disk_gib:.1f} GiB (need {min_disk} GiB)"}

    overall = "green"
    vals = [c["status"] for c in checks.values()]
    if "red" in vals:
        overall = "red"
    elif "yellow" in vals or "unknown" in vals:
        overall = "yellow"
    return {"profile": profile.get("id"), "name": profile.get("name"), "overall": overall, "checks": checks}


def _cpu_tier(cores: int) -> str:
    if cores >= 16:
        return "excellent"
    if cores >= 8:
        return "good"
    if cores >= 6:
        return "ok"
    if cores >= 4:
        return "fair"
    if cores >= 2:
        return "weak"
    return "unknown"


def _ram_tier(gib: float | None) -> str:
    if gib is None:
        return "unknown"
    if gib >= 32:
        return "excellent"
    if gib >= 16:
        return "good"
    if gib >= 8:
        return "ok"
    if gib >= 4:
        return "fair"
    if gib >= 2:
        return "weak"
    return "very-weak"


def diagnose(data: dict | None = None) -> dict:
    """Full local computer check report (no external APIs)."""
    data = data if data is not None else get_all()
    machine = data.get("machine", {})
    cpu = data.get("cpu", {})
    mem = data.get("memory", {})
    gpus = get_gpu_info()
    storage = get_storage_info()
    health = assess_health(data)
    bats = get_batteries_detail()
    net = get_net_ifaces()

    cores = int(cpu.get("cores") or 0)
    threads = int(cpu.get("threads") or 0)
    ram_gib = None
    if mem.get("MemTotal"):
        try:
            ram_gib = round(int(mem["MemTotal"]) / 1024 / 1024, 1)
        except Exception:
            ram_gib = None
    disk_total_gib = None
    for d in storage:
        sz = _size_to_gib(d.get("size"))
        if sz and (disk_total_gib is None or sz > disk_total_gib):
            disk_total_gib = round(sz, 1)

    gpu_names = [g.get("name", "N/A") for g in gpus if g.get("name") not in (None, "", "N/A")]
    gpu_ok = bool(gpu_names)

    checks = {}
    checks["cpu"] = {
        "status": "ok" if cores >= 4 else ("warn" if cores >= 2 else "crit"),
        "detail": f"{cpu.get('model') or 'N/A'} ({cores}C/{threads}T, tier: {_cpu_tier(cores)})",
    }
    checks["ram"] = {
        "status": "ok" if (ram_gib or 0) >= 8 else ("warn" if (ram_gib or 0) >= 4 else "crit"),
        "detail": f"{ram_gib} GiB (tier: {_ram_tier(ram_gib)})" if ram_gib is not None else "N/A",
    }
    checks["disk"] = {
        "status": "ok" if (disk_total_gib or 0) >= 64 else ("warn" if (disk_total_gib or 0) > 0 else "unknown"),
        "detail": f"{disk_total_gib} GiB largest disk" if disk_total_gib is not None else "N/A",
    }
    checks["gpu"] = {
        "status": "ok" if gpu_ok else "warn",
        "detail": ", ".join(gpu_names) if gpu_names else "N/A",
    }
    checks["temp"] = {
        "status": health.get("temp", {}).get("status", "unknown"),
        "detail": (f"max {health['temp']['max']}°C" if health.get("temp", {}).get("max") is not None else "N/A")
                  + f" (warn {health.get('temp',{}).get('warn_thr')}°C / crit {health.get('temp',{}).get('crit_thr')}°C)",
    }
    checks["fan"] = {
        "status": health.get("fan", {}).get("status", "unknown"),
        "detail": f"level={health.get('fan',{}).get('level','N/A')} speed={health.get('fan',{}).get('speed','N/A')} RPM",
    }
    checks["battery"] = {
        "status": health.get("battery_overall", "unknown"),
        "detail": ", ".join([f"{n}: wear {b.get('wear_pct','N/A')}% ({b.get('wear_status','?')})" for n, b in (bats or {}).items()]) or "No battery / N/A",
    }

    notes = []
    if not machine.get("supported"):
        notes.append("Model not in ThinkPad DMI map (showing raw DMI).")
    if ram_gib is not None and ram_gib < 8:
        notes.append("Low RAM: 8 GiB+ recommended for comfortable multitasking.")
    if health.get("temp", {}).get("status") == "crit":
        notes.append("CPU temperature critical: check cooling, paste, fan, and thinkfan.")
    elif health.get("temp", {}).get("status") == "warn":
        notes.append("CPU temperature elevated: consider cleaning heatsink/fan.")
    if any(b.get("wear_status") == "crit" for b in (bats or {}).values()):
        notes.append("Battery wear is high (>=40%): consider replacement.")
    if not notes:
        notes.append("No critical issues detected by local checks.")

    overall = "ok"
    vals = [c.get("status") for c in checks.values()]
    if "crit" in vals:
        overall = "crit"
    elif "warn" in vals or "unknown" in vals:
        overall = "warn"

    return {
        "overall": overall,
        "machine": machine,
        "cpu": {"model": cpu.get("model", "N/A"), "cores": cores, "threads": threads, "tier": _cpu_tier(cores)},
        "memory": {"total_gib": ram_gib, "available_gib": round(int(mem["MemAvailable"]) / 1024 / 1024, 1) if mem.get("MemAvailable") else None, "tier": _ram_tier(ram_gib)},
        "gpu": gpus,
        "storage": storage,
        "network": {"interfaces": list((net or {}).keys()), "count": len(net or {})},
        "health": health,
        "batteries": bats,
        "checks": checks,
        "notes": notes,
    }


