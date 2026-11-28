# CARDIAUX: HOW IT WORKS (Alan AI Health Hack 2, version 3, 28 Nov 2026)

In one line: every morning, Mo reads your last 24 hours of heart rate against your own year and your own
health story, gives you a Heart Health Score, then helps you act on it.

Principles: rules decide, Claude explains (score and colour fixed before Claude sees anything). Red always
means book a doctor. Nothing is booked without the person's explicit yes. Cardiaux shows changes from your
own normal; it does not diagnose.

## 1. Daily check-in
Mo notifies at a chosen time (e.g. 8:00); the person taps "Check my heart". Inputs:
1. Last 24 hours (AirPods heart rate): resting HR = lowest steady hour (4 back-to-back 15-minute means);
   day and night HR and the night-time dip; 24-hour average and peak. Too little data gives no verdict, never green.
2. The year (Thryve, 12 months): the same features over the year to set the person's normal. Usual resting HR =
   median of the last 28 days skipping the latest 3, and its usual spread; usual night dip; 12-month trend.
   Only heart rate and features derived from it (steps, sleep and VO2max are not used).
3. The story (Alan profile) [pitch only; demo uses mock data]: medical (heart conditions, other conditions,
   medicines, blood pressure, pacemaker, pregnancy), risk factors (age, sex, smoking, alcohol, diabetes,
   cholesterol, family history), psychosocial (work pattern such as night shifts, stress, home, mood).
   Until connected, Mo can learn these in chat and remember them.

## 2. The agent Mo
Step 1 Decide (fixed rules, no AI): score and colour, records which rule fired, the most cautious rule wins.
Step 2 Explain (Claude): writes Mo's message and runs the chat, reading results in light of the history. Cannot change the colour.
Step 3 Remember: what Mo said, what the person did, plans given and whether they helped. Memory can raise care, never lower it.

