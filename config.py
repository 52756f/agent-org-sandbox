import os

# Researcher provider. Hugging Face is the default; Gemini remains available
# as an explicit fallback for existing installations.
RESEARCHER_PROVIDER = os.environ.get(
    "SUPERHIRN_RESEARCHER_PROVIDER", "huggingface"
).strip().lower()

# Optional automatic failover: if the primary researcher call raises, retry
# once with this provider before giving up. Unset by default (no behavior
# change for installations that never configured this) — set to "gemini" or
# "huggingface" to enable; must differ from RESEARCHER_PROVIDER to take effect.
RESEARCHER_FALLBACK_PROVIDER = (
    os.environ.get("SUPERHIRN_RESEARCHER_FALLBACK_PROVIDER", "").strip().lower()
    or None
)

# Hugging Face Inference Providers (OpenAI-compatible router). ":featherless-ai"
# stopped being a valid provider for this model (HTTP 400 "not supported by
# provider 'featherless-ai'", found 2026-12-19) — ":fastest" lets the router
# auto-pick a working, fast provider instead (confirmed working, user 2026-12-19).
HUGGINGFACE_MODEL = (
    os.environ.get("HUGGINGFACE_MODEL")
    or os.environ.get("HF_MODEL")
    or None
)
HUGGINGFACE_MODEL_BY_TASK = {
    "audit": os.environ.get(
        "HUGGINGFACE_MODEL_AUDIT", "zai-org/GLM-5.3:fastest"
    ),
    "new_project": os.environ.get(
        "HUGGINGFACE_MODEL_NEW_PROJECT", "zai-org/GLM-5.3:fastest"
    ),
}
HUGGINGFACE_MODEL_FALLBACK = os.environ.get(
    "HUGGINGFACE_MODEL_FALLBACK", "zai-org/GLM-5.3:fastest"
)
HUGGINGFACE_API_URL = os.environ.get(
    "HUGGINGFACE_API_URL", "https://router.huggingface.co/v1/chat/completions"
)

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

# Role-based DeepSeek routing. The top-level orchestrator plans, reviews and
# writes the final report; the coder only implements. Keeping the coder on the
# cheaper/faster model is the main cost lever of this architecture.
DEEPSEEK_ORCHESTRATOR_MODEL = os.environ.get(
    "DEEPSEEK_ORCHESTRATOR_MODEL", "deepseek-v4-pro"
)
DEEPSEEK_CODER_MODEL = (
    os.environ.get("DEEPSEEK_CODER_MODEL")
    or os.environ.get("DEEPSEEK_MODEL")  # legacy override
    or "deepseek-flash"
)
# Backwards-compatible alias: DEEPSEEK_MODEL always means the coder model.
DEEPSEEK_MODEL = DEEPSEEK_CODER_MODEL
# Full-file replacement of a 3k-line Go file needs well over 16k output tokens;
# 64k covers that, and call_deepseek doubles up to the ceiling on truncation.
DEEPSEEK_MAX_TOKENS = int(os.environ.get("DEEPSEEK_MAX_TOKENS", "65536"))
DEEPSEEK_MAX_TOKENS_CEILING = int(os.environ.get("DEEPSEEK_MAX_TOKENS_CEILING", "131072"))

# The orchestrator sees file contents for planning/reviewing, but sending the
# full 400k-char context to the expensive top model would defeat the cost win.
# Workers still receive the complete context via tools/context.py.
ORCHESTRATOR_CONTEXT_MAX_CHARS = int(
    os.environ.get("ORCHESTRATOR_CONTEXT_MAX_CHARS", "60000")
)
# A single full-file change can exceed the planning cap; reviews get more room
# but still a hard bound so one runaway output cannot blow up the bill.
ORCHESTRATOR_REVIEW_MAX_CHARS = int(
    os.environ.get("ORCHESTRATOR_REVIEW_MAX_CHARS", "120000")
)

# Orchestrator provider switch. "deepseek" (default) is the HTTP-API role
# routing above. "claude_console" hands plan/review/report prompts to the
# Claude Code agent running in the same console via local request/response
# files instead of an API call — no ANTHROPIC_API_KEY involved.
ORCHESTRATOR_PROVIDER = os.environ.get(
    "SUPERHIRN_ORCHESTRATOR_PROVIDER", "deepseek"
).strip().lower()

CLAUDE_CONSOLE_DIR = os.environ.get(
    "SUPERHIRN_CLAUDE_CONSOLE_DIR", "sessions/claude_console"
)
# How long to wait for a human/agent to answer a request file before giving up.
CLAUDE_CONSOLE_TIMEOUT_SECONDS = int(
    os.environ.get("SUPERHIRN_CLAUDE_CONSOLE_TIMEOUT_SECONDS", "1800")
)
CLAUDE_CONSOLE_POLL_SECONDS = float(
    os.environ.get("SUPERHIRN_CLAUDE_CONSOLE_POLL_SECONDS", "2")
)


