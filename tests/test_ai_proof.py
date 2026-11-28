from backend import ai_proof
from backend.config import Settings


def test_status_reports_gateway_model_and_credits():
    ai_proof.record({"x-litellm-model-name": "bedrock/eu.anthropic.claude-sonnet-5-5",
                     "x-litellm-key-spend": "0.53", "x-litellm-key-max-budget": "30.0",
                     "x-litellm-call-id": "abc", "x-litellm-response-cost": "0.002"},
                    "claude-sonnet", "https://ze800a795-zaa24ca99-gtw.qovery.dev")
    s = Settings(app_env="test", ai_base_url="https://x-gtw.qovery.dev", ai_key="sk-SECRET-TEST-KEY", ai_model="claude-sonnet", enable_cloud_ai=False)
    st = ai_proof.status(s, None, check=False)
    assert st["via_qovery"] and st["provider"] == "Amazon Bedrock"
    assert st["model_served"].startswith("bedrock/") and st["credits"]["left_usd"] == 29.47
    assert st["credits"]["enough_for_demo"] and "sk-SECRET-TEST-KEY" not in str(st)