## 3. Heart Health Score (0-100, heart-rate features only; start at 100, lose points)
### 3A Scored features
Change from your own normal (up to 45): 3-day average resting HR vs own 28-day normal and own spread.
Under 1 spread: 0; 1-1.5: 10; 1.5-2.5: 25; over 2.5: 45. A rise must also be at least 5 bpm to lose points.
(Nauman JAMA 2011; Radin Lancet Digit Health 2020; Quer Nat Med 2021; on this dataset our flag gave a median of 4 days' warning.)

Resting heart rate level (up to 30): under 60: 0; 60-69: 5; 70-79: 12; 80-89: 22; 90+: 30. (Zhang CMAJ 2016: each +10 bpm,
+9% all-cause and +8% cardiovascular mortality.) Changed by conditions and medicines (3B).

Night-time dip (up to 25): drop from day (08:00-20:00) to night (00:00-06:00) HR. Worse of two judgements:
general: 10%+: 0; 5-10%: 12; under 5%: 25. Personal: a fall of 5 percentage points or more from the usual dip loses at least 12.
(Ben-Dov Arch Intern Med 2007.)

Safety rule (straight to red): any steady resting hour above 100 bpm, unless the person's own normal is already above 100 and unchanged.

### 3B Adjustments
- Heart-rate-lowering medicines (beta-blockers e.g. bisoprolol, diltiazem, verapamil, ivabradine, digoxin): level bands move
  down 10 bpm (70-79 loses 22); a rise from normal counts one band higher.
- Heart failure: change bands 1, 1.5, 2 spreads; red if over 2 spreads for 2 days (instead of 2.5 for 3).
- Atrial fibrillation: level vs AF rate targets: under 80: 0; 80-110: 12; over 110: 30. Never comment on rhythm.
- Pacemaker: level and dip not scored; change only, rescaled to 100.
- Diabetes: dip judged against own usual dip only.
- Pregnancy: baseline from last 14 days; level bands move up 10 bpm.
- Rate-raising conditions (overactive thyroid, anaemia, COPD) or medicines (salbutamol, ADHD stimulants, decongestants,
  excess thyroid medicine): level bands up 10 bpm if own normal stable; change scored as usual.
- Very fit (usual resting under 50): no points for low rate; under 40 with dizziness or fainting in chat goes to red.
- Short-term context Mo can ask (alcohol last night, fever or cold, night shift, travel, stressful day): if it explains a
  single-day rise, amber can be "likely explained" and rechecked tomorrow. Never lowers a red, never cancels the 3-day rule.

### 3C Colour lines by risk
Standard: green 75+, amber 50-74, red under 50.
Higher risk (any known heart condition, or two or more of: age 55+, smoker, diabetes, high blood pressure, high cholesterol,
heart disease in a parent or sibling before 55 for men or 65 for women, heavy drinking): green 80+, amber 60-79, red under 60;
amber offers a check-up after 2 days instead of 3. Roadmap: QRISK3 (NICE NG238).
Red always if: change over 2.5 spreads for 3 days (tighter in heart failure), or the tachycardia rule fires.
The score never hides a red; the profile only makes Mo more careful, except the "likely explained" amber.

Data notes: Fitbit users have no 15-minute HR (no dip; rescale the other two). AirPods are not worn overnight; for the demo
U0117's Thryve 15-minute HR is replayed as "the last 24 hours from AirPods" (U0117 is an Apple user). All weights are
evidence-informed starting points, not a validated score.

## 4. Colours
Green: keep it up; plans offered to stay there. Amber: "That's not as good as your normal. Here's what we can fix." Mo asks the
doctor's questions, then offers exercise and meal plans; amber 3 days in a row (2 if higher risk) offers a check-up.
Red: book a doctor; Mo asks the doctor's questions, offers teleconsult slots, then the plans.
Chest pain at rest, fainting or severe breathlessness described in chat: call emergency services now.

## 5. Chatting with Mo
Exercise plan: asks minutes on most days, which days, limits (knees, no gym). Builds toward 150 min moderate plus strength twice a
week (UK CMO 2019). Intensity: own HR zones and the talk-but-not-sing test. Green full, amber moderate only, red gentle walking until
seen. On beta-blockers use the talk test, not zones.
Meal plan: tastes, allergies, budget, cooking time. Breakfast, lunch, dinner and a shopping list. Mediterranean (PREDIMED, Estruch NEJM
2018, about 30% fewer major heart events), under 6 g salt (NHS). Diabetic plan keeps carbs steady; alcohol tip only for drinkers.
Doctor's questions: on every amber or red, at most three at a time, plain words. Rules choose the areas from the heart rate; Claude
only phrases them. Bank from UK guidance: chest pain NICE CG95 (SOCRATES); breathlessness, extra pillows, waking breathless, ankle
swelling, weight gain NICE NG106 (NYHA-like grading); palpitations NICE NG196 and CKS; fainting NICE CG109; risk factors, medicines,
social history NICE NG238, NG136. Roadmap: Titan embeddings search over guideline text.

Record for the doctor (UK format), example:
  CARDIAUX RECORD, for Alan teleconsult 17:00. Not a diagnosis.
  Signal: resting HR 78 bpm (3-day average), usual 58, +20. Night dip 4% (usual 14%). Heart Health Score 31, red (rule: over 2.5 spreads for 3 days). Risk tier: higher.
  History of presenting complaint: breathless on two flights of stairs, a bit more than usual (NYHA II-like). No chest pain, palpitations, orthopnoea, PND, ankle swelling or fainting.
  Past medical history and medicines: none known.
  Family history: father had a heart attack at 52.
  Social history: ex-smoker, quit 2023. About 10 units of alcohol a week. Night shifts this week.
  Mo advised: gentle walks only until reviewed.

Booking: (1) rules: red, or amber 3 days (2 if higher risk); (2) match mock teleconsult slots to a mock calendar, show 2-3;
(3) explicit yes, one button per slot ("Yes, book 17:00"), never from free text or by Claude alone; (4) confirmation, calendar event,
record sent with the booking; Mo checks in after.

## 6. Demo (3 minutes, U0117 = Tom, mock profile)
Problem; check-in; score (resting vs normal 58 for three days, barely drops at night, higher risk because father had a heart attack
at 52, Heart Health Score red); Mo in context with NICE questions; Mo acts (two slots, one tap, record attached); fixing things
(20 min a day, no gym; vegetarian, 15 minutes to cook); memory (back to green two days later); close.

Sources: Zhang CMAJ 2016; Nauman JAMA 2011; Ben-Dov Arch Intern Med 2007; Radin Lancet Digit Health 2020; Quer Nat Med 2021;
Estruch NEJM 2018 (PREDIMED); UK CMO Physical Activity Guidelines 2019; NHS salt; NICE CG95, NG106, NG196, CG109, NG136, NG238, CKS Palpitations.
