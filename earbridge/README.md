# EarBridge (feasibility)
Records 60 s of AirPods Pro 2 motion (CMHeadphoneMotionManager) to `captures/airpods_<ts>.csv`.
- Build: `earbridge/build.sh` (swiftc, no Xcode project). Needs macOS 14+.
- Run: `open -n -W --stdout $(tty) --stderr $(tty) earbridge/build/EarBridge.app`
- Analyze: `pip install -r scripts/requirements.txt`, then `python scripts/analyze_capture.py captures/airpods_*.csv --garmin <bpm>`
- Prove the code first: `python scripts/analyze_capture.py --synthetic --bpm 72 --fs 25`

## Modes
- `--capture` (default): 60 s CSV capture.
- `--stream --url <base url> --token <token>`: live POST to `/ingest/motion` every 0.2 s and `/ingest/status` on connect/disconnect (see docs/LIVE_CONTRACT.md). Run until killed:
  `open -n --stdout FILE --stderr FILE earbridge/build/EarBridge.app --args --stream --url http://127.0.0.1:8000 --token test`
