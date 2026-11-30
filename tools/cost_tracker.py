# PLACEHOLDER RATES — not verified against current provider pricing pages.
# AGENT_ARCH.md Phase 4 only asks for "Tokens/Calls pro Lauf loggen"; these
# USD figures exist so estimate_cost_usd has *a* number to compute, not
# because they're confirmed current. Check the provider's pricing page and
# update this table before trusting estimated_cost_usd for real budgeting.
PRICING_PER_1K_TOKENS_USD = {
    "gemini": {"prompt": 0.00125, "completion": 0.005},
    "deepseek": {"prompt": 0.00027, "completion": 0.0011},
}


def estimate_cost_usd(provider: str, usage: dict) -> float:
    rates = PRICING_PER_1K_TOKENS_USD[provider]
    prompt_cost = (usage.get("prompt_tokens", 0) / 1000) * rates["prompt"]
    completion_cost = (usage.get("completion_tokens", 0) / 1000) * rates["completion"]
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
        totals["estimated_cost_usd"] += estimate_cost_usd(record["provider"], usage)
    return totals
