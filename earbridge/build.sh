#!/bin/zsh
# Build EarBridge.app with swiftc (no Xcode project needed). Run: earbridge/build.sh
set -e
cd "$(dirname "$0")"
ROOT="$(cd .. && pwd)"
APP=build/EarBridge.app
rm -rf build && mkdir -p $APP/Contents/MacOS
swiftc -O main.swift hr_ble.swift -o $APP/Contents/MacOS/EarBridge -framework CoreMotion -framework CoreBluetooth
sed "s#__CAPTURE_DIR__#$ROOT/captures#" Info.plist > $APP/Contents/Info.plist
codesign --force --sign - --identifier com.cardiaux.earbridge $APP
echo "Built $APP"
echo "Run: open -n -W --stdout \$(tty) --stderr \$(tty) $PWD/$APP"
