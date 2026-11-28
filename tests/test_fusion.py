from backend.live_state import fuse_hr

OK = {"bpm": 64, "status": "ok"}
PAUSED = {"bpm": None, "status": "hold_still"}


def g(bpm, age=1.0, source="garmin-ble"):
    return {"bpm": bpm, "source": source, "age_s": age}


def test_agree_averages_both():
    f = fuse_hr(OK, g(66), "still")
    assert f["source"] == "both" and f["agreement"] == "agree" and f["bpm"] == 65


def test_disagree_prefers_garmin_and_reports():
    f = fuse_hr(OK, g(80), "still")
    assert f["source"] == "garmin" and f["agreement"] == "disagree" and f["bpm"] == 80 and f["diff"] == -16


def test_moving_falls_back_to_garmin():
    f = fuse_hr(PAUSED, g(82), "moving")
    assert f["bpm"] == 82 and f["source"] == "garmin" and "moving" in f["note"]


def test_stale_garmin_falls_back_to_airpods():
    f = fuse_hr(OK, g(70, age=30), "still")
    assert f["bpm"] == 64 and f["source"] == "airpods"


def test_manual_entry_stays_valid_longer():
    assert fuse_hr(OK, g(65, age=60, source="manual"), "still")["source"] == "both"


def test_nothing_available():
    assert fuse_hr(PAUSED, None, "moving")["bpm"] is None
