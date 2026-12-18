#!/usr/bin/env python3
"""
sys_reader.py — Universal ThinkPad/Lenovo hardware detection & sensor reader.
Pure Python stdlib, no external deps. Part of OpenHMM.
"""

import os
import glob
import json
from pathlib import Path

# ──────────────────────────────────────────────────────────────────────
# DMI product_name → Marketing model mapping
# Source: Lenovo PSREF, thinkwiki.de, linux-hardware.org
# ──────────────────────────────────────────────────────────────────────
THINKPAD_DMI_MAP = {
    # T-series
    "20AN": "ThinkPad T440p", "20AM": "ThinkPad T440p",
    "20AT": "ThinkPad T440", "20AU": "ThinkPad T440",
    "20AW": "ThinkPad T440s", "20AX": "ThinkPad T440s",
    "20BF": "ThinkPad T450", "20BG": "ThinkPad T450",
    "20BH": "ThinkPad T450s", "20BJ": "ThinkPad T450s",
    "20BK": "ThinkPad T550", "20BL": "ThinkPad T550",
    "20BM": "ThinkPad T560", "20BN": "ThinkPad T560",
    "20BO": "ThinkPad T460", "20BP": "ThinkPad T460",
    "20BQ": "ThinkPad T460s", "20BR": "ThinkPad T460s",
    "20BS": "ThinkPad T460p", "20BT": "ThinkPad T460p",
    "20BU": "ThinkPad T560", "20BV": "ThinkPad T560",
    "20BW": "ThinkPad T470", "20BX": "ThinkPad T470",
    "20BY": "ThinkPad T470s", "20BZ": "ThinkPad T470s",
    "20C0": "ThinkPad T570", "20C1": "ThinkPad T570",
    "20C2": "ThinkPad T470p", "20C3": "ThinkPad T470p",
    "20C4": "ThinkPad T480", "20C5": "ThinkPad T480",
    "20C6": "ThinkPad T480s", "20C7": "ThinkPad T480s",
    "20C8": "ThinkPad T580", "20C9": "ThinkPad T580",
    "20CA": "ThinkPad T490", "20CB": "ThinkPad T490",
    "20CC": "ThinkPad T490s", "20CD": "ThinkPad T490s",
    "20CE": "ThinkPad T495", "20CF": "ThinkPad T495",
    "20CG": "ThinkPad T495s", "20CH": "ThinkPad T495s",
    "20CI": "ThinkPad T14 Gen 1", "20CJ": "ThinkPad T14 Gen 1",
    "20CK": "ThinkPad T14s Gen 1", "20CL": "ThinkPad T14s Gen 1",
    "20CM": "ThinkPad T15 Gen 1", "20CN": "ThinkPad T15 Gen 1",
    "20CO": "ThinkPad T14 Gen 2", "20CP": "ThinkPad T14 Gen 2",
    "20CQ": "ThinkPad T14s Gen 2", "20CR": "ThinkPad T14s Gen 2",
    "20CS": "ThinkPad T15 Gen 2", "20CT": "ThinkPad T15 Gen 2",
    "20CU": "ThinkPad T14 Gen 3", "20CV": "ThinkPad T14 Gen 3",
    # X-series
    # NOTE: 4-char codes MUST be unique in the whole dict — a duplicate
    # silently overwrites the earlier entry (X/Yoga once clobbered T-series here).
    # Do not add a code that already exists without verifying against PSREF.
    # Suspicious entries were removed; TODO: fill in from https://psref.lenovo.com
    "20AL": "ThinkPad X240",
    "20AO": "ThinkPad X240s",
    "20AP": "ThinkPad X250", "20AQ": "ThinkPad X250",
    "20AR": "ThinkPad X260", "20AS": "ThinkPad X260",
    "20AZ": "ThinkPad X395", "20B0": "ThinkPad X395",
    "20B1": "ThinkPad X13 Gen 1", "20B2": "ThinkPad X13 Gen 1",
    "20B3": "ThinkPad X13 AMD Gen 1", "20B4": "ThinkPad X13 AMD Gen 1",
    # X1 Carbon
    "20A7": "ThinkPad X1 Carbon Gen 2", "20A8": "ThinkPad X1 Carbon Gen 2",
    "20B5": "ThinkPad X1 Carbon Gen 3", "20B6": "ThinkPad X1 Carbon Gen 3",
    "20B7": "ThinkPad X1 Carbon Gen 4", "20B8": "ThinkPad X1 Carbon Gen 4",
    "20B9": "ThinkPad X1 Carbon Gen 5", "20BA": "ThinkPad X1 Carbon Gen 5",
    "20BB": "ThinkPad X1 Carbon Gen 6", "20BC": "ThinkPad X1 Carbon Gen 6",
    "20BD": "ThinkPad X1 Carbon Gen 7", "20BE": "ThinkPad X1 Carbon Gen 7",
    "20BI": "ThinkPad X1 Carbon Gen 9",
    # Gen 8/10/11/12 and the whole X1 Yoga series had codes colliding with T-series
    # (20BF-20BO, 20C0-20CF) — removed, to be filled in from PSREF.
    # W/P-series (mobile workstations)
    "20D0": "ThinkPad W540", "20D1": "ThinkPad W540",
    "20D2": "ThinkPad W541", "20D3": "ThinkPad W541",
    "20D4": "ThinkPad P50", "20D5": "ThinkPad P50",
    "20D6": "ThinkPad P70", "20D7": "ThinkPad P70",
    "20D8": "ThinkPad P51", "20D9": "ThinkPad P51",
    "20DA": "ThinkPad P51s", "20DB": "ThinkPad P51s",
    "20DC": "ThinkPad P71", "20DD": "ThinkPad P71",
    "20DE": "ThinkPad P52", "20DF": "ThinkPad P52",
    "20DG": "ThinkPad P52s", "20DH": "ThinkPad P52s",
    "20DI": "ThinkPad P72", "20DJ": "ThinkPad P72",
    "20DK": "ThinkPad P53", "20DL": "ThinkPad P53",
    "20DM": "ThinkPad P53s", "20DN": "ThinkPad P53s",
    "20DO": "ThinkPad P73", "20DP": "ThinkPad P73",
    "20DQ": "ThinkPad P1 Gen 1", "20DR": "ThinkPad P1 Gen 1",
    "20DS": "ThinkPad P1 Gen 2", "20DT": "ThinkPad P1 Gen 2",
    "20DU": "ThinkPad P1 Gen 3", "20DV": "ThinkPad P1 Gen 3",
    "20DW": "ThinkPad P1 Gen 4", "20DX": "ThinkPad P1 Gen 4",
    "20DY": "ThinkPad P1 Gen 5", "20DZ": "ThinkPad P1 Gen 5",
    "20E0": "ThinkPad P1 Gen 6", "20E1": "ThinkPad P1 Gen 6",
    # E-series (Edge)
    "20E2": "ThinkPad E14 Gen 1", "20E3": "ThinkPad E14 Gen 1",
    "20E4": "ThinkPad E15 Gen 1", "20E5": "ThinkPad E15 Gen 1",
    "20E6": "ThinkPad E14 Gen 2", "20E7": "ThinkPad E14 Gen 2",
    "20E8": "ThinkPad E15 Gen 2", "20E9": "ThinkPad E15 Gen 2",
    "20EA": "ThinkPad E14 Gen 3", "20EB": "ThinkPad E14 Gen 3",
    "20EC": "ThinkPad E15 Gen 3", "20ED": "ThinkPad E15 Gen 3",
    # L-series
    "20EE": "ThinkPad L13 Gen 1", "20EF": "ThinkPad L13 Gen 1",
    "20EG": "ThinkPad L14 Gen 1", "20EH": "ThinkPad L14 Gen 1",
    "20EI": "ThinkPad L15 Gen 1", "20EJ": "ThinkPad L15 Gen 1",
    # Yoga
    "20EK": "ThinkPad X12 Detachable", "20EL": "ThinkPad X12 Detachable",
    # Older classics (T420-T430, X220-X230, etc.) - add as needed
    "4236": "ThinkPad T420", "4237": "ThinkPad T420",
    "4238": "ThinkPad T420i", "4239": "ThinkPad T420i",
    "4240": "ThinkPad T520", "4241": "ThinkPad T520",
    "4242": "ThinkPad T520i", "4243": "ThinkPad T520i",
    "4286": "ThinkPad W520", "4287": "ThinkPad W520",
    "4290": "ThinkPad X220", "4291": "ThinkPad X220",
    "4292": "ThinkPad X220i", "4293": "ThinkPad X220i",
    "4294": "ThinkPad X220 Tablet", "4295": "ThinkPad X220 Tablet",
    "4296": "ThinkPad X230", "4297": "ThinkPad X230",
    "4298": "ThinkPad X230i", "4299": "ThinkPad X230i",
    "2306": "ThinkPad T430", "2307": "ThinkPad T430",
    "2308": "ThinkPad T430i", "2309": "ThinkPad T430i",
    "2310": "ThinkPad T530", "2311": "ThinkPad T530",
    "2312": "ThinkPad T530i", "2313": "ThinkPad T530i",
    "2314": "ThinkPad W530", "2315": "ThinkPad W530",
}

