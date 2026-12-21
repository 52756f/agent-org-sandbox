from tools.cost_tracker import (
    MODEL_PRICING_PER_1M_USD,
    PROVIDER_FALLBACK_PER_1M_USD,
    accumulate,
    estimate_cost_usd,
)


def _million_tokens():
    return {"prompt_tokens": 1_000_000, "completion_tokens": 1_000_000, "total_tokens": 2_000_000}


def test_estimate_cost_uses_verified_model_rate():
    rates = MODEL_PRICING_PER_1M_USD["gemini-4-hydrogen"]

    cost = estimate_cost_usd("gemini", _million_tokens(), model="gemini-4-hydrogen")

    assert cost == rates["input"] + rates["output"]


def test_estimate_cost_falls_back_for_unknown_model():
    rates = PROVIDER_FALLBACK_PER_1M_USD["gemini"]

    cost = estimate_cost_usd("gemini", _million_tokens(), model="gemini-3.6-flash")

    assert cost == rates["input"] + rates["output"]


def test_estimate_cost_uses_huggingface_glm_rate():
    rates = MODEL_PRICING_PER_1M_USD["zai-org/GLM-5.3:featherless-ai"]

    cost = estimate_cost_usd(
        "huggingface",
        _million_tokens(),
        model="zai-org/GLM-5.3:featherless-ai",
    )

    assert cost == rates["input"] + rates["output"]


def test_estimate_cost_zero_for_zero_usage():
    usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    assert estimate_cost_usd("deepseek", usage, model="deepseek-v4-pro") == 0.0


def test_deepseek_v4_pro_has_a_verified_rate():
    assert "deepseek-v4-pro" in MODEL_PRICING_PER_1M_USD


def test_deepseek_flash_has_a_verified_rate():
    assert "deepseek-flash" in MODEL_PRICING_PER_1M_USD


def test_deepseek_v4_pro_rate_uses_the_pessimistic_reported_estimate():
    # DeepSeek bills by peak/off-peak and cache hit/miss rather than a flat
    # rate (api-docs.deepseek.com/quick_start/pricing, checked 2026-12-21);
    # for a budget *cap* the wrong error direction is to pick a cheaper
    # figure, since that would let AUTONOMOUS_MAX_COST_USD trip too late if
    # the real call lands on the more expensive case. So v4-pro uses the
    # peak, cache-miss rate ($1.32/$3.96) as its flat pessimistic estimate.
    rates = MODEL_PRICING_PER_1M_USD["deepseek-v4-pro"]
    assert rates == {"input": 1.32, "output": 3.96}


def test_gemini_4_carbon_rate_reflects_the_2026_12_01_price_increase():
    # cloud.google.com/vertex-ai/generative-ai/pricing states the promo rate
    # ($2.00/$10.00) applied only through 2026-11-30; it doubled to
    # $4.00/$20.00 from 2026-12-01 (confirmed on both Vertex AI and AI Studio
    # pricing pages, checked 2026-12-21). The old promo figure would under-
    # price this model by 2x.
    rates = MODEL_PRICING_PER_1M_USD["gemini-4-carbon"]
    assert rates == {"input": 4.00, "output": 20.00}


def test_deepseek_orchestrator_and_coder_are_not_priced_identically():
    orchestrator_rates = MODEL_PRICING_PER_1M_USD["deepseek-v4-pro"]
    coder_rates = MODEL_PRICING_PER_1M_USD["deepseek-flash"]
    assert orchestrator_rates != coder_rates
    assert orchestrator_rates["output"] > coder_rates["output"]


def test_accumulate_sums_tokens_and_cost_across_records():
    records = [
        {
            "provider": "gemini",
            "model": "gemini-4-hydrogen",
            "usage": {"prompt_tokens": 1_000_000, "completion_tokens": 0, "total_tokens": 1_000_000},
        },
        {
            "provider": "deepseek",
            "model": "deepseek-v4-pro",
            "usage": {"prompt_tokens": 500_000, "completion_tokens": 500_000, "total_tokens": 1_000_000},
        },
    ]

    totals = accumulate(records)

    assert totals["prompt_tokens"] == 1_500_000
    assert totals["completion_tokens"] == 500_000
    assert totals["total_tokens"] == 2_000_000
    expected = estimate_cost_usd(
        "gemini", records[0]["usage"], model="gemini-4-hydrogen"
    ) + estimate_cost_usd("deepseek", records[1]["usage"], model="deepseek-v4-pro")
    assert totals["estimated_cost_usd"] == expected
