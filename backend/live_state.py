"""In-memory live AirPods state: ring buffer, connection status, latest HR.

Pure math lives in compute_airpods(); LiveState only holds data under a lock.
"""
import math
import threading
from collections import deque
from typing import Optional

from backend.hr_estimator import HREstimator

WINDOW_S = 60.0          # ring buffer length
RATE_WINDOW_S = 2.0      # rate_hz and no_data window
ACTIVITY_WINDOW_S = 1.0  # RMS window
STILL_THRESHOLD_G = 0.02
MAX_RECENT = 10
MAX_SAMPLES = 12000      # hard cap, safety net
HR_EVERY_S = 0.5         # AirPods heart-rate update cadence (BPM itself every 1 s)


def quat_to_euler_deg(qx: float, qy: float, qz: float, qw: float):
    """Return (pitch, roll, yaw) in degrees (ZYX convention)."""
    n = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
    if n == 0:
        return 0.0, 0.0, 0.0
    qx, qy, qz, qw = qx / n, qy / n, qz / n, qw / n
    roll = math.atan2(2 * (qw * qx + qy * qz), 1 - 2 * (qx * qx + qy * qy))
    s = max(-1.0, min(1.0, 2 * (qw * qy - qz * qx)))
    pitch = math.asin(s)
    yaw = math.atan2(2 * (qw * qz + qx * qy), 1 - 2 * (qy * qy + qz * qz))
    return math.degrees(pitch), math.degrees(roll), math.degrees(yaw)


def make_sample(seq: int, d: dict) -> dict:
    pitch, roll, yaw = quat_to_euler_deg(d["qx"], d["qy"], d["qz"], d["qw"])
    return {
        "seq": seq,
        "t": d["t"],
        "acc_mag": math.sqrt(d["ax"] ** 2 + d["ay"] ** 2 + d["az"] ** 2),
        "pitch_deg": pitch,
        "roll_deg": roll,
        "yaw_deg": yaw,
        # raw channels for the heart-rate estimator
        "ax": d["ax"], "ay": d["ay"], "az": d["az"],
        "rx": d["rx"], "ry": d["ry"], "rz": d["rz"],
    }


def compute_airpods(samples, now: float, status_connected: bool,
                    last_moving_t: Optional[float], since_seq: int = 0) -> dict:
    """Pure snapshot of the "airpods" block.

    Returns the contract dict plus "_moving_t" (new last-moving time, or None)
    which callers strip before sending.
    """
    latest = samples[-1] if samples else None
    age = (now - latest["t"]) if latest else None
    fresh = latest is not None and age <= RATE_WINDOW_S
    connected = bool(status_connected and fresh)

    if not fresh:
        return {
            "connected": connected, "rate_hz": 0.0,
            "last_sample_age_s": round(age, 3) if age is not None else None,
            "pitch_deg": latest["pitch_deg"] if latest else None,
            "roll_deg": latest["roll_deg"] if latest else None,
            "yaw_deg": latest["yaw_deg"] if latest else None,
            "activity_g": 0.0, "still_seconds": 0.0, "state": "no_data",
            "recent": [], "_moving_t": last_moving_t,
        }

    last2 = [s for s in samples if s["t"] > now - RATE_WINDOW_S]
    rate = 0.0
    if len(last2) >= 2 and last2[-1]["t"] > last2[0]["t"]:
        rate = (len(last2) - 1) / (last2[-1]["t"] - last2[0]["t"])

    last1 = [s for s in samples if s["t"] > now - ACTIVITY_WINDOW_S]
    activity = math.sqrt(sum(s["acc_mag"] ** 2 for s in last1) / len(last1)) if last1 else 0.0
    moving = activity >= STILL_THRESHOLD_G
    moving_t = latest["t"] if moving else last_moving_t
    ref = moving_t if moving_t is not None else samples[0]["t"]
    still_seconds = max(0.0, latest["t"] - ref) if not moving else 0.0

    recent = [s for s in samples if s["seq"] > since_seq]
    if len(recent) > MAX_RECENT:
        step = len(recent) / MAX_RECENT
        recent = [recent[int(i * step)] for i in range(MAX_RECENT)]

    return {
        "connected": connected,
        "rate_hz": round(rate, 2),
        "last_sample_age_s": round(age, 3),
        "pitch_deg": round(latest["pitch_deg"], 2),
        "roll_deg": round(latest["roll_deg"], 2),
        "yaw_deg": round(latest["yaw_deg"], 2),
        "activity_g": round(activity, 4),
        "still_seconds": round(still_seconds, 1),
        "state": "moving" if moving else "still",
        "recent": [{"t": s["t"], "acc_mag": round(s["acc_mag"], 4),
                    "pitch_deg": round(s["pitch_deg"], 2)} for s in recent],
        "_moving_t": moving_t,
    }


