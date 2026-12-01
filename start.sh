#!/bin/bash
# start.sh — backward-compatible wrapper, delegates to ./dashboard
ROOT="$(cd "$(dirname "$0")" && pwd)"
exec "$ROOT/dashboard" "$@"
