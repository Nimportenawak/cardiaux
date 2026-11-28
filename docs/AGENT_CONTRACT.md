# Heart companion agent app: shared contract

Owner: coordinator. Workers must not edit this file; ask the coordinator.
Product: a warm chat companion ("Your heart, heard.") that watches the person's heart rate
(live AirPods/Garmin + 30-day history), speaks first only when the person's own history
suggests it, gives everyday wellness advice, and suggests a doctor appointment when
something is off. Wellness prototype: NEVER diagnose, never name a disease as the cause,
never give medication advice. Design: docs/app_design.png ("Warm Analog").

## Facts
- Python: /Users/hugobefort/dev/hackathon_alan/.venv/bin/python (fastapi, numpy, scipy, anthropic, pytest).
- Claude via the hackathon gateway with the Anthropic SDK, see backend/claude_client.py and
  backend/config.py (Settings: ai_base_url, ai_key, ai_model, cloud_ai_configured). Model names
  on the gateway: `claude-sonnet`, `claude-haiku`. Budget is small: max_tokens <= 600 per call,
  at most 3 model calls per user message, timeout 20 s, never loop.
- Live heart data already exists: `backend.live_state.state.snapshot(time.time())` returns
  `{"airpods": {...,"state": "still"|"moving"|"no_data"}, "airpods_hr": {...}, "hr": {...}|None,
  "fused": {"bpm": int|None, "source": "airpods"|"garmin"|None, "note": str}}`.

## 1. backend/history.py (worker: history)
```python
def load_history(person_id: str = "demo") -> dict
# {"person_id","name","source":"simulated","days":[{"date":"YYYY-MM-DD","resting_hr":int,
#   "sleep_h":float,"steps":int,"hrv_ms":int|None}, ... 30 days, oldest first]}
def assess(history: dict, today_resting_hr: int | None = None) -> dict
# {"baseline_hr": float, "usual_range": [lo, hi], "recent": [last 3 resting_hr],
#  "days_above": int (of last 3), "trend": "above"|"normal"|"below",
#  "should_speak": bool, "severity": "none"|"watch"|"see_doctor"|"urgent",
#  "headline": str, "detail": str, "why_now": str, "stayed_quiet_on": [str, ...]}
```
Rules (deterministic, run BEFORE any model): usual range = median of the first 27 days
+/- max(5, 1.5 * MAD*1.4826). above = resting_hr > hi. should_speak when >= 2 of last 3 days
above. severity: watch if 2 of 3 above; see_doctor if 3 of 3 above AND mean excess >= 10 bpm,
or above for >= 5 consecutive days; urgent only if today_resting_hr >= 120 at rest or
<= 40. `stayed_quiet_on` lists signals checked and deliberately NOT raised (e.g. one-off spike,
low sleep single night) with a short reason. headline example:
"Your resting heart rate is above your usual range"; detail: "2 of the last 3 days · signal quality good".
Demo data: demo_fixtures/history_demo.json (authored, labelled simulated): 27 calm days around
60-63 bpm, then the last 3 days 71, 74, 70 (2-3 above) so should_speak is true and severity "watch".

## 2. Agent endpoints (worker: agent) in backend/agent.py + backend/routes/agent.py
- `GET /agent/nudge` -> `{"speak": bool, "message": str|null, "card": AssessCard|null}`.
  Uses assess(); if should_speak, Claude (claude-haiku) writes a 1-2 sentence warm opening
  that ends with an offer of the 60-second check-up. Template fallback if Claude is off.
- `POST /agent/chat` body `{"messages":[{"role":"user"|"assistant","content":str}], "checkup": CheckupResult|null}`
  (max 20 messages, each <= 2000 chars) -> `{"reply": str, "cards": [Card...], "source": "claude"|"template"}`.
  Claude (claude-sonnet) gets a system prompt with the safety rules, the assess() result, the
  live snapshot (fused bpm and its source), and the check-up result. Tools (Anthropic tool use, max 2 tool rounds):
  - `get_heart_summary()` -> assess() + last 7 days + live fused bpm.
  - `suggest_appointment(reason: str, urgency: "routine"|"soon"|"urgent")` -> returns an
    appointment Card. Only allowed when severity is "see_doctor" or "urgent", or the person
    reports symptoms such as chest pain, fainting, breathlessness (then urgency "urgent" and the reply
    tells them to call emergency services 15/112 now, not to wait for an appointment).
- Card types (JSON):
  - `{"type":"insight","title":str,"detail":str,"why_now":str,"severity":str}`
  - `{"type":"appointment","title":"Talk to a doctor","reason":str,"urgency":str,"slots":[str,str,str],"note":"Demo: no real booking"}`
    (slots = next 3 half-hour times today/tomorrow, generated server-side)
  - `{"type":"advice","title":str,"items":[str,...]}` (sleep, hydration, caffeine, recovery; never medication)
  - `{"type":"quiet","title":"What I chose not to say","items":[str,...]}`
- `POST /agent/book` body `{"slot": str, "reason": str}` -> `{"ok": true, "confirmation": "DEMO-XXXX", "note": "Demo only, no real appointment"}`.

CheckupResult (from the 60-second check-up in the app): `{"bpm": int, "source": "airpods"|"garmin", "seconds": int, "samples": int}`.

## 3. App UI (worker: app) in folder app_ui/ (index.html, app.js, app.css, fonts/)
- Served at `/app/` (StaticFiles html=True; the agent worker adds the mount in backend/main.py).
- Mobile-first chat app, 390x844 primary, also fine on a laptop. "Warm Analog" palette:
  Ground #F3EDE4, Surface #FBF8F3, Ink #2A1E1A, Pulse #C2410C, Sound #1F6F6B.
  Fonts Fraunces (headings) and DM Sans (body), self-hosted woff2 in app_ui/fonts/ (both are
  SIL OFL; download from Google Fonts' GitHub repos; include OFL.txt). No CDN at runtime.
- Screens: home (greeting "Your heart, heard.", live heart-rate pill with source label,
  the nudge card exactly like the design: "Simulated fixture" chip, headline, detail,
  "Start 60-second check-up" button in Pulse, "Why now?" link in Sound), chat thread with
  message bubbles and the card types above rendered as rich cards, 60-second check-up
  (big countdown ring, live bpm from GET /live/stream SSE `fused`, "hold still" when the source is garmin
  because you moved; at the end POST /agent/chat with checkup), appointment card with 3 slot
  chips -> POST /agent/book -> confirmation card.
- Calls only relative URLs: /agent/nudge, /agent/chat, /agent/book, /live/stream.
- Render all server text with textContent (no innerHTML with data). Typing indicator while
  waiting. One request at a time, no polling loops except the SSE stream.
