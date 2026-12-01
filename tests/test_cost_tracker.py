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
    # Pricing-page snapshots conflict ($0.435/$0.87 vs $1.74/$3.48 for v4-pro);
    # for a budget *cap* the wrong error direction is to pick the cheaper
    # figure, since that would let AUTONOMOUS_MAX_COST_USD trip too late if
    # the real rate turns out to be the higher one.
    rates = MODEL_PRICING_PER_1M_USD["deepseek-v4-pro"]
    assert rates == {"input": 1.74, "output": 3.48}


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
