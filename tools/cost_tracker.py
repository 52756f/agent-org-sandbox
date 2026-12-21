# Model rates, USD per 1M tokens (input / output), re-verified 2026-12-21
# against the providers' own pricing pages — see the per-row notes below.
# gemini-4-carbon's promo rate ($2.00/$10.00) ended 2026-12-01; confirmed on
# https://cloud.google.com/vertex-ai/generative-ai/pricing (explicit date on
# the page) and https://aistudio.google.com/docs/pricing (current figure).
MODEL_PRICING_PER_1M_USD = {
    "gemini-4-carbon": {"input": 4.00, "output": 20.00},
    "gemini-4-neon": {"input": 3.00, "output": 15.00},
    "gemini-4-hydrogen": {"input": 1.50, "output": 7.50},
    "gemini-3.5-flash-lite": {"input": 0.30, "output": 2.50},
    # Promo through 2026-12-31; then $1.50 / $7.50 from 2027-01-01.
    "gemini-3.8-flash": {"input": 0.75, "output": 3.75},
    # Hugging Face Inference Providers / Together, standard serverless rate.
    "zai-org/GLM-5.3": {"input": 1.40, "output": 4.40},
    "zai-org/GLM-5.3:together": {"input": 1.40, "output": 4.40},
    "zai-org/GLM-5.3:featherless-ai": {"input": 1.40, "output": 4.40},
    # DeepSeek's own pricing page (https://api-docs.deepseek.com/quick_start/
    # pricing, re-checked 2026-12-21) bills by peak/off-peak and cache hit/miss
    # rather than a flat rate: deepseek-v4-pro cache-miss input is $0.66
    # (off-peak) / $1.32 (peak), output $1.98 (off-peak) / $3.96 (peak); cache
    # hits are far cheaper ($0.022-$0.044 input). For a budget *cap*
    # (AUTONOMOUS_MAX_COST_USD) the unsafe error direction is under-pricing —
    # that lets the cap trip too late — so v4-pro intentionally uses the
    # peak, cache-miss figures (the most expensive real case) as a flat
    # pessimistic estimate; deepseek-flash is consistent across sources at a
    # flat $0.14/$0.28 and kept as-is.
    "deepseek-v4-pro": {"input": 1.32, "output": 3.96},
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
