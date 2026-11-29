#!/bin/zsh
# Local live demo: backend on :8000, then EarBridge streams AirPods motion to it.
# Usage: scripts/run_live_local.sh   (open http://127.0.0.1:8000/live/)
cd "$(dirname "$0")/.."
PY=${PY:-/Users/hugobefort/dev/hackathon_alan/.venv/bin}
export INGEST_TOKEN=${INGEST_TOKEN:-localtest}
# Garmin: only if HR_DEVICE_ID (pinned Bluetooth id, from earbridge --hr-scan) is set in .env
HR_DEVICE_ID=${HR_DEVICE_ID:-$(grep -s '^HR_DEVICE_ID=' .env /Users/hugobefort/dev/hackathon_alan/.env | head -1 | cut -d= -f2-)}
[ -n "$NO_GARMIN" ] && HR_DEVICE_ID=""   # NO_GARMIN=1: AirPods only
HR_ARGS=()   # Garmin goes through scripts/garmin_bridge.py (Swift scanner unreliable)
"$PY/uvicorn" backend.main:app --port 8000 &
API=$!
sleep 3
BRIDGE=""
if [ -n "$NATIVE_APP" ]; then
  # The native Cardiaux.app shows the interface and streams the AirPods itself.
  [ -d earbridge/build/Cardiaux.app ] || earbridge/build_app.sh
  open -n --stdout /tmp/cardiaux_app.log --stderr /tmp/cardiaux_app.log earbridge/build/Cardiaux.app \
    --args --url http://127.0.0.1:8000 --token "$INGEST_TOKEN"
  sleep 1
  BRIDGE=$(pgrep -nf Cardiaux.app/Contents/MacOS/Cardiaux)
else
  open -n --stdout /tmp/earbridge.log --stderr /tmp/earbridge.log earbridge/build/EarBridge.app \
    --args --stream --url http://127.0.0.1:8000 --token "$INGEST_TOKEN" "${HR_ARGS[@]}"
  sleep 1
  BRIDGE=$(pgrep -nf EarBridge.app/Contents/MacOS/EarBridge)
fi
GARMIN=""
if [ -n "$HR_DEVICE_ID" ]; then
  "$PY/python" -u scripts/garmin_bridge.py --id "$HR_DEVICE_ID" > /tmp/garmin.log 2>&1 &
  GARMIN=$!
  echo "Garmin bridge pinned to ${HR_DEVICE_ID:0:8} (log /tmp/garmin.log)"
fi
echo "Dashboard: http://127.0.0.1:8000/live/   Bridge log: /tmp/earbridge.log"
trap 'kill $API 2>/dev/null; [ -n "$BRIDGE" ] && kill $BRIDGE 2>/dev/null; [ -n "$GARMIN" ] && kill $GARMIN 2>/dev/null' INT TERM EXIT
wait $API
