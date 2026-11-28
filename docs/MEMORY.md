# Project memory (facts agents should not ask again)

Read this with `AGENTS.md`. No secrets here: values live in `.env` (git-ignored) and in Qovery.

## AI gateway
- Base URL: `https://ze800a795-zaa24ca99-gtw.qovery.dev` (OpenAI/Anthropic-style, `/v1/models` answers 200 with the key).
- Env vars: `HACKATHON_AI_BASE_URL`, `HACKATHON_AI_KEY` (app runtime), `HACKATHON_AI_CODING_KEY` (key for coding agents/tools, not used by the app).
- Local values are in `.env` at the repo root. If it is missing, ask the human for the values and recreate it from `.env.example`.
- In Qovery set `HACKATHON_AI_KEY` as a secret.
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

## AirPods feasibility (2026-11-28, branch feature/airpods-feasibility)
- Mac: Xcode 27.2, macOS 27.3. AirPods Pro 2 stream CMHeadphoneMotionManager at 50 Hz to the Mac (earbridge/).
- Heartbeat from AirPods motion: NO-GO. Three 60 s seated captures; Garmin Venu 2 read 63-67 BPM; estimates ranged 42-150 BPM, best channel (ry) only briefly near 65-73. Not demo-reliable.
- Decision: live signal = AirPods head motion/stillness (reliable) + Garmin heart rate as the physiological signal.

## Rules reminders
- Never commit `.env` or keys. Keep `.env.example` names current.
- Deployed walking skeleton first; only demo-path features.
