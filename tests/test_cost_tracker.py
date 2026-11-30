from tools.cost_tracker import PRICING_PER_1K_TOKENS_USD, accumulate, estimate_cost_usd


def test_estimate_cost_matches_the_declared_rate_table():
    usage = {"prompt_tokens": 1000, "completion_tokens": 1000, "total_tokens": 2000}
    rates = PRICING_PER_1K_TOKENS_USD["gemini"]

    cost = estimate_cost_usd("gemini", usage)

    assert cost == rates["prompt"] + rates["completion"]


def test_estimate_cost_zero_for_zero_usage():
    assert estimate_cost_usd("deepseek", {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}) == 0.0


def test_accumulate_sums_tokens_and_cost_across_records():
    records = [
        {"provider": "gemini", "usage": {"prompt_tokens": 1000, "completion_tokens": 0, "total_tokens": 1000}},
        {"provider": "deepseek", "usage": {"prompt_tokens": 500, "completion_tokens": 500, "total_tokens": 1000}},
    ]

    totals = accumulate(records)

    assert totals["prompt_tokens"] == 1500
    assert totals["completion_tokens"] == 500
    assert totals["total_tokens"] == 2000
    expected_cost = estimate_cost_usd("gemini", records[0]["usage"]) + estimate_cost_usd("deepseek", records[1]["usage"])
    assert totals["estimated_cost_usd"] == expected_cost
