#!/bin/bash
# install.sh — one-command OpenHMM bootstrap.
# Usage:
#   ./install.sh          # create .venv, install deps, clean caches
#   ./install.sh --clean  # also remove .venv and reinstall from scratch
set -e

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

CLEAN=0
for arg in "$@"; do
  case "$arg" in
    --clean) CLEAN=1 ;;
    -h|--help)
      echo "Usage: ./install.sh [--clean]"
      echo "  --clean  remove .venv and caches, then reinstall"
      exit 0
      ;;
    *)
      echo "[!] Unknown argument: $arg"
      echo "Usage: ./install.sh [--clean]"
      exit 1
      ;;
  esac
done

echo "[*] OpenHMM bootstrap"
echo "[*] Root: $ROOT"

# Optional clean rebuild
if [ "$CLEAN" -eq 1 ]; then
  echo "[*] Cleaning .venv and caches..."
  rm -rf "$ROOT/.venv"
fi

# Remove common Python/junk caches (safe, repo-local)
find "$ROOT" \( -path "$ROOT/.git" -o -path "$ROOT/.venv" \) -prune -o \
  -type d \( -name '__pycache__' -o -name '.pytest_cache' -o -name '.mypy_cache' -o -name '.ruff_cache' -o -name '*.egg-info' \) \
  -prune -exec rm -rf {} + 2>/dev/null || true
find "$ROOT" \( -path "$ROOT/.git" -o -path "$ROOT/.venv" \) -prune -o \
  -type f \( -name '*.pyc' -o -name '*.pyo' \) -delete 2>/dev/null || true

# Reuse the shared bootstrap (python check, venv, requirements)
# shellcheck disable=SC1091
source "$ROOT/_ensure_env.sh"

# Make sure entry scripts are executable
chmod +x "$ROOT/status" "$ROOT/status.sh" "$ROOT/start.sh" "$ROOT/stop.sh" "$ROOT/dashboard" "$ROOT/install.sh" "$ROOT/demo.sh" "$ROOT/src/core/cli.py" 2>/dev/null || true

echo ""
echo "[+] OpenHMM is ready."
echo "    Install:   ./install.sh [--clean]"
echo "    CLI:       ./status   (or ./status.sh)"
echo "    Start:     ./start.sh / ./dashboard  (http://127.0.0.1:5066)"
echo "    Stop:      ./stop.sh"
echo "    Health:    ./status --check"
if [ "$CLEAN" -eq 1 ]; then
  echo "    (clean reinstall completed)"
fi
