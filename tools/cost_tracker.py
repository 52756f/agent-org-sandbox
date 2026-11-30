# Verified model rates, USD per 1M tokens (input / output), as of 2026-11-30.
# gemini-4-carbon's input/output prices are a promo valid through 2026-11-30;
# verify the post-promo rate before relying on it for budgeting.
MODEL_PRICING_PER_1M_USD = {
    "gemini-4-carbon": {"input": 2.00, "output": 10.00},
    "gemini-4-neon": {"input": 3.00, "output": 15.00},
    "gemini-4-hydrogen": {"input": 1.50, "output": 7.50},
    "gemini-3.5-flash-lite": {"input": 0.30, "output": 2.50},
    # DeepSeek pricing-page snapshots conflict on these two: deepseek-flash is
    # consistent across sources, but deepseek-v4-pro has been reported anywhere
    # from $0.435/$0.87 (permanent price-cut rate) to $1.74/$3.48 (pre-cut rate)
    # depending on promo timing. Re-verify against
    # https://api-docs.deepseek.com/quick_start/pricing before relying on these
    # for strict budget enforcement.
    "deepseek-v4-pro": {"input": 0.435, "output": 0.87},
    "deepseek-flash": {"input": 0.14, "output": 0.28},
}

# Fallbacks for models without a verified row above. Still approximate — keep
# the verified table current, especially when switching providers.
PROVIDER_FALLBACK_PER_1M_USD = {
    "gemini": {"input": 1.50, "output": 7.50},
    "deepseek": {"input": 0.27, "output": 1.10},
}


def rates_for(provider: str, model: str | None = None) -> dict:
    if model and model in MODEL_PRICING_PER_1M_USD:
        return MODEL_PRICING_PER_1M_USD[model]
    return PROVIDER_FALLBACK_PER_1M_USD[provider]


def estimate_cost_usd(provider: str, usage: dict, model: str | None = None) -> float:
    rates = rates_for(provider, model)
    prompt_cost = (usage.get("prompt_tokens", 0) / 1_000_000) * rates["input"]
    completion_cost = (usage.get("completion_tokens", 0) / 1_000_000) * rates["output"]
    return prompt_cost + completion_cost


def accumulate(records: list[dict]) -> dict:
    """records: [{"provider": "gemini"|"deepseek", "usage": {...}}, ...] — one
    per call_gemini/call_deepseek invocation in a /superhirn run.
    """
    totals = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "estimated_cost_usd": 0.0}
    for record in records:
        usage = record["usage"]
        totals["prompt_tokens"] += usage.get("prompt_tokens", 0)
        totals["completion_tokens"] += usage.get("completion_tokens", 0)
        totals["total_tokens"] += usage.get("total_tokens", 0)
        totals["estimated_cost_usd"] += estimate_cost_usd(
            record["provider"], usage, record.get("model")
        )
    return totals
