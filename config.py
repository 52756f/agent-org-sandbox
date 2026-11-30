import os

GOOGLE_MODEL = os.environ.get("GOOGLE_MODEL", "gemini-pro-latest")
DEEPSEEK_MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-v4-pro")
DEEPSEEK_MAX_TOKENS = int(os.environ.get("DEEPSEEK_MAX_TOKENS", "16384"))

MAX_RETRIES = 1  # retry once, then HITL (AGENT_ARCH.md VerifierAgent configuration)

GEMINI_TIMEOUT = 60  # seconds
DEEPSEEK_TIMEOUT = 90  # seconds — code generation takes longer

VERIFIER_PASS_THRESHOLD = 4  # Contract, Spec, Quality, Consistency — all must pass

MIN_RELEVANCE_SCORE = 0.70
REQUIRE_PATH_WHITELIST = True  # DeepSeek may never write outside project_path
