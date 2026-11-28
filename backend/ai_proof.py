"""Proof that answers come from Claude through the Qovery AI gateway, and how much credit is left.

Every Claude call made by the app goes through `record()`, which keeps the gateway's own
response headers (LiteLLM on the Qovery gateway): the model it routed to, the team key's
spend and budget, and the call id. `/ai/status` shows the latest of these, and can run a
1-token check call (Haiku, about USD 0.00001) when asked, at most once a minute.
Never exposes the key.
"""
import time
from threading import Lock
from typing import Optional
from urllib.parse import urlparse

_lock = Lock()
_last: dict = {}
_calls = 0
_last_check_t = 0.0


def _num(v) -> Optional[float]:
    try:
        return round(float(v), 4)
    except (TypeError, ValueError):
        return None


def record(headers, model_requested: str, base_url: str) -> None:
    """Store the gateway headers of a real Claude call."""
    global _calls
    h = {k.lower(): v for k, v in dict(headers or {}).items()}
    with _lock:
        _calls += 1
        _last.update({
            "t": time.time(),
            "gateway_host": urlparse(str(base_url)).hostname,
            "model_requested": model_requested,
            "model_served": h.get("x-litellm-model-name"),
            "model_group": h.get("x-litellm-model-group"),
            "call_id": h.get("x-litellm-call-id"),
            "key_spend_usd": _num(h.get("x-litellm-key-spend")),
            "key_budget_usd": _num(h.get("x-litellm-key-max-budget")),
            "call_cost_usd": _num(h.get("x-litellm-response-cost")),
        })


def create(client, base_url: str, **kwargs):
    """messages.create through the gateway, keeping the proof headers. Returns the parsed message."""
    if not hasattr(getattr(client, "messages", None), "with_raw_response"):
        return client.messages.create(**kwargs)  # test doubles
    raw = client.messages.with_raw_response.create(**kwargs)
    try:
        record(raw.headers, kwargs.get("model", ""), base_url)
    except Exception:  # proof is best-effort, never break an answer
        pass
    return raw.parse()


def status(settings, make_client, check: bool = False) -> dict:
    global _last_check_t
    if check and settings.cloud_ai_configured and time.time() - _last_check_t > 60:
        _last_check_t = time.time()
        try:
            create(make_client(settings), settings.ai_base_url, model="claude-haiku", max_tokens=1,
                   messages=[{"role": "user", "content": "."}])
        except Exception as exc:
            with _lock:
                _last["error"] = type(exc).__name__
    with _lock:
        d = dict(_last)
        calls = _calls
    spend, budget = d.get("key_spend_usd"), d.get("key_budget_usd")
    left = round(budget - spend, 2) if spend is not None and budget is not None else None
    per_answer = 0.0025
    return {
        "cloud_ai_configured": bool(settings.cloud_ai_configured),
        "gateway_host": d.get("gateway_host") or urlparse(str(settings.ai_base_url or "")).hostname,
        "via_qovery": bool((d.get("gateway_host") or str(settings.ai_base_url or "")).find("qovery") >= 0),
        "model_requested": d.get("model_requested"),
        "model_served": d.get("model_served"),
        "provider": "Amazon Bedrock" if str(d.get("model_served") or "").startswith("bedrock/") else None,
        "last_call_id": d.get("call_id"),
        "last_call_at": d.get("t"),
        "last_call_cost_usd": d.get("call_cost_usd"),
        "calls_since_start": calls,
        "credits": {"spent_usd": spend, "budget_usd": budget, "left_usd": left,
                    "answers_left_estimate": int(left / per_answer) if left is not None else None,
                    "enough_for_demo": (left is not None and left > 1.0)},
        "error": d.get("error"),
    }
