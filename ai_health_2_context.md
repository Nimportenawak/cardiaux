# AI Health Hack #2 — Event Context File
**Alan × Qovery × AWS (+ Thryve) · Alan HQ, Paris · Saturday 28 Nov 2026 · Submissions close 18:00 on Devpost**

---

## 0. How to use this file (read first)

This file holds the **event rules, judging rubrics, sponsor context and winning strategy**. Combine it with the project-specific `.md` files, which describe *what we are building*.

**Evidence tags used throughout:**
- `[SLIDE]` = stated in the official kickoff decks (Alan kickoff, Qovery kickoff, Thryve intro). Treat as ground truth.
- `[WEB]` = public sources, listed in §11. Reliable but not event-specific.
- `[INFERRED]` = our own reasoning. Treat as a hypothesis, not a rule.

**Hard rules for any AI using this file:**
1. NEVER invent rules, judging criteria, prize terms, data fields or API behaviour not written here. If something is unknown, say "unknown — ask organisers" (see §10).
2. NEVER put secrets in code, commits, prompts or this file: the team AI key (`HACKATHON_AI_KEY`) and the Thryve dataset password stay in env vars / local only.
3. NEVER commit the Thryve dataset to a public repository (licence terms, §5.2).
4. Every feature decision MUST be checked against the rubrics in §4. If it doesn't score on a rubric line, it is scope creep.

---

## 1. Non-negotiables

| # | Requirement | Source |
|---|---|---|
| 1 | Submit on Devpost **before 18:00** — `ai-health-hack-2.devpost.com` | [SLIDE] |
| 2 | Main track brief: **"Build a product that helps people stay healthy."** | [SLIDE] |
| 3 | Qovery URL **must still work at 18:00** — deploy is checked automatically | [SLIDE] |
| 4 | The jury wants a **live demo, not slides** (Alan challenges; very likely main track too) | [SLIDE] / [INFERRED] |
| 5 | Thryve challenge **must use Thryve's API or dataset** | [SLIDE] |
| 6 | Thryve data: use is **limited to this hackathon**; no rights acquired; violations can be subject to legal action | [SLIDE] |
| 7 | Every project is automatically in the main track and can also enter side challenges | [SLIDE] |

---

## 2. Timeline

| Time | Event | Source |
|---|---|---|
| Before 09:00 | Team space ready (AWS space + AI key) | [SLIDE] |
| 09:00 | Qovery invite arrives with the team AI key | [SLIDE] |
| **18:00** | **Submissions close** | [SLIDE] |
| 18:30 | First judging round | [SLIDE] |
| 19:45 | Final: **top 5 teams** | [SLIDE] |
| 20:30 | Winners, drinks, food | [SLIDE] |

**Recommended internal milestones `[INFERRED]`:**
- 12:30 — skeleton app **live on Qovery** (Challenge "Live on Qovery" banked early)
- 14:00 — Claude feature live through the gateway on the public URL ("Claude in production" banked)
- 15:00 — PR preview environment working ("Ship like a team" banked)
- 16:30 — **feature freeze**
- 16:30–17:30 — demo rehearsal ×3, Devpost draft, screenshots/video if required
- 17:30 — **final deploy, then do not touch production**
- 17:45 — Devpost submitted (15-min buffer)

---

## 3. Prize map

| Track | Prize | How the winner is chosen | Source |
|---|---|---|---|
| **Main track** | €2,000 / €1,000 / €500 (top 3) | Jury; two rounds (18:30, then top-5 final at 19:45) | [SLIDE] |
| Alan — **Mo** | €200 | Jury (criteria in §4.2) | [SLIDE] |
| Alan — **Play** | €200 | Jury (criteria in §4.3) | [SLIDE] |
| Thryve — **Spot it early** | €200 | Judged (criteria in §4.4) | [SLIDE] |
| Qovery — **Live on Qovery** | €200 | **Random draw among teams that complete it** | [SLIDE] |
| Qovery — **Claude in production** | €200 | **Random draw among completers** | [SLIDE] |
| Qovery — **Ship like a team** | €200 | **Random draw among completers** | [SLIDE] |

