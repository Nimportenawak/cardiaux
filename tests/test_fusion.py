from backend.live_state import fuse_hr

OK = {"bpm": 64, "status": "ok"}
HOLD = {"bpm": 64, "status": "ok_holding"}
PAUSED = {"bpm": None, "status": "hold_still"}


def g(bpm, age=1.0, source="garmin-ble"):
    return {"bpm": bpm, "source": source, "age_s": age}


def test_airpods_when_still_and_reading_never_mixed():
    f = fuse_hr(OK, g(80), "still")
    assert f["bpm"] == 64 and f["source"] == "airpods" and f["other"] == 80


def test_garmin_when_moving():
    f = fuse_hr(PAUSED, g(82), "moving")
    assert f["bpm"] == 82 and f["source"] == "garmin" and "moving" in f["note"]


def test_garmin_when_airpods_holding_or_moving_with_old_value():
    assert fuse_hr(HOLD, g(75), "still")["source"] == "garmin"
    assert fuse_hr(OK, g(75), "moving")["source"] == "garmin"


def test_last_airpods_value_when_no_garmin():
    f = fuse_hr(HOLD, None, "moving")
    assert f["bpm"] == 64 and f["source"] == "airpods"


def test_stale_garmin_ignored():
    assert fuse_hr(PAUSED, g(70, age=30), "moving")["bpm"] is None
