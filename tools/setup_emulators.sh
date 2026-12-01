#!/bin/bash
# Prints setup instructions for local self-hosted emulator engines.
set -e
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
EMU="$ROOT/src/core/static/emulators"
echo "OpenHMM emulator setup (local, no CDN)"
echo "Target: $EMU"
echo
for p in "$EMU/js-dos/js-dos.js" "$EMU/nostalgist/nostalgist.umd.js" "$EMU/ruffle/ruffle.js"; do
  if [ -f "$p" ]; then echo "[OK]   $p"; else echo "[MISS] $p"; fi
done
echo
echo "Place self-hosted engine files as described in:"
echo "  $EMU/README.md"