# ──────────────────────────────────────────────────────────────────────

def read_dmi_file(path: str) -> str:
    try:
        with open(path, "r") as f:
            return f.read().strip()
    except Exception:
        return ""

def get_thinkpad_model() -> dict:
    """
    Returns dict with vendor, model (marketing name), product_code, supported bool.
    """
    vendor = read_dmi_file("/sys/class/dmi/id/sys_vendor")
    product_name = read_dmi_file("/sys/class/dmi/id/product_name")
    product_version = read_dmi_file("/sys/class/dmi/id/product_version")
    product_family = read_dmi_file("/sys/class/dmi/id/product_family")
    board_name = read_dmi_file("/sys/class/dmi/id/board_name")
    board_version = read_dmi_file("/sys/class/dmi/id/board_version")
    bios_version = read_dmi_file("/sys/class/dmi/id/bios_version")
    bios_date = read_dmi_file("/sys/class/dmi/id/bios_date")

    # Try exact match first
    model = THINKPAD_DMI_MAP.get(product_name, product_name)

    # Fallback: try prefix match (first 4-8 chars)
    if model == product_name:
        for prefix, name in THINKPAD_DMI_MAP.items():
            if product_name.startswith(prefix):
                model = name
                break

    is_lenovo = "lenovo" in vendor.lower() or "lenovo" in board_name.lower()
    is_thinkpad = any("thinkpad" in (v or "").lower() for v in (model, product_name, product_version, product_family, board_name))

    return {
        "vendor": vendor or "Unknown",
        "model": model,
        "product_code": product_name,
        "product_version": product_version,
        "product_family": product_family,
        "board_name": board_name,
        "board_version": board_version,
        "bios_version": bios_version,
        "bios_date": bios_date,
        "supported": is_lenovo and is_thinkpad,
        "dmi_match": model != product_name,
    }

