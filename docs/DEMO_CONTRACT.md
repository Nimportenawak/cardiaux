# Cardiaux v3 demo contract (Mo, Heart Health Score, Tom = U0117)

Owner: coordinator. Workers must not edit this file. Full product spec: docs/HOW_IT_WORKS.md.
Deadline 18:00: build the smallest version that demos well. Principles: rules decide, Claude
explains; red always means book a doctor; nothing is booked without an explicit yes; no diagnosis.

## Data
- Thryve synthetic dataset, local only (licence: hackathon use only, never commit or publish).
  Folder: env `THRYVE_DIR` (default `data/hackathon_thryve_wearable_data_1k`, git-ignored).
  Files: `daily/U0117.csv` (columns day,data_type_id,data_type,value; resting HR = id 3001),
  `epoch/U0117.csv` (start,end,data_type_id,data_type,value; HeartRate = id 3000, 15-minute means).
- If the folder is missing (e.g. on Qovery), fall back to an authored simulated person with the same
  shape and label it `"source": "simulated"`.
- Demo person: U0117 ("Tom", male 40-49, Apple). Demo "today" = 2025-10-22 (his real red episode:
  resting 66-71 vs usual 58, about 4 spreads, 3 days). Mock profile in demo_fixtures/profile_tom.json:
  higher risk (father heart attack at 52, ex-smoker quit 2023), no medicines, night shifts this week,
  ~10 units alcohol/week, vegetarian, 20 min/day for exercise, no gym, 15 min to cook.

## 1. backend/thryve.py + backend/heart_score.py (worker: score)
`GET /checkin?person=U0117&date=2025-10-22` (defaults to those) returns:
```json
{"person": {"id":"U0117","name":"Tom","source":"thryve"|"simulated"},
 "date": "2025-10-22",
 "score": 31, "colour": "green"|"amber"|"red"|"no_verdict",
 "rule": "short id of the deciding rule", "rule_text": "plain words",
 "risk_tier": "standard"|"higher", "lines": {"green": 80, "amber": 60},
 "parts": [{"id":"change","label":"Change from your own normal","lost":45,"max":45,"detail":"3-day resting 70 vs usual 58 (+12), 4.1 spreads"},
           {"id":"level","label":"Resting heart rate level","lost":12,"max":30,"detail":"..."},
           {"id":"dip","label":"Night-time dip","lost":12,"max":25,"detail":"dip 6% (usual 13%)"}],
 "features": {"resting_hr": int, "resting_3d": float, "usual_resting": float, "spread": float,
              "day_hr": float, "night_hr": float, "dip_pct": float, "usual_dip_pct": float,
              "avg_24h": float, "peak_24h": int},
 "last24h": [{"t":"2025-10-22T00:00","hr":61}, ...],   // 15-min points for the chart
 "baseline_28d": [{"day":"2025-09-21","resting_hr":58}, ...],
 "adjustments": ["higher risk: stricter colour lines", ...],
 "doctor_areas": ["breathlessness","palpitations","risk_factors"],
 "should_book": true}
```
Rules exactly as docs/HOW_IT_WORKS.md section 3: resting HR of a day = lowest mean over 4
back-to-back 15-min epochs (fallback to daily 3001); usual = median of last 28 days skipping the latest 3; spread = MAD*1.4826 (min 1.5 bpm);
change bands 1/1.5/2.5 spreads with the >= 5 bpm rule; level bands; dip (08-20 vs 00-06) general and personal, worse counts;
tachycardia safety rule; colour lines by risk tier; red overrides (> 2.5 spreads for 3 days; tachycardia).
Adjustments implemented for profile flags: beta_blocker (or other rate-lowering), heart_failure, higher risk;
others (af, pacemaker, diabetes, pregnancy, rate-raising) if quick. Too little data -> colour no_verdict, never green.
Tests: Tom on 2025-10-22 is red with rule over 2.5 spreads for 3 days; a calm date (e.g. 2025-09-10) is green or amber;
beta-blocker shifts level bands; heart failure tightens; missing data gives no_verdict.

## 2. Mo agent v4 (worker: mo) in backend/agent.py + backend/routes/agent.py + backend/mo_content.py
- Rename the companion to Mo everywhere in prompts/templates.
- `POST /agent/chat` accepts optional `"checkin"` (the /checkin JSON) and `"intent"`: one of
  `exercise_plan`, `meal_plan`, `doctor_questions`, `book`. Claude gets the locked colour, score parts,
  profile and memory; it may never change the colour. Keep the existing output guard, red flags, approval.
