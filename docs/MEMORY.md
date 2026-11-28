# Project memory (facts agents should not ask again)

Read this with `AGENTS.md`. No secrets here: values live in `.env` (git-ignored) and in Qovery.

## AI gateway
- Base URL: `https://ze800a795-zaa24ca99-gtw.qovery.dev` (OpenAI/Anthropic-style, `/v1/models` answers 200 with the key).
- Env vars: `HACKATHON_AI_BASE_URL`, `HACKATHON_AI_KEY` (app runtime), `HACKATHON_AI_CODING_KEY` (key for coding agents/tools, not used by the app).
- Local values are in `.env` at the repo root. If it is missing, ask the human for the values and recreate it from `.env.example`.
- In Qovery set `HACKATHON_AI_KEY` as a secret.
- The app calls Claude through the Anthropic SDK against the gateway, not `boto3`. Default model `claude-sonnet`, `max_tokens=500`, 15 s timeout, one retry.

## Deploy
- Qovery public URL: see `README.md` (Deployment section).
- Dockerfile listens on `$PORT`, health endpoint `/health`.

## Stack (decided)
- Python 3.12 (uv), FastAPI, run with `.venv/bin/uvicorn backend.main:app --port 8000`, tests with `.venv/bin/python -m pytest -q`.

## Rules reminders
- Never commit `.env` or keys. Keep `.env.example` names current.
- Deployed walking skeleton first; only demo-path features.
