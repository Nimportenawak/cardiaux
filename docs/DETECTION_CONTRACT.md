# AirPods detection contract (perfect detection)

Owner: coordinator. Workers must not edit this file.
Goal: the app always knows, within about 1 second and without false states, which of these is true,
and says it in plain words:

| state | meaning | how it is known |
|---|---|---|
| `no_app` | the native app (sensor source) is not running | the server got no heartbeat from the app for 4 s |
| `no_airpods` | app running, no AirPods connected to this Mac as audio output | CoreAudio default output device is not AirPods, and no motion |
| `not_supported` | the connected headphones have no motion sensor | AirPods connected but `isDeviceMotionAvailable` false or no motion for 6 s while connected |
| `not_in_ears` | AirPods connected but motion paused (in case, on the table, out of ears) | output device is AirPods, motion manager says inactive or no samples for 2 s |
| `streaming` | samples flowing (normally 25-50 Hz) | samples in the last 1.5 s |

`streaming` is refined by the existing movement state (`still` / `moving`).

## Native app (worker: native) — earbridge/CardiauxApp.swift (+ build_app.sh only if needed)
- Every 1 s POST `/ingest/status` with Bearer token, body:
  `{"device":"airpods-pro-2","app":"cardiaux-mac","state":<state above except no_app>,"device_name":str|null,"rate_hz":int,"motion_active":bool}`.
- Detect the output device with CoreAudio (kAudioHardwarePropertyDefaultOutputDevice + device name; AirPods if the name contains "AirPods").
  Also react to CMHeadphoneMotionManager connect/disconnect delegate callbacks immediately (send status at once).
- Watchdog: if connected as AirPods but no samples for 3 s, stop and restart device-motion updates (max once every 5 s); log it.
- Window subtitle shows the plain-words state ("AirPods Pro connected · 50 Hz", "Put your AirPods in", "Connect your AirPods to this Mac").
- Keep streaming samples exactly as now (/ingest/motion every 0.2 s).

## Server (worker: server) — backend/live_state.py, backend/routes/live.py, tests/test_detection.py
- `/ingest/status` accepts the new body (old body `{"device","connected"}` still accepted). Store state, device_name, rate, and time received.
- Snapshot `airpods` gains `"detect": {"state": one of the 5, "device_name": str|null, "since": unix, "message": plain words}`.
  Server rules: `no_app` if no status and no samples for 4 s; `streaming` whenever samples are fresh (<= 1.5 s), whatever the app said;
  otherwise the app's last state. `connected` stays true only for `streaming`.
- Messages: no_app "Open the Cardiaux app on your Mac"; no_airpods "Connect your AirPods to this Mac"; not_supported "These headphones have no motion sensor";
  not_in_ears "Put your AirPods in"; streaming "AirPods connected".
- Tests for every state and transition, including old clients.

## UI (worker: ui) — app_ui/app.js, app_ui/app.css, app_ui/index.html, live_ui/*.js|css|html
- Use `airpods.detect` everywhere instead of guessing: the live pill (dot colour + message, e.g. "AirPods connected · 64 bpm"),
  the AirPods check-up (waiting screen shows the exact message and a small illustration-free icon; countdown starts only on `streaming`,
  pauses with the message on any other state, resumes automatically), and the /live badge.
- Debounce: a state must hold 700 ms before the UI shows it (no flicker), except `streaming` which shows at once.
- Bump asset versions (?v=70).
