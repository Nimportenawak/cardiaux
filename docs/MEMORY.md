# Project memory (facts agents should not ask again)

Read this with `AGENTS.md`. No secrets here: values live in `.env` (git-ignored) and in Qovery.

## AI gateway
- Base URL: `https://ze800a795-zaa24ca99-gtw.qovery.dev` (OpenAI/Anthropic-style, `/v1/models` answers 200 with the key).
- Env vars: `HACKATHON_AI_BASE_URL`, `HACKATHON_AI_KEY` (app runtime), `HACKATHON_AI_CODING_KEY` (key for coding agents/tools, not used by the app).
- Local values are in `.env` at the repo root. If it is missing, ask the human for the values and recreate it from `.env.example`.
- In Qovery set `HACKATHON_AI_KEY` as a secret.
- Budget on the team key (gateway header x-litellm-key-max-budget): USD 30, about 0.53 spent at 16:35 on 28 Nov. Measured cost: about USD 0.0025 per agent answer (Sonnet) or opening message (Haiku). Check spend with the x-litellm-key-spend response header.
- The app calls Claude through the Anthropic SDK against the gateway, not `boto3`. Default model `claude-sonnet`, `max_tokens=900`, 15 s timeout, one retry.

## Deploy
- Qovery public URL: see `README.md` (Deployment section).
- Dockerfile listens on `$PORT`, health endpoint `/health`.

## Stack (decided)
- Python 3.12 (uv), FastAPI, run with `.venv/bin/uvicorn backend.main:app --port 8000`, tests with `.venv/bin/python -m pytest -q`.

## Challenges to enter (all of them; details in `ai_health_2_context.md` section 4)
- Main track: live demo, prevention impact, safe judgment, product taste. Criteria unpublished.
- Alan Mo: companion that remembers, acts, speaks first. Go deep on "speaks first"; show what it chose not to say and doctor escalation.
- Alan Play: prevention plus a game mechanic, no medical advice, no shaming. Only if it fits.
- Thryve Spot it early: use Thryve data; show the signal, how early it appears, what the person should do next.
- Qovery 01 Live on Qovery: public URL must work at 18:00. Status: deployed, URL in README.
- Qovery 02 Claude in production: live app calls Claude through the gateway; show it in the demo.
- Qovery 03 Ship like a team: every PR gets a preview environment. Needs PR workflow, not direct pushes to main.
- Status of each: update here as they get done.

## AirPods heartbeat (2026-11-28, PR #4, branch airpods/live)
- Mac: Xcode 27.2, macOS 27.3. AirPods Pro 2 stream CMHeadphoneMotionManager at 50 Hz to the Mac (earbridge/, `--stream` or `--capture --seconds N`).
- Heartbeat from AirPods motion: GO when sitting still. Method in backend/hr_estimator.py (gyro-y 5-24 Hz envelope, autocorrelation, PCA cross-check, stillness gate). Replay vs Garmin Venu 2: 88-100% of readings within 5 BPM. User confirmed it looks accurate live.
- NO-GO while talking or walking (5 methods tested, best 36-44%, scripts/motion_hr.py). Dashboard pauses and says "hold still" instead of guessing.
- Dashboard /live/ shows "this beat" (60 / interval, jitters about +-10 bpm) and "average, last 10 s" separately, plus an ECG-style animation timed to real beats (labelled not an ECG) and per-beat head acceleration in mg.
- Run locally: scripts/run_live_local.sh (backend :8000 + bridge, INGEST_TOKEN=localtest). Production needs INGEST_TOKEN set in Qovery; the bridge runs on the presenter's Mac.

## Rules reminders
- Never commit `.env` or keys. Keep `.env.example` names current.
- Deployed walking skeleton first; only demo-path features.
