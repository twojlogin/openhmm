#!/bin/bash
# stop.sh — stop OpenHMM dashboard started from this repo (safe: only this repo's process).
set -e
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_PY="$ROOT/src/core/app.py"
FOUND=0

kill_pid_if_ours() {
  local p="$1"
  [ -n "$p" ] || return 0
  [ -d "/proc/$p" ] || return 0
  local cmd cwd
  cmd="$(tr '\0' ' ' < "/proc/$p/cmdline" 2>/dev/null || true)"
  cwd="$(readlink -f "/proc/$p/cwd" 2>/dev/null || true)"
  # Match only this repo's dashboard process.
  if printf '%s' "$cmd" | grep -Fq "$APP_PY"; then
    :
  elif printf '%s' "$cmd" | grep -Eq '(^|[ /])app\.py($| )' && [ "$cwd" = "$ROOT/src/core" ]; then
    :
  else
    return 0
  fi
  echo "[*] Stopping OpenHMM dashboard (pid $p)..."
  kill "$p" 2>/dev/null || true
  FOUND=1
}

# By cmdline (most reliable, repo-specific)
for p in $(pgrep -f "app.py" 2>/dev/null || true); do
  kill_pid_if_ours "$p"
done

# Also check default port range holders if they belong to this repo
if command -v ss >/dev/null 2>&1; then
  for port in $(seq 5066 5076); do
    pids="$(ss -ltnp 2>/dev/null | grep -E "[:.]${port}[[:space:]]" | grep -oP 'pid=\K[0-9]+' | sort -u || true)"
    for p in $pids; do kill_pid_if_ours "$p"; done
  done
fi

if [ "$FOUND" -eq 0 ]; then
  echo "[*] No running OpenHMM dashboard found for this repo."
  exit 0
fi

for _ in $(seq 1 20); do
  sleep 0.1
  still=0
  for p in $(pgrep -f "app.py" 2>/dev/null || true); do
    if [ -d "/proc/$p" ]; then
      cmd="$(tr '\0' ' ' < "/proc/$p/cmdline" 2>/dev/null || true)"
      cwd="$(readlink -f "/proc/$p/cwd" 2>/dev/null || true)"
      if printf '%s' "$cmd" | grep -Fq "$APP_PY" || { printf '%s' "$cmd" | grep -Eq '(^|[ /])app\.py($| )' && [ "$cwd" = "$ROOT/src/core" ]; }; then
        still=1; break
      fi
    fi
  done
  [ "$still" -eq 0 ] && break
done

rm -f "$ROOT/.cache/dashboard.pid" 2>/dev/null || true
echo "[+] OpenHMM stopped."