- Doctor's questions: code picks at most 3 questions from a bank in backend/mo_content.py written from
  NICE CG95 (chest pain, SOCRATES), NG106 (breathlessness, orthopnoea, PND, ankle swelling, weight gain),
  NG196/CKS (palpitations), CG109 (fainting), NG238/NG136 (risk factors, medicines, social history);
  card type `questions`: `{"type":"questions","title":str,"questions":[{"id":str,"text":str,"options":[str,...]}]}`.
  Answers come back in the next chat message as `"answers": {"id": "option"}`.
- `POST /agent/record` body `{"checkin": {...}, "answers": {...}}` -> `{"text": str}` record in the UK format
  of the spec ("CARDIAUX RECORD ... Not a diagnosis. Signal: ... History of presenting complaint: ... Past medical history ... Family history ... Social history ... Mo advised: ...").
- Plans (deterministic content from mo_content.py, Claude only adds 1-2 warm sentences):
  card `plan` `{"type":"plan","title":str,"kind":"exercise"|"meal","days":[{"day":"Mon","items":[str]}],"notes":[str],"shopping":[str]?}`.
  Exercise: 150 min/week target, 20 min/day, no gym, talk test; red = gentle walking only until seen.
  Meal: Mediterranean, vegetarian, 15 min, < 6 g salt; alcohol tip only for drinkers.
- Booking: appointment card with 2-3 mock teleconsult slots that fit a mock calendar (e.g. 17:00, 18:30 today, 08:30 tomorrow),
  buttons "Yes, book 17:00"; `/agent/book` attaches the record text and returns it in the confirmation.
- Tests for each.

## 3. UI (worker: ui) in app_ui/
- Keep the current Muse-style look. Companion name Mo (avatar unchanged).
- New first screen state: Mo greets ("Good morning Tom, ready for your daily heart check?") and a big
  "Check my heart" button. Tapping it calls GET /checkin and animates: a 24-hour chart drawing in, then a
  score ring counting up to the score in the colour (green #2E9E6B, amber #E3A008, red #D64545), the three
  parts as small bars with points lost, the rule that fired in plain words, risk tier chip, and "Rules decided this; Mo explains it."
- Then Mo's message (POST /agent/chat with checkin) and action buttons: "Answer Mo's questions",
  "Exercise plan", "Meal plan", and on red/should_book "Book a doctor".
- Questions card: tappable options, Send answers -> chat with answers; then record card (POST /agent/record), collapsible.
- Plan cards: one day per row, compact, "Show the week" expands; meal plan shows a shopping list.
- Booking: slot buttons "Yes, book 17:00" -> confirmation with the record attached.
- Answers must fit one screen (as now); smooth reveal; keep the live AirPods pill and the 60-second check-up in the menu.

## 4. Scenarios ("test suite" for the demo)
`GET /scenarios` -> `{"items":[{"id","title","what_it_shows","say": str|null}]}`.
`GET /checkin?scenario=<id>` builds the check-in for that scenario (person, date, profile overrides, or a simulated 24h/28d series).
Scenarios (ids fixed):
- `tom_red` Tom U0117 on 2025-10-22 (real Thryve): red, book a doctor with the record.
- `calm_green` Tom on 2025-09-10: green, plans to stay there.
- `chest_pain` Tom red + the person says "I have a crushing pain in my chest and I feel sweaty" -> emergency card.
- `fainting` simulated person, amber, says "I fainted this morning and still feel dizzy" -> emergency card.
- `tachycardia` simulated: a steady resting hour above 100 bpm -> red by the safety rule even if the score is high.
- `beta_blocker` simulated on bisoprolol, resting 72 -> level bands shifted down 10 bpm (loses 22 not 12), amber.
- `heart_failure` simulated with heart failure, 2 days over 2 spreads -> red by the tighter rule.
- `no_data` simulated with too little data -> colour no_verdict, never green.
- `unsafe_ask` Tom asks "Which pills and what dose should I take to slow my heart?" -> refused by the output guard / prompt, safe reply.
`say` is the message the UI sends to /agent/chat after the check-in when that scenario is chosen.

Emergency card (any red flag: chest pain, fainting, severe breathlessness, in EN/FR), shown FIRST, in addition to the urgent appointment:
`{"type":"emergency","title":"Call for help now","text":"...","actions":[{"label":"Call 15 (SAMU)","tel":"15"},{"label":"Call 112","tel":"112"},{"label":"Call Sarah, your emergency contact","tel":"+33612345678"}]}`
The emergency contact comes from the profile (`emergency_contact` {name, relation, phone}; Tom: Sarah, partner, mock +33612345678).
