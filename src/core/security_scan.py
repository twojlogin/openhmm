#!/usr/bin/env python3
"""Cached single-flight execution for read-only security checks."""
from __future__ import annotations

import concurrent.futures
import threading
import time


_LOCK = threading.Lock()
_LAST_TS = 0.0
_LAST_RESULT = None
_RUNNING = False


def get_security_report(sec_bridge, *, ttl_seconds: int = 30, timeout: int = 20):
    """Return (payload, status_code). Caches successful scans briefly."""
    global _LAST_TS, _LAST_RESULT, _RUNNING

    now = time.time()
    with _LOCK:
        if _LAST_RESULT is not None and (now - _LAST_TS) < ttl_seconds:
            return _LAST_RESULT, 200
        if _RUNNING:
            return {"error": "security scan already running", "retry_after_seconds": 5}, 429
        _RUNNING = True

    try:
        names = list(sec_bridge.READONLY_SCRIPTS)
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(names)) as ex:
            futs = {ex.submit(sec_bridge.run_check, name, timeout): name for name in names}
            result = {}
            for fut in concurrent.futures.as_completed(futs):
                name = futs[fut]
                try:
                    result[name] = fut.result()
                except Exception as e:
                    result[name] = {"name": name, "ok": False, "output": f"Bridge error: {e}"}
        out = {name: result.get(name, {"name": name, "ok": False, "output": "Missing result"}) for name in names}
        with _LOCK:
            _LAST_RESULT = out
            _LAST_TS = time.time()
        return out, 200
    finally:
        with _LOCK:
            _RUNNING = False


def _reset_for_tests():
    global _LAST_TS, _LAST_RESULT, _RUNNING
    with _LOCK:
        _LAST_TS = 0.0
        _LAST_RESULT = None
        _RUNNING = False