STREAM_FRESH_S = 1.5     # samples this fresh mean "streaming", whatever the app said
APP_ALIVE_S = 4.0        # no status and no samples for this long means the app is gone
DETECT_STATES = ("no_app", "no_airpods", "not_supported", "not_in_ears", "streaming")
RECENT_STREAM_S = 120.0   # "taken out" if they were streaming in the last 2 minutes
DETECT_MESSAGES = {
    "no_app": "Open the Cardiaux app on your Mac",
    "no_airpods": "Connect your AirPods to this Mac",
    "not_supported": "These headphones have no motion sensor",
    "not_in_ears": "Put your AirPods in",
    "streaming": "AirPods connected",
}


def compute_detect(sample_age: Optional[float], status: Optional[dict], now: float) -> str:
    """Pure detection state (see docs/DETECTION_CONTRACT.md, Server)."""
    if sample_age is not None and sample_age <= STREAM_FRESH_S:
        return "streaming"
    status_age = (now - status["t"]) if status else None
    status_alive = status_age is not None and status_age <= APP_ALIVE_S
    samples_alive = sample_age is not None and sample_age <= APP_ALIVE_S
    if not status_alive and not samples_alive:
        return "no_app"
    if status_alive and status["state"] in DETECT_STATES and status["state"] not in ("no_app", "streaming"):
        return status["state"]
    # app says streaming but no fresh samples, or only samples seen recently
    return "not_in_ears"


GARMIN_FRESH_S = 5.0     # a Bluetooth reading older than this is not live
MANUAL_FRESH_S = 120.0   # a typed-in reading counts for two minutes


def fuse_hr(airpods_hr: dict, ref: Optional[dict], air_state: str) -> dict:
    """One heart rate, from one sensor at a time (never mixed).

    AirPods while they are reading (head still, signal good); the Garmin as soon as the
    AirPods pause (moving, unclear signal); the last AirPods value if no Garmin is live.
    The other sensor's value is reported as "other" so a disagreement stays visible.
    """
    a_live = airpods_hr.get("status") == "ok" and air_state == "still"
    a = airpods_hr.get("bpm")
    g = None
    if ref:
        fresh = GARMIN_FRESH_S if ref["source"] == "garmin-ble" else MANUAL_FRESH_S
        if ref["age_s"] <= fresh:
            g = ref["bpm"]
    if a_live and a is not None:
        return {"bpm": a, "source": "airpods", "other": g, "note": "AirPods, head still"}
    if g is not None:
        why = {"moving": "you are moving", "no_data": "AirPods not connected"}.get(air_state, "AirPods signal unclear")
        return {"bpm": g, "source": "garmin", "other": None, "note": f"Garmin, {why}"}
    if a is not None:
        return {"bpm": a, "source": "airpods", "other": None, "note": "AirPods, last reading (no Garmin)"}
    note = {"moving": "Hold still to read your heartbeat",
            "still": "Reading your heartbeat, stay still about 10 s",
            "no_data": "AirPods not connected"}.get(air_state, "No heart rate yet")
    return {"bpm": None, "source": None, "other": None, "note": note}


