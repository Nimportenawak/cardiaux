#!/bin/zsh
# Stop the local live demo (backend on 8000, AirPods bridge, Garmin bridge).
pkill -f garmin_bridge.py
pkill -f 'EarBridge.app/Contents/MacOS/EarBridge'
pkill -f 'Cardiaux.app/Contents/MacOS/Cardiaux'
pkill -f 'backend.main:app --port 8000'
sleep 2
echo stopped
