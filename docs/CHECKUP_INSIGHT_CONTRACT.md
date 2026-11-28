# Check-up insight contract

## Purpose and boundary

This document defines what the historical wearable algorithm may reveal to the
existing `/insights/generate` agent. It supports a brief, provenance-labelled
wellness explanation and an optional check-up suggestion. It does **not**
estimate cardiac health, cardiovascular risk, disease, urgency, or a diagnosis.

The source Thryve history is synthetic and hackathon-restricted. Do not send
raw records, user demographics, profile labels, device files, model artefacts,
or derived datasets to the agent or public deployment.

## Upstream decision algorithm

1. For one subject and one source mode, select resting-HR readings from the
   prior 30 calendar days only; exclude the evaluation day.
2. If there are fewer than 14 valid prior daily readings, the result is
   `unknown` and no physiological conclusion is made.
3. Calculate the personal median and MAD. Use
   `max(1.4826 * MAD, 2 bpm)` as the robust scale.
4. Calculate `delta_bpm = observed_resting_hr - personal_median` and
   `robust_z = delta_bpm / robust_scale`.
5. A day is a candidate only when `delta_bpm >= 10` and `robust_z >= 2.5`.
6. Return `amber` only when at least two of the current and two preceding
   calendar days are valid candidates. Missing days break persistence.
7. Return `green` when adequate history exists and no persistent deviation is
   present.
8. For sources with aligned 15-minute HR and activity data, an expected-HR
   residual may be retained as local supporting evidence only after three
   consecutive valid interval deviations. It is not currently sent through the
   v1 insight API.

`amber`, `green`, and `unknown` are product states, not clinical
stratification. Age band, sex, device source, and synthetic-cohort summaries
must not alter the state: they are not validated individual reference ranges.

## Exact v1 agent disclosure

The existing API accepts only `backend.schemas.Evidence`; unknown keys are
rejected. The caller must send only this minimal payload:

```json
{
  "schema_version": "1.0",
  "context_id": "opaque-context-id",
  "source_mode": "synthetic",
  "as_of": "2025-06-20",
  "baseline": {
    "resting_hr_bpm": 62,
    "sleep_hours": 7.5,
    "valid_days": 26
  },
  "recent": {
    "resting_hr_bpm": 74,
    "sleep_hours": 6.1,
    "duration_days": 3
  },
  "event": {
    "reason": "persistent_personal_resting_hr_deviation",
    "delta_bpm": 12
  },
  "limitations": [
    "Synthetic historical wearable data.",
    "Persistent personal deviation; not a diagnosis or cardiac-risk estimate.",
    "No raw signal, symptoms, or outcome labels were supplied."
  ]
}
```

The fields reveal only:

| Field | What the agent may say | What it must not infer |
| --- | --- | --- |
| `source_mode` and `as_of` | Whether evidence is synthetic/live/replay/fixture and its historical date | That historic synthetic readings are current or linked to a live person |
| `baseline` and `recent` | A measured difference from the user's own recorded pattern | Cause, diagnosis, normality, or disease absence |
| `event.reason` and `event.delta_bpm` | Why the deterministic rule suggested a check-up | Clinical urgency or a probability of cardiac disease |
| `limitations` | Data gaps and scope limits | Any claim beyond the supplied evidence |

Map product state into the payload as follows:

| Product state | `event` | Required limitation |
| --- | --- | --- |
| `amber` | Present, with a persistent-deviation reason and delta | “Not a diagnosis or cardiac-risk estimate.” |
| `green` | `null` | “No persistent deviation detected in available history; this does not establish normality.” |
| `unknown` | `null` | “Insufficient history or data quality for a personal comparison.” |

## Insight-agent response rules

- Explain observed values, personal baseline, persistence, sleep context, and
  the source mode in plain language.
- For `amber`, offer an optional, non-urgent check-up and suggest discussing
  concerns with a healthcare professional if the user feels unwell or the
  pattern persists.
- For `green`, say only that no persistent deviation was detected in the
  available history.
- For `unknown`, say that the data cannot support a personal comparison.
- Do not diagnose, name a condition, prescribe, estimate cardiac health,
  assign disease risk, or treat age band as a risk score.
- Any urgent guidance must be triggered by independently reported severe
  symptoms, not by the wearable status.

## Future API change

Do not add expected-HR, residual, age band, or a status field to the v1
payload ad hoc. A future version must add typed, provenance-labelled fields in
`backend.schemas`, update the prompt and tests, and preserve the same safety
constraints.

## Presentation-safe wording and chart boundary

Use this headline on the historical scenario slide:

> **Cardiac Pattern Signal — AMBER**  
> Resting heart rate has remained above this synthetic profile's own recent
> pattern; offer an optional check-up.

The chart may show only the following evidence for a single de-identified,
synthetic profile: observed daily resting HR, the preceding 30-day personal
median, the robust personal-variability band, and the days contributing to the
persistent-deviation rule. It must visibly state **Synthetic profile** and
**Non-diagnostic wellness signal**.

The chart does not reveal a cardiac-health score, diagnosis, outcome, symptom,
or estimated disease probability. It must not be described as a real patient
or proof of early detection. Because it is derived from a hackathon-restricted
dataset, keep generated chart files local; do not commit, deploy, or publish
them without explicit organiser permission.