def scan_hardware_sensors() -> dict:
    """
    Scan all hwmon devices, return dict: sensor_name → {sys_path, readings: {label: temp_C}}
    """
    sensors = {}
    for path in glob.glob("/sys/class/hwmon/hwmon*"):
        try:
            name_file = os.path.join(path, "name")
            if not os.path.exists(name_file):
                continue
            with open(name_file, "r") as f:
                sensor_name = f.read().strip()

            temp_data = {}
            limit_data = {}
            for t_in in glob.glob(os.path.join(path, "temp*_input")):
                label_file = t_in.replace("_input", "_label")
                label = os.path.basename(t_in).replace("_input", "")
                if os.path.exists(label_file):
                    with open(label_file, "r") as f:
                        label = f.read().strip()
                try:
                    with open(t_in, "r") as f:
                        val = int(f.read().strip()) / 1000.0
                    # Kernel 7.x: thinkpad_acpi reports non-existent sensors as 0.
                    # Some broken sensors also report small negative values; treat non-positive as invalid.
                    if val <= 0.0:
                        continue
                    temp_data[label] = round(val, 1)
                    # Real thresholds from the kernel (instead of guessed 85/95).
                    lim = {}
                    for suffix, key in (("_crit", "crit"), ("_max", "max"),
                                        ("_emergency", "emergency")):
                        lf = t_in.replace("_input", suffix)
                        try:
                            if os.path.exists(lf):
                                with open(lf, "r") as f:
                                    lim[key] = round(int(f.read().strip()) / 1000.0, 1)
                        except Exception:
                            continue
                    if lim:
                        limit_data[label] = lim
                except Exception:
                    continue

            # Also grab fan speeds if present
            fan_data = {}
            for fan_in in glob.glob(os.path.join(path, "fan*_input")):
                label_file = fan_in.replace("_input", "_label")
                label = os.path.basename(fan_in).replace("_input", "")
                if os.path.exists(label_file):
                    with open(label_file, "r") as f:
                        label = f.read().strip()
                try:
                    with open(fan_in, "r") as f:
                        fan_data[label] = int(f.read().strip())
                except Exception:
                    continue

            sensors[sensor_name] = {
                "sys_path": path,
                "temperatures": temp_data,
                "limits": limit_data,
                "fans": fan_data,
            }
        except Exception:
            continue
    return sensors

