#!/bin/zsh
# Build Cardiaux.app: the native macOS app (interface + AirPods sensor in one).
# Run: open earbridge/build/Cardiaux.app            (local server on :8000)
#      open earbridge/build/Cardiaux.app --args --url https://<public> --token <INGEST_TOKEN>
set -e
cd "$(dirname "$0")"
APP=build/Cardiaux.app
rm -rf $APP && mkdir -p $APP/Contents/MacOS
swiftc -O CardiauxApp.swift -o $APP/Contents/MacOS/Cardiaux -framework AppKit -framework WebKit -framework CoreMotion
cat > $APP/Contents/Info.plist <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>com.cardiaux.app</string>
<key>CFBundleName</key><string>Cardiaux</string>
<key>CFBundleDisplayName</key><string>Cardiaux</string>
<key>CFBundleExecutable</key><string>Cardiaux</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleVersion</key><string>1</string>
<key>CFBundleShortVersionString</key><string>1.0</string>
<key>LSMinimumSystemVersion</key><string>14.0</string>
<key>NSHighResolutionCapable</key><true/>
<key>NSMotionUsageDescription</key><string>Cardiaux reads your AirPods motion sensor to measure your heartbeat.</string>
<key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
</dict></plist>
PLIST
codesign --force --sign - --identifier com.cardiaux.app $APP
echo "Built $APP"
