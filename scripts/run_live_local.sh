#!/bin/zsh
# Local live demo: backend on :8000, then EarBridge streams AirPods motion to it.
# Usage: scripts/run_live_local.sh   (open http://127.0.0.1:8000/live/)
cd "$(dirname "$0")/.."
PY=${PY:-/Users/hugobefort/dev/hackathon_alan/.venv/bin}
export INGEST_TOKEN=${INGEST_TOKEN:-localtest}
"$PY/uvicorn" backend.main:app --port 8000 &
API=$!
sleep 3
open -n --stdout /tmp/earbridge.log --stderr /tmp/earbridge.log earbridge/build/EarBridge.app \
  --args --stream --garmin --url http://127.0.0.1:8000 --token "$INGEST_TOKEN"
sleep 1
BRIDGE=$(pgrep -nf EarBridge.app/Contents/MacOS/EarBridge)
echo "Dashboard: http://127.0.0.1:8000/live/   Bridge log: /tmp/earbridge.log"
trap 'kill $API 2>/dev/null; [ -n "$BRIDGE" ] && kill $BRIDGE 2>/dev/null' INT TERM EXIT
wait $API