def get_thinkfan_status() -> dict:
    """
    Read thinkpad_acpi fan status from /proc/acpi/ibm/fan
    """
    status = {"enabled": False, "level": "unknown", "speed": 0, "commands": []}
    fan_path = "/proc/acpi/ibm/fan"
    if os.path.exists(fan_path):
        try:
            status["enabled"] = True
            with open(fan_path, "r") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("status:"):
                        status["status"] = line.split(":", 1)[1].strip()
                    elif line.startswith("speed:"):
                        status["speed"] = int(line.split(":", 1)[1].strip())
                    elif line.startswith("level:"):
                        status["level"] = line.split(":", 1)[1].strip()
                    elif line.startswith("commands:"):
                        status["commands"] = line.split(":", 1)[1].strip().split()
        except Exception:
            pass
    return status

def get_battery_info() -> dict:
    """
    Read battery info from /sys/class/power_supply/BAT*
    """
    bat_info = {}
    for bat in glob.glob("/sys/class/power_supply/BAT*"):
        name = os.path.basename(bat)
        data = {}
        for key in ("status", "capacity", "voltage_now", "current_now",
                    "energy_now", "energy_full", "energy_full_design",
                    "power_now", "cycle_count", "model_name", "manufacturer",
                    "technology", "serial_number"):
            val = read_dmi_file(os.path.join(bat, key))
            if val:
                # Convert micro-units
                if key in ("voltage_now", "current_now", "power_now"):
                    try:
                        data[key] = round(int(val) / 1_000_000, 2)
                    except Exception:
                        data[key] = val
                elif key in ("energy_now", "energy_full", "energy_full_design"):
                    try:
                        data[key] = round(int(val) / 1_000_000, 2)
                    except Exception:
                        data[key] = val
                else:
                    data[key] = val
        if data:
            bat_info[name] = data
    return bat_info

def get_cpu_info() -> dict:
    """
    Basic CPU info from /proc/cpuinfo
    """
    info = {"model": "", "cores": 0, "threads": 0, "mhz": 0}
    try:
        with open("/proc/cpuinfo", "r") as f:
            for line in f:
                if line.startswith("model name") and not info["model"]:
                    info["model"] = line.split(":", 1)[1].strip()
                elif line.startswith("cpu cores"):
                    info["cores"] = int(line.split(":", 1)[1].strip())
                elif line.startswith("siblings"):
                    info["threads"] = int(line.split(":", 1)[1].strip())
                elif line.startswith("cpu MHz") and not info["mhz"]:
                    info["mhz"] = round(float(line.split(":", 1)[1].strip()))
    except Exception:
        pass
    return info

def get_memory_info() -> dict:
    """
    Memory info from /proc/meminfo
    """
    info = {}
    try:
        with open("/proc/meminfo", "r") as f:
            for line in f:
                if ":" in line:
                    k, v = line.split(":", 1)
                    v = v.strip().split()[0]
                    try:
                        info[k] = int(v)  # kB
                    except Exception:
                        info[k] = v
    except Exception:
        pass
    return info