def orchestrator_provider() -> str:
    return ORCHESTRATOR_PROVIDER

# Autonomous runtime guards (tools/agent_runtime.py). The orchestrator decides
# dynamically, but these hard limits stop runaway loops and spend.
AUTONOMOUS_MAX_ITERATIONS = int(os.environ.get("SUPERHIRN_MAX_ITERATIONS", "20"))
AUTONOMOUS_MAX_AGENT_CALLS = int(os.environ.get("SUPERHIRN_MAX_AGENT_CALLS", "12"))
AUTONOMOUS_MAX_COST_USD = float(os.environ.get("SUPERHIRN_MAX_COST_USD", "2.00"))
AUTONOMOUS_MAX_RUNTIME_SECONDS = int(
    os.environ.get("SUPERHIRN_MAX_RUNTIME_SECONDS", "1800")
)
AUTONOMOUS_MAX_IDENTICAL_ACTIONS = int(
    os.environ.get("SUPERHIRN_MAX_IDENTICAL_ACTIONS", "2")
)
AUTONOMOUS_MAX_FAILED_ASSESSMENTS = int(
    os.environ.get("SUPERHIRN_MAX_FAILED_ASSESSMENTS", "2")
)
AUTONOMOUS_MAX_PLAN_REJECTIONS = int(
    os.environ.get("SUPERHIRN_MAX_PLAN_REJECTIONS", "3")
)


def researcher_provider() -> str:
    return RESEARCHER_PROVIDER


def researcher_fallback_provider() -> str | None:
    return RESEARCHER_FALLBACK_PROVIDER


def researcher_provider_label() -> str:
    return "Hugging Face" if researcher_provider() == "huggingface" else "Gemini"


def researcher_api_key_env() -> str:
    if researcher_provider() == "huggingface":
        return "HF_TOKEN"
    if researcher_provider() == "gemini":
        return "GOOGLE_API_KEY"
    raise ValueError(
        f"Unknown researcher provider {researcher_provider()!r}; "
        "set SUPERHIRN_RESEARCHER_PROVIDER to 'huggingface' or 'gemini'"
    )


def huggingface_model_for(task_type: str) -> str:
    if HUGGINGFACE_MODEL:
        return HUGGINGFACE_MODEL
    return HUGGINGFACE_MODEL_BY_TASK.get(task_type, HUGGINGFACE_MODEL_FALLBACK)


def google_model_for(task_type: str) -> str:
    if GOOGLE_MODEL:
        return GOOGLE_MODEL
    return GOOGLE_MODEL_BY_TASK.get(task_type, GOOGLE_MODEL_FALLBACK)


def researcher_model_for(task_type: str) -> str:
    if researcher_provider() == "huggingface":
        return huggingface_model_for(task_type)
    if researcher_provider() == "gemini":
        return google_model_for(task_type)
    raise ValueError(
        f"Unknown researcher provider {researcher_provider()!r}; "
        "set SUPERHIRN_RESEARCHER_PROVIDER to 'huggingface' or 'gemini'"
    )


MAX_RETRIES = 1  # retry once, then HITL (AGENT_ARCH.md VerifierAgent configuration)

API_RETRY_MAX_ATTEMPTS = int(os.environ.get("SUPERHIRN_RETRY_MAX_ATTEMPTS", "3"))
API_RETRY_BASE_DELAY_SECONDS = float(os.environ.get("SUPERHIRN_RETRY_BASE_DELAY_SECONDS", "1.0"))

HUGGINGFACE_TIMEOUT = int(os.environ.get("HUGGINGFACE_TIMEOUT", "300"))
GEMINI_TIMEOUT = 180  # seconds — high-thinking Pro models can be slow on large context
DEEPSEEK_TIMEOUT = 300  # seconds — full-file output for large files takes minutes

VERIFIER_PASS_THRESHOLD = 4  # Contract, Spec, Quality, Consistency — all must pass

SCOPE_DRIFT_WARN_RATIO = float(os.environ.get("SUPERHIRN_SCOPE_DRIFT_WARN_RATIO", "0.5"))
SCOPE_DRIFT_MIN_LINES = int(os.environ.get("SUPERHIRN_SCOPE_DRIFT_MIN_LINES", "5"))

# MCP bridge. Results are capped in chars before they enter a model prompt;
# the timeout bounds how long one local MCP tool call may take.
MCP_TOOL_TIMEOUT_SECONDS = int(os.environ.get("SUPERHIRN_MCP_TOOL_TIMEOUT_SECONDS", "60"))
MCP_TOOL_RESULT_MAX_CHARS = int(os.environ.get("SUPERHIRN_MCP_RESULT_MAX_CHARS", "12000"))
WORKER_TOOL_MAX_ROUNDS = int(os.environ.get("SUPERHIRN_WORKER_TOOL_MAX_ROUNDS", "8"))
