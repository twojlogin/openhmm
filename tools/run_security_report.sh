#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="/tmp/opencode"
OUT="$OUT_DIR/openhmm-security-report.json"

# Avoid symlink/ownership tricks in shared /tmp.
mkdir -p "$OUT_DIR"
chmod 700 "$OUT_DIR" 2>/dev/null || true
if [ ! -d "$OUT_DIR" ] || [ -L "$OUT_DIR" ]; then
  echo "Refusing unsafe OUT_DIR: $OUT_DIR" >&2
  exit 1
fi
if [ "$(id -u)" -ne 0 ] && [ "$(stat -c %u "$OUT_DIR")" != "$(id -u)" ]; then
  echo "Refusing OUT_DIR not owned by current user: $OUT_DIR" >&2
  exit 1
fi
if [ -e "$OUT" ] && [ -L "$OUT" ]; then
  echo "Refusing symlinked output file: $OUT" >&2
  exit 1
fi

umask 077
cd "$ROOT"
TMP_OUT="$(mktemp "$OUT_DIR/openhmm-security-report.XXXXXX.json")"
cleanup() { rm -f "$TMP_OUT"; }
trap cleanup EXIT

PYTHONPATH=src "${OPENHMM_PY:-$ROOT/.venv/bin/python}" - <<'PY' > "$TMP_OUT"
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

mv -f "$TMP_OUT" "$OUT"
chmod 600 "$OUT" 2>/dev/null || true
trap - EXIT
echo "Saved: $OUT"
echo "Load this file in OpenHMM -> Security -> Load report file."