def _run(argv: list, timeout: int = 8) -> str:
    """Run a command WITHOUT a shell (argv list, stdin closed).
    Returns stdout (empty on missing command / timeout / returncode != 0).
    No shell=True — an interface name or disk model cannot inject commands."""
    import subprocess
    try:
        r = subprocess.run([str(a) for a in argv], capture_output=True,
                           text=True, timeout=timeout, stdin=subprocess.DEVNULL)
        if r.returncode != 0:
            return ""
        return (r.stdout or "").strip()
    except Exception:
        return ""


def get_dmi_full(redact: bool = False) -> dict:
    """Full DMI: serial, UUID, chassis, family, board. (Serial/UUID only for root or when exposed by kernel.)
    redact=True masks serial/UUID — for API responses to avoid leaking them over port forwards."""
    d = {
        "sys_vendor": read_dmi_file("/sys/class/dmi/id/sys_vendor"),
        "product_name": read_dmi_file("/sys/class/dmi/id/product_name"),
        "product_family": read_dmi_file("/sys/class/dmi/id/product_family"),
        "product_serial": read_dmi_file("/sys/class/dmi/id/product_serial"),
        "product_uuid": read_dmi_file("/sys/class/dmi/id/product_uuid"),
        "board_vendor": read_dmi_file("/sys/class/dmi/id/board_vendor"),
        "board_name": read_dmi_file("/sys/class/dmi/id/board_name"),
        "board_serial": read_dmi_file("/sys/class/dmi/id/board_serial"),
        "chassis_vendor": read_dmi_file("/sys/class/dmi/id/chassis_vendor"),
        "chassis_type": read_dmi_file("/sys/class/dmi/id/chassis_type"),
        "bios_vendor": read_dmi_file("/sys/class/dmi/id/bios_vendor"),
        "bios_version": read_dmi_file("/sys/class/dmi/id/bios_version"),
        "bios_date": read_dmi_file("/sys/class/dmi/id/bios_date"),
        "ec_firmware": read_dmi_file("/sys/class/dmi/id/ec_firmware_release"),
    }
    if redact:
        for k in ("product_serial", "product_uuid", "board_serial"):
            if d.get(k):
                d[k] = "***"
    return d


def get_pci_devices() -> dict:
    """VGA/GPU, audio, network, and other controllers from lspci."""
    out = _run(["lspci", "-nn"])
    devs = {"gpu": [], "audio": [], "network": [], "other": []}
    if not out:
        return devs
    for line in out.splitlines():
        low = line.lower()
        if "vga" in low or "3d controller" in low or "display controller" in low:
            devs["gpu"].append(line.strip())
        elif "audio" in low:
            devs["audio"].append(line.strip())
        elif "network controller" in low or "ethernet controller" in low:
            devs["network"].append(line.strip())
        elif len(devs["other"]) < 40:
            devs["other"].append(line.strip())
    return devs


def get_disks() -> list:
    """Disks from lsblk (JSON when possible, text fallback)."""
    import json as _json
    out = _run(["lsblk", "-J", "-o", "NAME,SIZE,TYPE,MODEL,SERIAL,MOUNTPOINT"])
    if out:
        try:
            return _json.loads(out).get("blockdevices", [])
        except Exception:
            pass
    out = _run(["lsblk", "-o", "NAME,SIZE,TYPE,MODEL,MOUNTPOINT"])
    return [{"raw": out}] if out else []


def get_ram_sticks() -> dict:
    """RAM sticks: dmidecode when root, otherwise a summary from meminfo."""
    import re as _re
    want = _re.compile(r"^\s*(Size|Type|Speed|Manufacturer|Part Number|Locator)\s*:")
    out = _run(["dmidecode", "-t", "memory"])
    out = "\n".join(l for l in out.splitlines() if want.search(l)) if out else ""
    if out and "No SMBIOS" not in out:
        sticks, cur, skip = [], {}, False
        for line in out.splitlines():
            if ":" not in line:
                continue
            k, v = [x.strip() for x in line.split(":", 1)]
            if k == "Size":
                # New slot: finalize the previous one, skip an empty slot entirely
                # (old code did `continue` without resetting cur — previous stick's
                # fields leaked into the next one)
                if cur.get("Part Number") and not skip:
                    sticks.append(cur)
                if v.startswith("No"):
                    cur, skip = {}, True
                else:
                    cur, skip = {"Size": v}, False
                continue
            if skip:
                continue
            cur[k] = v
            if k == "Part Number":
                sticks.append(cur)
                cur = {}
        if sticks:
            return {"method": "dmidecode", "sticks": sticks}
    total = read_dmi_file("/proc/meminfo").splitlines()
    mem_total = next((l for l in total if l.startswith("MemTotal:")), "")
    return {"method": "meminfo-fallback",
            "note": "dmidecode requires root — full stick details: sudo dmidecode -t memory",
            "mem_total": mem_total}


