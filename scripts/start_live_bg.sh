#!/bin/zsh
# Start the local demo in the background (survives closing terminals). Log: /tmp/cardiaux_demo.log
# Stop with scripts/stop_live_local.sh
cd "$(dirname "$0")/.."
set -a; [ -f /Users/hugobefort/dev/hackathon_alan/.env ] && . /Users/hugobefort/dev/hackathon_alan/.env; set +a
export NATIVE_APP=${NATIVE_APP:-1} NO_GARMIN=${NO_GARMIN:-1} INGEST_TOKEN=${INGEST_TOKEN_LOCAL:-localtest}
nohup scripts/run_live_local.sh > /tmp/cardiaux_demo.log 2>&1 &
disown
echo "started (log /tmp/cardiaux_demo.log)"
