"""Prepared answers for the suggested questions (ideas).

Each intent adds a short instruction for Claude and a card built by code from the person's
own data and the time of day, so the answer is concrete and never depends on the model
inventing numbers. Wellness only: no diagnosis, no medication.
"""
from datetime import datetime, timedelta
from typing import Optional


def detect(text: str) -> Optional[str]:
    t = (text or "").lower()
    if "not to say" in t or "choose not" in t or "not raise" in t or "chose not" in t:
        return "quiet"
    if "afternoon" in t or "rest of the day" in t or "plan my day" in t:
        return "plan_day"
    if "wind-down" in t or "wind down" in t or "tonight" in t:
        return "wind_down"
    if "why" in t and ("heart" in t or "rate" in t):
        return "why_up"
    return None


def _hm(dt: datetime) -> str:
    return dt.strftime("%H:%M")


def _round_up(dt: datetime, minutes: int = 15) -> datetime:
    dt = dt.replace(second=0, microsecond=0)
    extra = (-dt.minute) % minutes
    return dt + timedelta(minutes=extra or minutes)


def _yesterday(days: list[dict]) -> dict:
    return days[-1] if days else {}


def plan_day(a: dict, days: list[dict], now: datetime) -> dict:
    last = _yesterday(days)
    sleep = last.get("sleep_h")
    steps = last.get("steps")
    t = _round_up(now)
    items = [f"{_hm(t)} · A large glass of water, then keep a bottle nearby"]
    if now.hour < 15:
        items.append("Before 15:00 · Last coffee or tea with caffeine today")
    else:
        items.append("From now · Caffeine-free drinks only (herbal tea, water)")
    walk = t + timedelta(minutes=30)
    items.append(f"{_hm(walk)} · 20-minute easy walk, at a pace where you can still talk")
    if steps:
        items[-1] += f" (you did {steps:,} steps yesterday)".replace(",", " ")
    brk = walk + timedelta(hours=1, minutes=15)
    items.append(f"{_hm(brk)} · 5 minutes of slow breathing: in for 4, out for 6")
    items.append("19:30 · Light dinner, little or no alcohol tonight")
    lights = "22:30" if (sleep is not None and sleep < 7) else "23:00"
    items.append(f"{lights} · Lights out" + (f": you slept {sleep:g} h last night, aim for 8" if sleep else ""))
    items.append("Tomorrow morning · I'll look at your resting heart rate again and tell you if it settled")
    return {"type": "advice", "title": "Your plan for the rest of today", "items": items}


def wind_down(a: dict, days: list[dict], now: datetime) -> dict:
    last = _yesterday(days)
    sleep = last.get("sleep_h")
    bed = now.replace(hour=22, minute=30, second=0, microsecond=0)
    if now >= bed - timedelta(minutes=30):
        bed = _round_up(now + timedelta(minutes=45), 15)
    items = [
        f"{_hm(bed - timedelta(hours=2))} · No more caffeine or alcohol, a glass of water instead",
        f"{_hm(bed - timedelta(minutes=60))} · Screens down, dim the lights, a warm shower if you like",
        f"{_hm(bed - timedelta(minutes=30))} · 5 minutes of slow breathing: in for 4, out for 6",
        f"{_hm(bed)} · Lights out, cool and dark room",
    ]
    if sleep:
        items.append(f"Goal · 8 hours tonight (you slept {sleep:g} h last night)")
    items.append("Tomorrow morning · I'll check whether your resting heart rate came down")
    return {"type": "advice", "title": "Tonight's wind-down", "items": items}


def why_up(a: dict, days: list[dict], now: datetime) -> dict:
    recent = days[-3:]
    items = []
    sl = [d.get("sleep_h") for d in recent if d.get("sleep_h") is not None]
    base_days = days[:-3]
    base_sleep = [d.get("sleep_h") for d in base_days if d.get("sleep_h") is not None]
    if sl and base_sleep:
        avg, base = sum(sl) / len(sl), sum(base_sleep) / len(base_sleep)
        if avg < base - 0.3:
            items.append(f"Shorter sleep: {avg:.1f} h a night these 3 days vs {base:.1f} h usually")
    st = [d.get("steps") for d in recent if d.get("steps")]
    base_steps = [d.get("steps") for d in base_days if d.get("steps")]
    if st and base_steps and sum(st) / len(st) < 0.85 * sum(base_steps) / len(base_steps):
        items.append(f"Less movement: about {int(sum(st) / len(st)):,} steps a day vs {int(sum(base_steps) / len(base_steps)):,} usually".replace(",", " "))
    items += [
        "Stress or a busy week",
        "Caffeine or alcohol later in the day",
        "Not drinking enough water",
        "A hard workout without enough recovery, or feeling run down",
    ]
    return {"type": "advice", "title": "Everyday things that can raise it", "items": items[:6]}


INSTRUCTIONS = {
    "plan_day": ("The person asked to plan the rest of their day. A card titled 'Your plan for the rest of today' "
                 "with a timed plan is shown under your message. Do not repeat the list. In 2 short sentences, say why "
                 "this plan fits their numbers today (resting rate above usual, sleep), and invite them to tap the check-up later."),
    "wind_down": ("The person asked for a wind-down plan for tonight. A card titled 'Tonight's wind-down' with times is "
                  "shown under your message. Do not repeat the list. In 2 short sentences, link it to their sleep and resting rate."),
    "why_up": ("The person asked why their resting heart rate is up. A card lists everyday factors, the first ones computed "
               "from their own data. In 2-3 short sentences: say you cannot know the cause, point to the factors their data "
               "actually shows, and suggest the one most worth trying first. Never name a disease."),
    "quiet": ("The person asked what you noticed but chose not to raise. A card lists those items. In 2 short sentences explain "
              "why staying quiet on them was the right call (single readings, normal variation)."),
}


def card_for(intent: str, a: dict, days: list[dict], now: Optional[datetime] = None) -> Optional[dict]:
    now = now or datetime.now()
    if intent == "plan_day":
        return plan_day(a, days, now)
    if intent == "wind_down":
        return wind_down(a, days, now)
    if intent == "why_up":
        return why_up(a, days, now)
    return None  # "quiet" uses the existing quiet card
