#!/bin/bash
# status.sh — convenience wrapper for ./status
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec "$ROOT/status" "$@"
