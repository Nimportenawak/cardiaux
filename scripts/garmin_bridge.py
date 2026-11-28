"""Forward ONE pinned Garmin's Bluetooth heart-rate broadcast to the backend (/live/hr).

Usage:
  python scripts/garmin_bridge.py --scan                 # list heart-rate broadcasters with ids
  python scripts/garmin_bridge.py --id <uuid> [--url http://127.0.0.1:8000]
The id comes from --scan (it is this Mac's id for the watch). Only that exact device is used.
Needs: pip install bleak httpx. Prints every reading with signal strength so you can verify it.
"""
import argparse
import asyncio
import os
import time

import httpx
from bleak import BleakClient, BleakScanner

HR_SERVICE = "0000180d-0000-1000-8000-00805f9b34fb"
HR_MEASUREMENT = "00002a37-0000-1000-8000-00805f9b34fb"


def parse_bpm(data: bytearray) -> int:
    return data[1] if not (data[0] & 0x01) else data[1] | (data[2] << 8)


async def scan() -> None:
    found = await BleakScanner.discover(timeout=12, return_adv=True)
    rows = [(a.rssi, d.name or a.local_name or "-", d.address) for d, a in found.values()
            if HR_SERVICE in [u.lower() for u in a.service_uuids]]
    if not rows:
        print("No heart-rate broadcasters found. Is Broadcast Heart Rate on?")
    for rssi, name, addr in sorted(rows, reverse=True):
        print(f"RSSI {rssi:4d}  {name:24s} id={addr}")


async def run(dev_id: str, url: str) -> None:
    http = httpx.AsyncClient(timeout=3)
    last_post = 0.0
    while True:
        dev = await BleakScanner.find_device_by_address(dev_id, timeout=15)
        if dev is None:
            print(f"[garmin] {dev_id[:8]} not found, is it broadcasting? retrying")
            continue
        print(f"[garmin] connecting to {dev.name} id={dev_id[:8]}")
        disconnected = asyncio.Event()

        def on_hr(_, data):
            nonlocal last_post
            bpm = parse_bpm(data)
            now = time.time()
            if now - last_post < 1 or not 30 <= bpm <= 220:
                return
            last_post = now
            print(f"[garmin {dev_id[:8]}] {bpm} bpm")
            asyncio.ensure_future(http.post(f"{url}/live/hr", json={"bpm": bpm, "source": "garmin-ble"}))

        try:
            async with BleakClient(dev, disconnected_callback=lambda _: disconnected.set()) as c:
                await c.start_notify(HR_MEASUREMENT, on_hr)
                print("[garmin] connected, streaming")
                await disconnected.wait()
                print("[garmin] disconnected (broadcast off or out of range)")
        except Exception as e:  # connection drops are normal; retry
            print(f"[garmin] connection error: {type(e).__name__}, retrying")
        await asyncio.sleep(2)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan", action="store_true")
    ap.add_argument("--id", default=os.environ.get("HR_DEVICE_ID"))
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    a = ap.parse_args()
    if a.scan:
        asyncio.run(scan())
    elif not a.id:
        raise SystemExit("Give --id <uuid> (from --scan) or set HR_DEVICE_ID.")
    else:
        asyncio.run(run(a.id, a.url.rstrip("/")))


if __name__ == "__main__":
    main()
