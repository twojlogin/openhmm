#!/bin/bash
# _ensure_env.sh — shared OpenHMM bootstrap. Source this file, do not run it directly.
# Checks for python >=3.10, creates .venv, installs requirements. Idempotent.
set -e
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

need_python() {
  if ! command -v python3 >/dev/null 2>&1; then return 0; fi
  python3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" 2>/dev/null || return 0
  return 1
}

if need_python; then
  echo "[!] python3>=3.10 not found."
  echo "[!] OpenHMM does not install system packages automatically (safety)."
  echo "    Install Python>=3.10 + venv/pip manually, then run again:"
  if command -v apt >/dev/null 2>&1; then
    echo "    sudo apt update && sudo apt install -y python3 python3-pip python3-venv"
  elif command -v dnf >/dev/null 2>&1; then
    echo "    sudo dnf install -y python3 python3-pip"
  elif command -v pacman >/dev/null 2>&1; then
    echo "    sudo pacman -S --needed python python-pip"
  elif command -v zypper >/dev/null 2>&1; then
    echo "    sudo zypper install -y python3 python3-pip python3-venv"
  elif command -v apk >/dev/null 2>&1; then
    echo "    sudo apk add python3 py3-pip py3-venv"
  elif command -v eopkg >/dev/null 2>&1; then
    echo "    sudo eopkg install -y python3 pip"
  elif command -v xbps-install >/dev/null 2>&1; then
    echo "    sudo xbps-install -y python3 python3-pip"
  else
    echo "    Install Python>=3.10, python3-venv and pip using your package manager."
  fi
  exit 1
fi

if [ ! -x "$ROOT/.venv/bin/python" ]; then
  echo "[*] Creating .venv..."
  python3 -m venv "$ROOT/.venv" || { echo "[!] Failed to create venv — install python3-venv and try again"; exit 1; }
fi

if [ -f "$ROOT/requirements.txt" ]; then
  # Install only when flask is missing or requirements are newer than marker
  MARK="$ROOT/.venv/.req_installed"
  if [ ! -f "$MARK" ] || [ "$ROOT/requirements.txt" -nt "$MARK" ] || ! "$ROOT/.venv/bin/python" -c "import flask" 2>/dev/null; then
    echo "[*] Installing dependencies..."
    "$ROOT/.venv/bin/pip" install -q --upgrade pip
    "$ROOT/.venv/bin/pip" install -q -r "$ROOT/requirements.txt"
    touch "$MARK"
  fi
fi

export OPENHMM_ROOT="$ROOT"
export OPENHMM_PY="$ROOT/.venv/bin/python"
