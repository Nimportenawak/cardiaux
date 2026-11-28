# Live AirPods contract (shared by bridge, backend, dashboard)

Owner: coordinator. Workers must not edit this file; ask the coordinator to change it.

## Facts
- AirPods Pro 2 on this Mac stream `CMHeadphoneMotionManager` at 50 Hz (verified). Heartbeat from this motion is a NO-GO (see docs/MEMORY.md); heart rate comes from a typed Garmin value (or BLE later).
- Python: use `/Users/hugobefort/dev/hackathon_alan/.venv/bin/python` (has fastapi, numpy, scipy, pytest). Swift: `swiftc`, macOS 27, Xcode 27.2.
- Local backend: `.venv/bin/uvicorn backend.main:app --port 8000` from the worktree root.

## 1. POST /ingest/motion (bridge -> backend)
- Header `Authorization: Bearer <INGEST_TOKEN>`; env var `INGEST_TOKEN`. Missing env var on the server = endpoint returns 503. Wrong/missing token = 401.
- Body (JSON), at most 500 samples per batch:
```json
{"device": "airpods-pro-2", "samples": [
  {"t": 1764331928.123, "ax": 0.0, "ay": 0.0, "az": 0.0,
   "rx": 0.0, "ry": 0.0, "rz": 0.0,
   "qx": 0.0, "qy": 0.0, "qz": 0.0, "qw": 1.0}
]}
```
  `t` = Unix seconds (float). `a*` = userAcceleration in g. `r*` = rotationRate in rad/s. `q*` = attitude quaternion.
- 200 response: `{"accepted": <n>}`. More than 500 samples or bad shape = 422.
- Bridge sends a batch every ~0.2 s (about 10 samples).

## 2. POST /ingest/status (bridge -> backend)
- Same token. Body `{"device": "airpods-pro-2", "connected": true|false}`. Bridge sends it on AirPods connect/disconnect. 200 `{"ok": true}`.

## 3. POST /live/hr (dashboard -> backend)
- No token (browser cannot hold secrets). Body `{"bpm": 30..220 int, "source": "manual" | "garmin-ble"}`. Out of range = 422. 200 `{"ok": true}`.

## 4. GET /live/stream (backend -> dashboard), Server-Sent Events
- `Content-Type: text/event-stream`. Every 200 ms one event:
```
event: live
data: {"server_time": 1764331928.3,
       "airpods": {"connected": true, "rate_hz": 50.0, "last_sample_age_s": 0.1,
                   "pitch_deg": -3.2, "roll_deg": 1.0, "yaw_deg": 12.5,
                   "activity_g": 0.004, "still_seconds": 42.0,
                   "state": "still" | "moving" | "no_data",
                   "recent": [{"t": 1764331928.1, "acc_mag": 0.003, "pitch_deg": -3.2}]},
       "hr": {"bpm": 65, "source": "manual", "age_s": 12.0} | null}
```
- `connected` is false if no sample for 2 s (state `no_data`), or after a `connected:false` status.
- `activity_g` = RMS of userAcceleration magnitude over the last 1 s. `state` = `still` if activity_g < 0.02 g, else `moving`. `still_seconds` = time since last `moving`.
- `recent` = samples received since the previous event, downsampled to at most 10 points.
- pitch/roll/yaw in degrees from the quaternion.

## 5. GET /live (dashboard page)
- Static files served from repo folder `live_ui/` (index.html, live.js, live.css) at `/live/` (html=True). Uses only relative URLs `/live/stream` and `/live/hr`.