def get_net_ifaces() -> dict:
    """Network interfaces: state, MAC, IP, speed."""
    ifaces = {}
    for path in glob.glob("/sys/class/net/*"):
        name = os.path.basename(path)
        if name == "lo":
            continue
        state = read_dmi_file(os.path.join(path, "operstate"))
        mac = read_dmi_file(os.path.join(path, "address"))
        speed = read_dmi_file(os.path.join(path, "speed"))
        uevent = read_dmi_file(os.path.join(path, "device/uevent"))
        driver = ""
        for line in uevent.splitlines():
            if line.startswith("DRIVER="):
                driver = line.split("=", 1)[1]
        import re as _re2
        if not _re2.match(r"^[A-Za-z0-9._-]+$", name):
            continue
        raw = _run(["ip", "-o", "-4", "addr", "show", name])
        ips = [p.split()[3] for p in raw.splitlines() if len(p.split()) >= 4]
        ifaces[name] = {"state": state, "mac": mac,
                        "speed_mbps": speed if speed else "?",
                        "driver": driver, "ipv4": ips}
    return ifaces


def get_usb_devices() -> list:
    """USB devices from lsusb."""
    out = _run(["lsusb"])
    return out.splitlines() if out else []


def get_displays() -> dict:
    """Displays from xrandr + lid state."""
    lid = ""
    for p in glob.glob("/proc/acpi/button/lid/*/state"):
        lid = read_dmi_file(p)
        break
    out = _run(["xrandr", "--query"])
    connected = [l.strip() for l in out.splitlines()
                 if out and (" connected" in l or " primary" in l)] if out else []
    return {"lid": lid, "connected": connected,
            "docked": bool(lid and "closed" in lid.lower() and len(connected) > 1)}


def get_audio_cards() -> list:
    """Sound cards from /proc/asound/cards."""
    cards = []
    raw = read_dmi_file("/proc/asound/cards")
    for line in raw.splitlines():
        line = line.strip()
        if line and line[0].isdigit():
            cards.append(line)
    return cards


def get_inventory(redact: bool = False) -> dict:
    """Full hardware inventory — used by CLI --full and the dashboard.
    redact=True for API responses (masks serial/UUID)."""
    return {
        "dmi": get_dmi_full(redact=redact),
        "pci": get_pci_devices(),
        "disks": get_disks(),
        "ram": get_ram_sticks(),
        "net": get_net_ifaces(),
        "usb": get_usb_devices(),
        "displays": get_displays(),
        "audio": get_audio_cards(),
    }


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


def battery_wear(bat: dict) -> dict:
    """Battery wear from energy_full vs energy_full_design. Returns % or None."""
    try:
        full = float(bat.get("energy_full", 0) or 0)
        design = float(bat.get("energy_full_design", 0) or 0)
        if full > 0 and design > 0:
            return {"wear_pct": round((1 - full / design) * 100, 1),
                    "health_pct": round(full / design * 100, 1)}
    except (TypeError, ValueError):
        pass
    return {"wear_pct": None, "health_pct": None}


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


