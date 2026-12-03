#!/usr/bin/env python3
"""
sec_bridge.py — READ-ONLY bridge to security-rocket.
Changes NOTHING: runs preflight_check.sh / system_check.sh /
security_report.sh, captures stdout+stderr with a timeout, returns text.
Modifying scripts (oneclick_harden.sh, ufw_manager.sh) are intentionally
unavailable through this bridge — run hardening manually in a terminal.
"""
import os
import subprocess
import sys

# Directory with security-rocket scripts.
# Security: only bundled repo-local scripts are allowed by default. An env override
# is accepted only when it resolves to the bundled security-rocket directory.
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_BUNDLED_SEC_DIR = os.path.join(_REPO_ROOT, "tools", "security-rocket")


def _resolve_sec_dir() -> str:
    bundled = os.path.realpath(_BUNDLED_SEC_DIR) if os.path.isdir(_BUNDLED_SEC_DIR) else ""
    env_dir = os.environ.get("OPENHMM_SEC_DIR")
    if not env_dir:
        return bundled
    env_real = os.path.realpath(env_dir)
    if bundled and env_real == bundled:
        return bundled
    print(
        "[!] Ignoring OPENHMM_SEC_DIR=%r: only bundled %r is allowed."
        % (env_dir, _BUNDLED_SEC_DIR),
        file=sys.stderr,
    )
    return bundled


SEC_DIR = _resolve_sec_dir()

READONLY_SCRIPTS = {
    "preflight": "preflight_check.sh",
    "system": "system_check.sh",
    "report": "security_report.sh",
}

BLOCKED = ("oneclick_harden.sh", "ufw_manager.sh", "apply_and_verify.sh",
           "reinstall_core_components.sh")


def sec_dir_ok() -> bool:
    return bool(SEC_DIR) and os.path.isdir(SEC_DIR)


def run_check(name: str, timeout: int = 60) -> dict:
    """Run one read-only check. Returns {name, ok, output}."""
    if name in BLOCKED or name not in READONLY_SCRIPTS:
        return {"name": name, "ok": False,
                "output": "BLOCKED: this script modifies the system — run it manually in a terminal."}
    if not sec_dir_ok():
        return {"name": name, "ok": False, "status": "not_configured",
                "output": (
                    "security-rocket is not configured. "
                    "Set OPENHMM_SEC_DIR to the directory containing "
                    "preflight_check.sh/system_check.sh/security_report.sh to enable read-only security checks."
                )}
    script = os.path.join(SEC_DIR, READONLY_SCRIPTS[name])
    if not os.path.exists(script):
        return {"name": name, "ok": False,
                "output": f"Script not found: {script} (set OPENHMM_SEC_DIR if it lives elsewhere)."}
    try:
        env = os.environ.copy()
        env["DEBIAN_FRONTEND"] = "noninteractive"
        interactive = sys.stdin.isatty() and os.environ.get("OPENHMM_NONINTERACTIVE") != "1"
        if not interactive:
            # Prevent sudo from prompting for password in non-interactive dashboard/API runs.
            env["SUDO_ASKPASS"] = "/bin/false"
        r = subprocess.run(["bash", script], capture_output=True, text=True,
                           timeout=timeout, cwd=SEC_DIR, env=env,
                           stdin=None if interactive else subprocess.DEVNULL)
        out = (r.stdout or "") + (("\n[stderr]\n" + r.stderr) if r.stderr else "")
        return {"name": name, "ok": r.returncode == 0,
                "output": out.strip()[:20000]}
    except subprocess.TimeoutExpired:
        return {"name": name, "ok": False,
                "output": f"Timeout after {timeout}s — the script hung, nothing was changed."}
    except Exception as e:
        return {"name": name, "ok": False, "output": f"Bridge error: {e}"}


def run_all(timeout_each: int = 60) -> dict:
    return {k: run_check(k, timeout_each) for k in READONLY_SCRIPTS}


if __name__ == "__main__":
    import json
    print(json.dumps(run_all(), indent=2, ensure_ascii=False))
