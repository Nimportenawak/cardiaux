# cardiaux (EarPulse)

Wellness companion for AI Health Hack #2: spots persistent changes in wearable history and explains
the evidence with Claude. It is an experimental prototype and does not diagnose.

## Run locally

Tested on macOS with Python 3.12 (via `uv`).

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python -m pytest -q
.venv/bin/uvicorn backend.main:app --port 8000
curl 127.0.0.1:8000/health
curl -X POST 127.0.0.1:8000/insights/generate \
  -H 'content-type: application/json' -d @demo_fixtures/evidence_fixture.json
```

Without gateway variables, `/insights/generate` returns a deterministic report labelled
`report_source: "template"`. With them set it calls Claude and returns `report_source: "claude"`.

## Configuration

Copy `.env.example` to `.env` (never commit it). Variable names:

| Name | Purpose |
|---|---|
| `HACKATHON_AI_BASE_URL` | Gateway base URL from the Qovery team space |
| `HACKATHON_AI_KEY` | Team key. Set as a **secret** in Qovery |
| `HACKATHON_AI_MODEL` | Defaults to `claude-sonnet` |
| `ENABLE_CLOUD_AI` | `true` to call the gateway |

Claude is called through the Anthropic SDK against the hackathon gateway, not through `boto3`.
Calls use `max_tokens=900`, a 15 s timeout and one retry, once per request.

## Deployment (Qovery on AWS)

Built from the `Dockerfile`; the app listens on `$PORT` and exposes `/health`.

- Public URL: https://http-zce33bc63-z513d365a-gtw.z3bfa4a28.rustrocks.me (Qovery project `team-cardiaux`, environment `production`, service `cardiaux-api`, auto-deploys from `main`)
- PR preview URL: _not created yet_

## Data rules

The Thryve dataset is licensed for this hackathon only. Never commit it, derived files, captures,
models or secrets. `.gitignore` and `.dockerignore` already exclude them.

## Demo (Cardiaux)

- Public URL: https://http-zce33bc63-z513d365a-gtw.z3bfa4a28.rustrocks.me/app/ (simulated person; the Thryve data is never deployed).
- Product: `/app/` (onboarding once per tab, then one conversation). Demo threads with good and bad scenarios: `/app/?demo=1`. Replay onboarding: `/app/?onboarding=1`.
- Live AirPods dashboard: `/live/`. Proof that answers are Claude via the Qovery AI gateway, and credits left: `/ai/status` (or the ... menu, "Claude via Qovery").
- Local demo with real Thryve data for U0117: unzip only `daily/U0117.csv`, `epoch/U0117.csv` and `users.csv` into `data/hackathon_thryve_wearable_data_1k/` (git-ignored, licence: hackathon use only), then `scripts/run_live_local.sh` (`NO_GARMIN=1` for AirPods only). Stop with `scripts/stop_live_local.sh`.
- Tests: `.venv/bin/python -m pytest -q` (82 tests, including 9 end-to-end scenarios).