def get_gpu_info() -> list:
    """GPU info from /sys/class/drm and lspci fallback. Returns N/A-friendly list."""
    gpus = []
    seen = set()
    for card in sorted(glob.glob("/sys/class/drm/card[0-9]*")):
        dev = os.path.join(card, "device")
        if not os.path.isdir(dev):
            continue
        vendor = read_dmi_file(os.path.join(dev, "vendor"))
        device = read_dmi_file(os.path.join(dev, "device"))
        key = (vendor, device)
        if key in seen:
            continue
        seen.add(key)
        name = ""
        uevent = read_dmi_file(os.path.join(dev, "uevent"))
        for line in uevent.splitlines():
            if line.startswith("PCI_ID=") or line.startswith("MODALIAS="):
                pass
        # Try lspci for human-readable name
        slot = os.path.basename(os.path.realpath(dev))
        lspci = _run(["lspci", "-s", slot, "-nn"]) if slot else ""
        if lspci:
            name = lspci.split(": ", 1)[-1].strip()
        gpus.append({
            "slot": slot or "N/A",
            "vendor_id": vendor or "N/A",
            "device_id": device or "N/A",
            "name": name or "N/A",
        })
    if not gpus:
        # fallback to lspci parsing
        pci = get_pci_devices()
        for line in pci.get("gpu", []):
            gpus.append({"slot": "N/A", "vendor_id": "N/A", "device_id": "N/A", "name": line})
    return gpus or [{"slot": "N/A", "vendor_id": "N/A", "device_id": "N/A", "name": "N/A"}]


def get_storage_info() -> list:
    """Storage devices from lsblk. Returns N/A-friendly list."""
    disks = get_disks()
    out = []
    for d in disks:
        if not isinstance(d, dict):
            continue
        if "raw" in d:
            out.append({"name": "N/A", "size": "N/A", "type": "N/A", "model": d.get("raw", "N/A")})
            continue
        # lsblk -J returns blockdevices; include disks/partitions sensibly
        if d.get("type") in ("disk", "nvme", "loop", None):
            out.append({
                "name": d.get("name", "N/A"),
                "size": d.get("size", "N/A"),
                "type": d.get("type", "N/A"),
                "model": (d.get("model") or "N/A").strip() if isinstance(d.get("model"), str) else d.get("model", "N/A"),
                "mountpoint": d.get("mountpoint") or "N/A",
            })
    return out or [{"name": "N/A", "size": "N/A", "type": "N/A", "model": "N/A", "mountpoint": "N/A"}]


def get_batteries_detail() -> dict:
    """Per-battery detail including wear/health separate from thermals."""
    bat_info = get_battery_info()
    detail = {}
    for name, bat in bat_info.items():
        wear = battery_wear(bat)
        cap = bat.get("capacity")
        try:
            cap_i = int(str(cap).rstrip("%")) if cap is not None else None
        except Exception:
            cap_i = None
        status = "unknown"
        if wear["wear_pct"] is not None:
            status = "crit" if wear["wear_pct"] >= 40 else "warn" if wear["wear_pct"] >= 20 else "ok"
        elif cap_i is not None:
            status = "ok"
        detail[name] = {
            **bat,
            "capacity_pct": cap_i if cap_i is not None else "N/A",
            "wear_pct": wear["wear_pct"] if wear["wear_pct"] is not None else "N/A",
            "health_pct": wear["health_pct"] if wear["health_pct"] is not None else "N/A",
            "wear_status": status,
        }
    return detail


def _size_to_gib(val) -> float | None:
    """Parse sizes like '16G', '512G', '1T', '16384 MB' to GiB."""
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().upper().replace(" ", "").replace(",", ".")
    try:
        import re as _re
        m = _re.match(r"^([0-9]+(?:\.[0-9]+)?)(KIB|MIB|GIB|TIB|KB|MB|GB|TB|K|M|G|T|B)?$", s)
        if not m:
            return None
        num = float(m.group(1))
        unit = m.group(2) or "B"
        mult = {"B":1/(1024**3),"K":1/(1024**2),"KB":1/(1024**2),"KIB":1/(1024**2),
                "M":1/1024,"MB":1/1024,"MIB":1/1024,
                "G":1,"GB":1,"GIB":1,
                "T":1024,"TB":1024,"TIB":1024}.get(unit)
        if mult is None:
            return None
        return num * mult
    except Exception:
        return None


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


def get_all() -> dict:
    """One-shot: everything in one dict for API/CLI."""
    return {
        "machine": get_thinkpad_model(),
        "sensors": scan_hardware_sensors(),
        "fan": get_thinkfan_status(),
        "battery": get_battery_info(),
        "cpu": get_cpu_info(),
        "memory": get_memory_info(),
    }

if __name__ == "__main__":
    import sys
    data = get_all()
    print(json.dumps(data, indent=2, ensure_ascii=False))