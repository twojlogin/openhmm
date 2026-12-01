#!/bin/bash
# demo.sh — universal demo.gif recorder (X11 + ffmpeg).
# Can be used with any app: dashboard, terminal, browser.
#
# Usage:
#   ./demo.sh                                   # default: start ./dashboard and record it
#   ./demo.sh -u http://127.0.0.1:8000 -t 15    # record an existing URL for 15 s
#   ./demo.sh -c "./my_app" -u http://localhost:3000 -o app.gif -t 30
#   ./demo.sh -t 10 -o desktop.gif              # record desktop for 10 s, no app
#
# Flags: -u URL (open in browser)  -c CMD (start in background before recording)
#        -t SEC (default 20)  -o FILE (default demo.gif)  -g GEOM (default full screen)
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"
URL=""; CMD=""; TIME=20; OUT="$ROOT/demo.gif"; GEOM=""

while getopts "u:c:t:o:g:h" f; do
  case "$f" in
    u) URL="$OPTARG" ;;
    c) CMD="$OPTARG" ;;
    t) TIME="$OPTARG" ;;
    o) OUT="$OPTARG" ;;
    g) GEOM="$OPTARG" ;;
    h) sed -n '2,13p' "$0"; exit 0 ;;
  esac
done

command -v ffmpeg >/dev/null || { echo "[!] ffmpeg not found: sudo apt install ffmpeg"; exit 1; }
[ -n "$DISPLAY" ] || { echo "[!] This recorder works on X11."; exit 1; }

APP_PID=""
cleanup() { [ -n "$APP_PID" ] && kill "$APP_PID" 2>/dev/null || true; }
trap cleanup EXIT

# 1) Default mode: start ./dashboard from this repo
if [ -z "$CMD" ] && [ -z "$URL" ] && [ -x "$ROOT/dashboard" ]; then
  "$ROOT/dashboard" &>/tmp/ohdemo.log &
  APP_PID=$!
  sleep 4
  URL="$(grep -oE 'http://127.0.0.1:[0-9]+' /tmp/ohdemo.log | head -1)"
  [ -n "$URL" ] || { echo "[!] Dashboard did not start, see /tmp/ohdemo.log"; exit 1; }
fi

# 2) Custom command in background
if [ -n "$CMD" ]; then
  echo "[*] Starting: $CMD"
  bash -c "$CMD" &>/tmp/demo-app.log &
  APP_PID=$!
  sleep 3
fi

# 3) Open URL in browser
if [ -n "$URL" ]; then
  echo "[*] Opening: $URL"
  (xdg-open "$URL" 2>/dev/null || firefox "$URL" 2>/dev/null || google-chrome "$URL" 2>/dev/null) &
fi

echo "[*] You have 5 s to arrange the window..."
sleep 5

[ -z "$GEOM" ] && GEOM="$(xdpyinfo 2>/dev/null | grep dimensions | awk '{print $2}' || echo 1366x768)"
echo "[*] RECORDING $TIME s ($GEOM) — go!"
ffmpeg -y -f x11grab -s "$GEOM" -i "$DISPLAY" -r 10 -t "$TIME" /tmp/demo-cap.mp4 2>/dev/null

echo "[*] Converting to GIF..."
ffmpeg -y -i /tmp/demo-cap.mp4 -vf "fps=8,scale=800:-1:flags=lanczos,split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse" "$OUT" 2>/dev/null
rm -f /tmp/demo-cap.mp4
echo "[+] Done: $OUT ($(du -h "$OUT" | cut -f1)) — preview: xdg-open $OUT"
