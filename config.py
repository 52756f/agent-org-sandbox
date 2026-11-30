import os

# Optional global override. When unset, the researcher model is routed by task:
# audits need deep verification (Carbon), new projects need multi-file reasoning
# (Neon), everything else falls back to the fast/cost-efficient Hydrogen.
GOOGLE_MODEL = os.environ.get("GOOGLE_MODEL") or None
GOOGLE_MODEL_BY_TASK = {
    "audit": os.environ.get("GOOGLE_MODEL_AUDIT", "gemini-4-carbon"),
    "new_project": os.environ.get("GOOGLE_MODEL_NEW_PROJECT", "gemini-4-neon"),
}
GOOGLE_MODEL_FALLBACK = os.environ.get("GOOGLE_MODEL_FALLBACK", "gemini-4-hydrogen")
GOOGLE_THINKING_LEVEL = os.environ.get("GOOGLE_THINKING_LEVEL", "high")
DEEPSEEK_MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-v4-pro")
# Full-file replacement of a 3k-line Go file needs well over 16k output tokens;
# 64k covers that, and call_deepseek doubles up to the ceiling on truncation.
DEEPSEEK_MAX_TOKENS = int(os.environ.get("DEEPSEEK_MAX_TOKENS", "65536"))
DEEPSEEK_MAX_TOKENS_CEILING = int(os.environ.get("DEEPSEEK_MAX_TOKENS_CEILING", "131072"))


def google_model_for(task_type: str) -> str:
    if GOOGLE_MODEL:
        return GOOGLE_MODEL
    return GOOGLE_MODEL_BY_TASK.get(task_type, GOOGLE_MODEL_FALLBACK)

MAX_RETRIES = 1  # retry once, then HITL (AGENT_ARCH.md VerifierAgent configuration)

GEMINI_TIMEOUT = 180  # seconds — high-thinking Pro models can be slow on large context
DEEPSEEK_TIMEOUT = 300  # seconds — full-file output for large files takes minutes

VERIFIER_PASS_THRESHOLD = 4  # Contract, Spec, Quality, Consistency — all must pass

MIN_RELEVANCE_SCORE = 0.70
REQUIRE_PATH_WHITELIST = True  # DeepSeek may never write outside project_path