- Theoretical maximum: €2,000 + 6 × €200 = **€3,200**.
- The three Qovery challenges are **binary and cheap**: complete them early and they become free lottery tickets. They also prove engineering credibility to two jury members (§5.3).
- `[INFERRED]` The overview slide's "random draw" note sits next to the Qovery challenges; Alan and Thryve publish jury criteria, so treat those as judged. Confirm with organisers (§10).

---

## 4. Judging rubrics

### 4.1 Main track
- **Main-track criteria are NOT published in the kickoff decks.** Unknown — ask organisers.
- `[INFERRED]` Alan is the host and is building "prevention insurance", so the main jury will very likely reward the same things as its Mo/Play rubrics: a working live demo, real prevention impact, safe clinical judgment, and product taste. Optimise for those.
- Known jury members: **Romaric Philogène** (Qovery CEO & co-founder; 20+ yrs infrastructure; built and sold 2 companies) and **Morgan Perry** (Qovery co-founder, Head of Partnerships, leads the AWS partnership). Both are on the jury. `[SLIDE]` Other jurors: unknown.

### 4.2 Alan — Mo (€200) `[SLIDE]`
> **Brief:** "Build a health companion that remembers you, acts for you, and speaks first at the right moment."

| # | What the jury looks at |
|---|---|
| 1 | **A live demo, not slides:** show it working on a realistic person **over time**. |
| 2 | **Depth on one dimension** (remembers, acts, speaks first) beats a shallow tour of all three. |
| 3 | **Judgment:** what it chose *not* to say or do, and how it handles a signal that needs a doctor. |
| 4 | **Product taste:** would a real person keep it on their phone? |

### 4.3 Alan — Play (€200) `[SLIDE]`
> **Brief:** "Make health prevention a game people want to play."

| # | What the jury looks at |
|---|---|
| 1 | A live demo on realistic data. |
| 2 | Both ingredients: **health prevention** AND **a game mechanic**. |
| 3 | **Fun:** would a player come back tomorrow? |
| 4 | **Care:** no pushing people who are run down, no shaming, **no medical advice**. |

### 4.4 Thryve — Spot it early (€200) `[SLIDE]`
> **Brief:** Wearables record heart rate, sleep and activity every day. Find a health pattern that shows early in Thryve's wearable data, and **prove it**: show **the signal**, **how early it appears**, and **what the person should do next**.

- **Rule:** the project uses Thryve's API / dataset.
- **Judged on:**
  1. **Clarity of the result** — the pattern and the evidence in the data.
  2. **Impact** on the person's health and on prevention (earlier care, better habits, avoided care).
  3. **Feasibility and speed of implementation.**

### 4.5 Qovery — three binary challenges (€200 each, random draw) `[SLIDE]`

| Challenge | Expected result | How it's verified |
|---|---|---|
| **01 Live on Qovery** | App runs on AWS with a public URL the jury can open | Checked automatically; URL must work at 18:00 |
| **02 Claude in production** | Live app calls Claude on Amazon Bedrock with the team key | Qovery sees the app's requests on the gateway; **show the feature in the demo** |
| **03 Ship like a team** | Every pull request gets its own preview environment + URL | They check for a preview environment created from a PR |

---

## 5. Sponsors

