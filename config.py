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
DEEPSEEK_MAX_TOKENS = int(os.environ.get("DEEPSEEK_MAX_TOKENS", "16384"))


def google_model_for(task_type: str) -> str:
    if GOOGLE_MODEL:
        return GOOGLE_MODEL
    return GOOGLE_MODEL_BY_TASK.get(task_type, GOOGLE_MODEL_FALLBACK)

MAX_RETRIES = 1  # retry once, then HITL (AGENT_ARCH.md VerifierAgent configuration)

GEMINI_TIMEOUT = 60  # seconds
DEEPSEEK_TIMEOUT = 90  # seconds — code generation takes longer

VERIFIER_PASS_THRESHOLD = 4  # Contract, Spec, Quality, Consistency — all must pass

MIN_RELEVANCE_SCORE = 0.70
REQUIRE_PATH_WHITELIST = True  # DeepSeek may never write outside project_path
