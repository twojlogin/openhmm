#!/bin/bash
# Best-effort local setup for self-hosted emulator engines (no CDN at runtime).
# Large binaries are downloaded locally and kept out of git.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
EMU="$ROOT/src/core/static/emulators"
TMP="$ROOT/.cache/emulators"
mkdir -p "$EMU/js-dos" "$EMU/nostalgist/cores" "$EMU/ruffle" "$TMP"

have() { command -v "$1" >/dev/null 2>&1; }
dl() { echo "[dl] $2"; curl -L --fail --retry 3 -o "$1" "$2"; }

echo "OpenHMM emulator setup (local, no CDN)"
echo "Target: $EMU"
echo

# Ruffle (self-hosted)
if [ ! -f "$EMU/ruffle/ruffle.js" ]; then
  echo "== Ruffle =="
  RUFFLE_URL=$(python3 - <<'PY'
import json, urllib.request
u='https://api.github.com/repos/ruffle-rs/ruffle/releases/latest'
req=urllib.request.Request(u, headers={'User-Agent':'openhmm-setup'})
d=json.load(urllib.request.urlopen(req, timeout=30))
for a in d.get('assets',[]):
    n=a.get('name','')
    if 'selfhosted' in n and n.endswith('.zip'):
        print(a['browser_download_url'])
        break
PY
)
  if [ -n "${RUFFLE_URL:-}" ]; then
    dl "$TMP/ruffle.zip" "$RUFFLE_URL"
    rm -rf "$TMP/ruffle_extract" && mkdir -p "$TMP/ruffle_extract"
    unzip -qo "$TMP/ruffle.zip" -d "$TMP/ruffle_extract"
    # Copy ruffle files (js/wasm) into ruffle dir
    find "$TMP/ruffle_extract" -maxdepth 2 -type f \( -name '*.js' -o -name '*.wasm' -o -name '*.map' \) -exec cp -f {} "$EMU/ruffle/" \;
    echo "[ok] Ruffle installed"
  else
    echo "[warn] Could not resolve Ruffle selfhosted release"
  fi
else
  echo "[ok] Ruffle already present"
fi

# js-dos (v8 latest dist) - best effort via jsdelivr npm tarball, stored locally
if [ ! -f "$EMU/js-dos/js-dos.js" ]; then
  echo "== js-dos =="
  JS_DOS_URL=$(python3 - <<'PY'
import json, urllib.request
# Use npm registry metadata for js-dos
u='https://registry.npmjs.org/js-dos/latest'
req=urllib.request.Request(u, headers={'User-Agent':'openhmm-setup'})
d=json.load(urllib.request.urlopen(req, timeout=30))
print(d['dist']['tarball'])
PY
)
  if [ -n "${JS_DOS_URL:-}" ]; then
    dl "$TMP/js-dos.tgz" "$JS_DOS_URL"
    rm -rf "$TMP/js-dos_extract" && mkdir -p "$TMP/js-dos_extract"
    tar -xzf "$TMP/js-dos.tgz" -C "$TMP/js-dos_extract"
    # Copy dist files
    if [ -d "$TMP/js-dos_extract/package/dist" ]; then
      cp -af "$TMP/js-dos_extract/package/dist/." "$EMU/js-dos/"
    else
      find "$TMP/js-dos_extract" -type f \( -name '*.js' -o -name '*.wasm' -o -name '*.css' \) -exec cp -f {} "$EMU/js-dos/" \;
    fi
    echo "[ok] js-dos installed (verify version compatibility with loader)"
  else
    echo "[warn] Could not resolve js-dos package"
  fi
else
  echo "[ok] js-dos already present"
fi

# Nostalgist UMD - best effort from npm
if [ ! -f "$EMU/nostalgist/nostalgist.umd.js" ]; then
  echo "== Nostalgist.js =="
  NOST_URL=$(python3 - <<'PY'
import json, urllib.request
u='https://registry.npmjs.org/nostalgist/latest'
req=urllib.request.Request(u, headers={'User-Agent':'openhmm-setup'})
d=json.load(urllib.request.urlopen(req, timeout=30))
print(d['dist']['tarball'])
PY
)
  if [ -n "${NOST_URL:-}" ]; then
    dl "$TMP/nostalgist.tgz" "$NOST_URL"
    rm -rf "$TMP/nostalgist_extract" && mkdir -p "$TMP/nostalgist_extract"
    tar -xzf "$TMP/nostalgist.tgz" -C "$TMP/nostalgist_extract"
    # Find UMD build
    UMD=$(find "$TMP/nostalgist_extract" -name 'nostalgist.umd*.js' | head -n1)
    if [ -n "$UMD" ]; then
      cp -f "$UMD" "$EMU/nostalgist/nostalgist.umd.js"
    fi
    # Copy any dist assets
    if [ -d "$TMP/nostalgist_extract/package/dist" ]; then
      cp -af "$TMP/nostalgist_extract/package/dist/." "$EMU/nostalgist/" || true
      [ -f "$EMU/nostalgist/nostalgist.umd.js" ] || find "$EMU/nostalgist" -name 'nostalgist.umd*.js' -exec cp -f {} "$EMU/nostalgist/nostalgist.umd.js" \;
    fi
    echo "[ok] Nostalgist installed (cores still required)"
  else
    echo "[warn] Could not resolve Nostalgist package"
  fi
else
  echo "[ok] Nostalgist already present"
fi

echo
echo "== Libretro cores (best-effort download) =="
CORES=(fbneo fceumm snes9x mgba gambatte)
for core in "${CORES[@]}"; do
  JS="$EMU/nostalgist/cores/${core}_libretro.js"
  WASM="$EMU/nostalgist/cores/${core}_libretro.wasm"
  if [ -f "$JS" ] && [ -f "$WASM" ]; then
    echo "[ok] core $core already present"
    continue
  fi
  echo "[try] core $core"
  ok=0
  for base in \
    "https://buildbot.libretro.com/nightly/emscripten/x64/latest" \
    "https://buildbot.libretro.com/stable/emscripten/x64/latest"; do
    url="${base}/${core}_libretro.js.zip"
    if curl -fsSL --retry 2 -o "$TMP/${core}.zip" "$url" 2>/dev/null; then
      rm -rf "$TMP/${core}_extract" && mkdir -p "$TMP/${core}_extract"
      if unzip -qo "$TMP/${core}.zip" -d "$TMP/${core}_extract" 2>/dev/null; then
        find "$TMP/${core}_extract" -name "${core}_libretro.js" -exec cp -f {} "$JS" \;
        find "$TMP/${core}_extract" -name "${core}_libretro.wasm" -exec cp -f {} "$WASM" \;
        if [ -f "$JS" ] && [ -f "$WASM" ]; then ok=1; break; fi
      fi
    fi
  done
  if [ "$ok" = "1" ]; then echo "[ok] core $core installed"; else echo "[warn] core $core not downloaded automatically - place ${core}_libretro.js/.wasm manually"; fi
done
echo
echo "== Doom =="
echo "Put a Doom/Freedoom js-dos bundle as: $ROOT/roms/doom.jsdos (or pick file in UI)."
echo "Bundle is not downloaded automatically; provide your own legally obtained bundle."
echo
echo "Status:"
for p in "$EMU/js-dos/js-dos.js" "$EMU/nostalgist/nostalgist.umd.js" "$EMU/ruffle/ruffle.js"; do
  if [ -f "$p" ]; then echo "[OK]   $p"; else echo "[MISS] $p"; fi
done