### 5.1 Alan (host)
**Facts:**
- Paris-based health insurer, founded 2016; licensed insurer in its own right (not a broker). Operates in France, Belgium, Spain and Canada. `[WEB]`
- Positions itself as **"prevention insurance"**: health cover + care navigation + wellbeing + AI health assistance in one app; aims to act before illness. `[WEB]`
- Their business logic: helping members prevent illness and navigate care earlier → better outcomes **and lower cost of claims**. `[WEB]`
- Scale: 1.1M+ members, ~37,000 companies; >€800M ARR in Q1 2026; raised €480M at a €5.5bn valuation (June 2026). Sells mainly to **employers** (group plans). `[WEB]`
- **Mo** = Alan's AI medical assistant inside the in-app medical chat (launched Nov 2024). Members can start with Mo or a doctor; doctors review AI answers (reported within ~15 min). Alan's stated vision: turn Mo into a **proactive health companion that understands your context**. Today's Mo challenge is literally that roadmap. `[WEB]`
- Alan already shipped a **gamified step tracker** (2024) — relevant to the Play challenge. `[WEB]`
- Advanced-prevention offer: blood test of 80+ biomarkers with AI-supported analysis. `[WEB]`
- Planned **Alan Campus** (students 18–28, Jan 2027) and Alan Clinic (mental health, Canada). `[WEB]`
- Hackathon mascot/brand: blue bear (Mo), warm and friendly tone. `[SLIDE]`

