#!/bin/bash
set -e
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="/tmp/opencode"
OUT="$OUT_DIR/openhmm-security-report.json"
mkdir -p "$OUT_DIR"
cd "$ROOT"
PYTHONPATH=src "${OPENHMM_PY:-$ROOT/.venv/bin/python}" - <<'PY' > "$OUT"
import json, os, sys
sys.path.insert(0, 'src/core')
try:
    import sec_bridge
except Exception as e:
    print(json.dumps({"error": {"ok": False, "output": str(e)}}))
    raise SystemExit(0)
res = {}
for name in sec_bridge.READONLY_SCRIPTS:
    res[name] = sec_bridge.run_check(name, timeout=60)
print(json.dumps(res, ensure_ascii=False, indent=2))
PY
echo "Saved: $OUT"
echo "Load this file in OpenHMM -> Security -> Load report file."
