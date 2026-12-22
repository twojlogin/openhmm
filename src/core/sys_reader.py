#!/usr/bin/env python3
"""
sys_reader.py — stable facade for hardware detection/health/diagnose.
Internal implementation is split into sys_collect.py and sys_health.py.
"""
try:
    from sys_collect import *  # noqa: F401,F403
    from sys_health import *   # noqa: F401,F403
    from sys_collect import _run, _size_to_gib  # noqa: F401
    from sys_health import _cpu_tier, _ram_tier  # noqa: F401
except ImportError:
    from core.sys_collect import *  # noqa: F401,F403
    from core.sys_health import *   # noqa: F401,F403
    from core.sys_collect import _run, _size_to_gib  # noqa: F401
    from core.sys_health import _cpu_tier, _ram_tier  # noqa: F401

if __name__ == "__main__":
    import json
    print(json.dumps(get_all(), indent=2, ensure_ascii=False))  # noqa: F405