**What this means for us `[INFERRED]`:**
- Pitch the product as something Alan could ship **inside its app next quarter**: speak their language: "prevention", "care navigation", "cost of claims", "member engagement".
- Escalation should route to **"talk to a doctor"** (mirrors Alan's doctor-in-the-loop model), not to a diagnosis.
- Employer angle: absenteeism / sick-leave prevention matters to their B2B customers (links to Thryve's "relative sick-leave risk", §5.2).
- Copying Mo's *concept* is the brief; do **not** reuse Alan's logo/bear artwork as our own branding.

### 5.2 Thryve (data partner, Berlin)
**Facts `[SLIDE]` unless marked:**
- "The API to access & understand health 24/7": **one plug-and-play API**, **500+ devices**, **250+ health metrics**; 2M+ users, 30+ countries, 30+ digital therapeutics, 10+ insurers as customers.
- Core thesis: healthcare sees **episodic** snapshots (symptoms → visit → outcome); wearables give **continuous 24/7 longitudinal** data that fills the gaps.
- **Analytics pipeline** Thryve already offers (useful vocabulary, and possible features to compute ourselves):
  - *Inputs:* sleep (duration, latency, timing, interruptions); activity (steps, distance, speed, 300+ activity types); vitals (pulse, SpO₂, ECG, temperature, glucose, blood pressure); birthdate, gender, weight, height.
  - *Initial analytics:* sleep quality, sleep efficiency, sleep regularity, interdaily stability, MET, physical activity index, waist circumference, BMI.
  - *Health status:* sleep health assessment; cardiovascular fitness assessment (VO₂max, fitness age).
  - *Risk segmentation (relative):* all-cause mortality, cardiovascular, stroke, mental health, dementia, cancer, **sick-leave**, life expectancy.
- Data access today, two routes:
  1. **Free trial** — `https://www.thryve.health/free-trial` (live data via API + dashboard).
  2. **Download the hackathon dataset** — Nextcloud link on the Thryve slide (password is on the slide; **do not store it in repo or this file**).
- Thryve provides a **`thryve-hackathon-guide.md` quickstart** designed to be dropped into an AI tool → **add it to this context bundle**.
- Docs (AI-readable index): `https://docs.thryve.health/llms.txt` — includes daily-data vs **epoch-data** endpoints, ECG (beta), data-type/biomarker structure, data annotations, analytics (foundational analytics, health status, health risk). `[WEB]`
- Contact on site: **Daniel Schley, CTO** (daniel.schley@thryve.de).
- **Licence:** data is Thryve's property; use limited to this hackathon.

**What this means for us `[INFERRED]`:**
- Keep raw data **out of git** (`.gitignore`), load from local file or a private S3 bucket provisioned via Qovery. Keep the repo **private**.
- Inspect the dataset's actual fields/granularity before committing to a pattern (§6.4). Do not assume a metric exists until we've seen it.
- Use Thryve's own vocabulary on screen (e.g. "sleep regularity", "interdaily stability", "fitness age"); it signals we understood their product.

### 5.3 Qovery (infrastructure partner)
**Facts `[SLIDE]`:**
- "Agentic infrastructure platform": you ask your coding agent and Qovery deploys to AWS. Pitch: "No Kubernetes, no infra ticket, no AWS account." 200+ teams in production, **including Alan**.
- Available on AWS: app on **Amazon EKS**, database **Amazon RDS**, storage **S3**, queue **SQS**, cache **ElastiCache**, HTTPS web address. "Need another service? Ask in your prompt."
- Free per team: **$150 of Claude on Bedrock** (Claude **Sonnet** and **Haiku**, usable in the app and in Claude Code), team's own AWS space, help on site all day.
- Setup (team space: `hackathon2026.qovery.com`):
  1. Join team — sign in with your Luma email.
  2. Accept Qovery invite (arrives 09:00 with team AI key).
  3. Install tools once per machine (Windows → use WSL):
     ```bash
     curl -s https://get.qovery.com | bash
     qovery auth
     curl -fsSL https://skill.qovery.com/install.sh | bash
     claude
     ```
  4. Paste a prompt, e.g. `Deploy this app to Qovery in my team's project and give me the public URL.`
- **Claude gateway contract:** Anthropic SDK; base URL from env var **`HACKATHON_AI_BASE_URL`**; key from env var **`HACKATHON_AI_KEY`** (set as a **secret** on the Qovery service); model **`claude-sonnet`**.
- Official prompts for each challenge (copy from `hackathon2026.qovery.com`):
  - *Live:* "Deploy this app to Qovery in my team's project. Create a production environment, add any database the app needs, and give me the public URL once it's live."
  - *Claude:* "Add a feature to my app that calls Claude through the hackathon gateway: Anthropic SDK, base URL from HACKATHON_AI_BASE_URL, key from HACKATHON_AI_KEY, model claude-sonnet. Set both as environment variables on my Qovery service (the key as a secret), redeploy, and test the feature on the public URL."
  - *Previews:* "Turn on preview environments for my app on Qovery so every pull request gets its own environment and URL. Then open a pull request with a small change and give me its preview URL."
- Contacts: Romaric Philogène (rphilogene@qovery.com), Morgan Perry (mperry@qovery.com). Docs: `qovery.com/docs`.

**What this means for us `[INFERRED]`:**
- Two Qovery founders are **main-track jurors**: one architecture line in the pitch ("deployed on AWS via Qovery, Claude on Bedrock, every PR gets a preview env") earns credibility cheaply.
- Showing a **live PR preview URL** during Q&A is a strong "we ship like a team" signal.

### 5.4 AWS / Anthropic (via Bedrock)
- Models: Claude **Sonnet** (quality) and **Haiku** (speed/cost). `[SLIDE]`
- `[INFERRED]` Budget split: Haiku for high-frequency background work (daily signal summaries, classification); Sonnet for the user-facing "speaks first" message and conversation. $150 is plenty if we don't loop calls.

---

## 6. Winning strategy `[INFERRED]`

### 6.1 Stack challenges with ONE coherent product
Scope one product whose core loop scores on multiple rubrics at once.

| Product element | Main | Mo | Spot it early | Play | Qovery ×3 |
|---|---|---|---|---|---|
| Ingests Thryve wearable data, computes personal baselines | ✓ | | ✓ | | |
| Detects an early pattern + shows lead time | ✓ | ✓ (speaks first) | ✓ | | |
| Proactive, well-timed message (speaks first) | ✓ | ✓✓ (go deep here) | ✓ (what to do next) | | |
| Visible judgment: what it stayed silent on + doctor escalation | ✓ | ✓✓ | ✓ (impact) | ✓ (care) | |
| Memory of past conversations/context | ✓ | ✓ | | | |
| Optional light game loop (streak/quest tied to the advice) | ✓ | | | ✓ | |
| Deployed + Claude via gateway + PR previews | ✓ | | | | ✓✓✓ |

**Recommended default:** a **Mo-style companion that goes deep on "speaks first"**, triggered by an **early wearable signal from Thryve data**, with a visible judgment layer. This targets Main + Mo + Spot it early + 3 × Qovery (6 shots). Add Play **only** if a game mechanic fits naturally; Alan explicitly rewards depth over breadth.

### 6.2 Demo design: "a realistic person over time"
- Build **one persona** (name, age, job, goal) on **4–8 weeks** of Thryve data.
- Add a **time scrubber / "next day" control** so the jury watches days pass live.
- The demo's climax = **the moment it speaks first**: the signal appears in the data → companion sends one well-timed, personalised message → user replies → companion **remembers** that later.
- Show a second moment where it **stays silent** (and why), and a third where a **red flag routes to a doctor**.
- Mobile-first UI (phone-frame view): rubric line "would a real person keep it on their phone?"

### 6.3 The judgment layer (our likely differentiator)
- **Deterministic safety rules run BEFORE the LLM.** Red-flag thresholds trigger "talk to a doctor now" routing; the LLM never diagnoses or prescribes.
- **"Why Mo stayed quiet" panel:** log signals detected but deliberately not surfaced (too small, too uncertain, user already aware, bad timing, user run-down), each with its reason. Make it visible in the demo; it directly scores Mo criterion 3.
- **Personal baselines**, not population norms: compare each metric to the person's own rolling baseline (e.g. 28-day mean ± SD) so alerts are specific and fewer.
- **Notification budget:** max one proactive message per day; quiet hours; tone never shames (Play criterion 4 applies everywhere).
- Uncertainty-honest language ("this pattern often comes before…" not "you have…").

### 6.4 Spot it early: make the evidence undeniable
The rubric needs three explicit outputs: **signal → lead time → next action.**

Candidate patterns. Validate against the **actual dataset fields** first:
1. **Pre-symptomatic illness/infection:** resting HR ↑, HRV ↓, skin temperature ↑, sleep disruption for ~1–3 days before symptoms. Published precedent: Mishra et al., *Nat Biomed Eng* 2020; Quer et al., *Nat Med* 2021; Radin et al., *Lancet Digit Health* 2020. (Check exact figures before quoting them on screen.)
2. **Circadian/sleep irregularity drift** (sleep regularity, interdaily stability ↓) preceding fatigue or low mood; maps to Thryve's sleep health + mental-health risk segments.
3. **Fitness decline trend** (activity index, VO₂max/fitness age worsening over weeks): a slow cardiovascular-risk signal.
4. **Overload / sick-leave risk:** sustained RHR ↑ + HRV ↓ + short sleep over weeks; maps to Thryve's **relative sick-leave risk** and to Alan's **employer** customers.

Proof chart (one screen): metric line + personal baseline band + **alert day** marker + **event day** marker + annotated **lead time in days**. If any event is simulated or injected, **label it as synthetic on screen**. Never claim sensitivity/specificity we did not measure.

### 6.5 Engineering for a demo that cannot fail
- **Seeded demo mode** (fixed persona and dates) so the story is identical each run.
- Real gateway calls must happen in the live app (Qovery verifies on the gateway). Keep a **cached fallback** response only for gateway outages during the pitch.
- Health-check endpoint; test the public URL on a phone on 4G, not just the venue Wi-Fi.
- No production redeploys after 17:30. Experiments go in PR previews.

### 6.6 Pitch structure (final round; length unknown, prepare 3-min and 5-min versions)
1. **Hook:** one persona, one problem (healthcare sees snapshots; wearables see the whole film).
2. **Live demo:** days pass → the signal → it speaks first → it remembers → it stays quiet → it escalates.
3. **Evidence:** the lead-time chart.
4. **Judgment:** the "why it stayed quiet" panel + doctor routing.
5. **Fit for Alan:** prevention insurance, earlier care navigation, lower cost of claims, employer sick-leave angle.
6. **Built on:** Thryve data → Claude on Bedrock via the Qovery gateway → AWS via Qovery, PR previews.
7. **Close:** what we'd ship next.

### 6.7 Team edge
- Clinical credibility (a medic on the team): use it for red-flag logic and safety-netting language. Say plainly what the product does **not** do.
- Regulatory awareness `[INFERRED]`: a product that *diagnoses* could fall under EU MDR as software as a medical device; we position as **wellness/prevention + care navigation** with clinician escalation. Health data is GDPR special-category data, so real deployment needs explicit consent. One sentence of this in Q&A signals maturity.

---

## 7. Devpost submission checklist
- [ ] Project name, tagline, description (problem → solution → how it works → judgment/safety → impact)
- [ ] **Public Qovery URL** (must work at 18:00)
- [ ] **PR preview URL** (Ship like a team)
- [ ] Note that the app calls Claude via the Bedrock gateway (Claude in production)
- [ ] State which side challenges we're entering: Mo / Play / Spot it early / Qovery ×3
- [ ] "Built with": Claude (Sonnet/Haiku) on Amazon Bedrock, Qovery, AWS, Thryve
- [ ] Screenshots of the speaks-first moment, the lead-time chart and the judgment panel
- [ ] Repo link / demo video: **requirements unknown**, check Devpost page

---

## 8. Risks and guardrails

| Risk | Mitigation |
|---|---|
| Gives medical advice (explicitly penalised in Play; harms Mo judgment) | Rules-first red flags, doctor routing, no diagnosis/dosing, uncertainty language |
| Over-scoping across Mo + Play + Thryve | Go deep on one Mo dimension; Play only if native |
| Demo breaks live | Seeded demo mode, phone-tested URL, freeze at 17:30, cached fallback |
| Thryve data leakage | Private repo, `.gitignore` raw data, no dataset in previews' public assets |
| Secrets leaked | Keys only as Qovery secrets/env vars; never in prompts, commits or screenshots |
| Overclaiming evidence | Label synthetic events; report only what we measured |
| Burning AI credits | Haiku for background tasks, no unbounded agent loops in the app |

---

## 9. Quick reference
- Devpost: `ai-health-hack-2.devpost.com`
- Qovery team space: `hackathon2026.qovery.com` · docs: `qovery.com/docs`
- Gateway env vars: `HACKATHON_AI_BASE_URL`, `HACKATHON_AI_KEY` · model: `claude-sonnet` (Haiku also available)
- Thryve trial: `thryve.health/free-trial` · docs index: `docs.thryve.health/llms.txt` · quickstart: `thryve-hackathon-guide.md`
- People on site: Romaric Philogène & Morgan Perry (Qovery, jury); Daniel Schley (Thryve CTO)

---

## 10. Open questions: ask organisers early
1. What are the **main-track judging criteria** and their weighting?
2. How long is the pitch/demo in the 18:30 round and in the 19:45 final? Is there Q&A?
3. Who else sits on the main jury (Alan? Thryve?)
4. Are the **Alan and Thryve** side challenges juried, or also random draws among completers?
5. What does Devpost require (video? public repo?)
6. Do Qovery preview environments work with a **private** GitHub repo?

---

## 11. Sources
**Official event decks (`[SLIDE]`):** *AI Health Hack 2 – kickoff slides* (Alan); *AI Health Hack #2 – Qovery kickoff*; *Thryve Intro*.

**Public sources (`[WEB]`):**
- TechCrunch (5 Nov 2024): Alan unveils Mo — https://techcrunch.com/2024/11/05/alan-unveils-ai-based-health-assistant-to-complement-its-health-insurance
- HLTH (6 Nov 2024): Mo, doctor review, step tracker — https://hlth.com/insights/news/alan-unveils-ai-health-assistant-for-680k-insurance-members-2024-11-06
- Alan study on Mo (arXiv 2411.12808) — https://arxiv.org/abs/2411.12808
- The Next Web (25 Jun 2026): €480M raise, "prevention insurance" — https://thenextweb.com/news/alan-480m-prosus-prevention-insurance
- Coverager / Dealroom: ARR, members, Alan Campus — https://coverager.com/alan-raises-e480-million-at-a-e5-5-billion-valuation/
- Alan Q2 2026 shareholder letter — https://alan.com/en/blog/discover-alan/a/alan-2026-q2-letter-to-shareholders
- Alan press page (key numbers) — https://alan.com/press
- Thryve docs index — https://docs.thryve.health/llms.txt