class LiveState:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with getattr(self, "_lock", threading.Lock()):
            self._samples: deque = deque(maxlen=MAX_SAMPLES)
            self._seq = 0
            self._status_connected = True
            self._status: Optional[dict] = None
            self._legacy_off = False  # old client said connected=false; new samples clear it
            self._detect_state: Optional[str] = None
            self._detect_since = 0.0
            self._last_moving_t: Optional[float] = None
            self._hr: Optional[dict] = None
            self._hr_est = HREstimator()
            self._hr_est_t = 0.0

    def add_samples(self, batch: list) -> int:
        with self._lock:
            for d in batch:
                self._seq += 1
                self._samples.append(make_sample(self._seq, d))
            self._status_connected = True
            self._legacy_off = False
            if self._samples:
                cutoff = self._samples[-1]["t"] - WINDOW_S
                while self._samples and self._samples[0]["t"] < cutoff:
                    self._samples.popleft()
        return len(batch)

    def set_connected(self, connected: bool) -> None:
        with self._lock:
            self._status_connected = connected

    def set_status(self, state: Optional[str], device_name: Optional[str], rate_hz: float,
                   now: float, connected: Optional[bool] = None) -> None:
        """Store the app's latest status. Old clients pass connected only (state None)."""
        with self._lock:
            if state is None:
                state = "not_in_ears" if connected else "no_airpods"
            if connected is not None:
                self._status_connected = connected
                self._legacy_off = (not connected)
            self._status = {"state": state, "device_name": device_name,
                            "rate_hz": rate_hz, "t": now}

    def set_hr(self, bpm: int, source: str, now: float) -> None:
        with self._lock:
            self._hr = {"bpm": bpm, "source": source, "t": now}

    def current_seq(self) -> int:
        with self._lock:
            return self._seq

    def snapshot(self, now: float, since_seq: int = 0) -> dict:
        with self._lock:
            samples = list(self._samples)
            air = compute_airpods(samples, now, self._status_connected,
                                  self._last_moving_t, since_seq)
            self._last_moving_t = air.pop("_moving_t")
            age = air["last_sample_age_s"]
            dstate = compute_detect(age, self._status, now)
            if self._legacy_off and dstate == "streaming":
                dstate = "no_airpods"  # old clients' explicit disconnect wins until new samples arrive
            if dstate == "streaming":
                self._last_streaming_t = now
            if dstate != self._detect_state:
                self._detect_state = dstate
                self._detect_since = now
            dev = self._status["device_name"] if self._status else None
            if dstate == "streaming" and not (dev and "airpods" in dev.lower()):
                dev = "AirPods"          # the output name can lag a second behind the motion stream
            msg = DETECT_MESSAGES[dstate]
            # AirPods that were streaming a moment ago and are now gone were most likely taken out
            # (in the case they also disconnect from the Mac): say what to do, not "connect".
            if dstate == "no_airpods" and now - getattr(self, "_last_streaming_t", -1e9) <= RECENT_STREAM_S:
                msg = "Put your AirPods back in"
            air["detect"] = {"state": dstate, "device_name": dev, "since": self._detect_since, "message": msg}
            air["connected"] = dstate == "streaming"
            hr = None
            if self._hr:
                hr = {"bpm": self._hr["bpm"], "source": self._hr["source"],
                      "age_s": round(max(0.0, now - self._hr["t"]), 1)}
            if not air["connected"]:
                self._hr_est = HREstimator()
            elif now - self._hr_est_t >= HR_EVERY_S:
                self._hr_est_t = now
                self._hr_est.update(samples, now)
            airpods_hr = self._hr_est.result(now) if air["connected"] else {
                "bpm": None, "status": "no_data", "windows": 0,
                "method": "airpods-motion-experimental", "beats": [], "wave": None}
        fused = fuse_hr(airpods_hr, hr, air["state"])
        return {"server_time": now, "airpods": air, "hr": hr, "airpods_hr": airpods_hr, "fused": fused}


state = LiveState()
