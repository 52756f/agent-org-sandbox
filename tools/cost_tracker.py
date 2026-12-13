# Model rates, USD per 1M tokens (input / output), as of 2026-11-30. Not all
# verified against a live pricing page — see the per-row notes below.
# gemini-4-carbon's input/output prices are a promo valid through 2026-11-30;
# verify the post-promo rate before relying on it for budgeting.
MODEL_PRICING_PER_1M_USD = {
    "gemini-4-carbon": {"input": 2.00, "output": 10.00},
    "gemini-4-neon": {"input": 3.00, "output": 15.00},
    "gemini-4-hydrogen": {"input": 1.50, "output": 7.50},
    "gemini-3.5-flash-lite": {"input": 0.30, "output": 2.50},
    # Promo through 2026-12-31; then $1.50 / $7.50 from 2027-01-01.
    "gemini-3.8-flash": {"input": 0.75, "output": 3.75},
    # Hugging Face Inference Providers / Together, standard serverless rate.
    "zai-org/GLM-5.3": {"input": 1.40, "output": 4.40},
    "zai-org/GLM-5.3:together": {"input": 1.40, "output": 4.40},
    "zai-org/GLM-5.3:featherless-ai": {"input": 1.40, "output": 4.40},
    # DeepSeek pricing-page snapshots conflict on these two: deepseek-flash is
    # consistent across sources ($0.14/$0.28), but deepseek-v4-pro has been
    # reported anywhere from $0.435/$0.87 (permanent price-cut rate) to
    # $1.74/$3.48 (pre-cut rate) depending on promo timing. For a budget *cap*
    # (AUTONOMOUS_MAX_COST_USD) the unsafe error direction is under-pricing —
    # that lets the cap trip too late — so v4-pro intentionally uses the
    # higher, pessimistic figure until re-verified against
    # https://api-docs.deepseek.com/quick_start/pricing.
    "deepseek-v4-pro": {"input": 1.74, "output": 3.48},
    "deepseek-flash": {"input": 0.14, "output": 0.28},
}

# Fallbacks for models without a verified row above. Still approximate — keep
# the verified table current, especially when switching providers.
PROVIDER_FALLBACK_PER_1M_USD = {
    "gemini": {"input": 1.50, "output": 7.50},
    "huggingface": {"input": 1.40, "output": 4.40},
    "deepseek": {"input": 0.27, "output": 1.10},
    # claude_console never reports real token counts (see
    # tools.usage.normalize_claude_console_usage) — prompt/completion tokens
    # are always 0, so this rate never actually multiplies anything. It only
    # needs to exist so rates_for() doesn't KeyError for this provider.
    "claude_console": {"input": 0.0, "output": 0.0},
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
    """records: [{"provider": str, "usage": {...}}, ...] — one per worker call
    in a /superhirn run.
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
