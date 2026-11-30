import os


def call_gemini(detail_prompt: str, project_files: list[str], task_type: str, mock: bool = False) -> dict:
    """ResearcherAgent wrapper (AGENT_ARCH.md). Gemini gets its own read access to
    `project_files` and returns {findings: [...], summary: str}. Real calls need
    GOOGLE_API_KEY; mock=True returns deterministic data for pipeline testing.
    """
    if mock:
        return {
            "findings": [
                {
                    "topic": task_type,
                    "finding": f"Mock finding for: {detail_prompt[:60]}",
                    "source": "mock",
                    "relevance": "high",
                }
            ],
            "summary": f"Mock research summary covering {len(project_files)} file(s).",
        }

    api_key = os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("GOOGLE_API_KEY is not set — cannot call Gemini in non-mock mode")

    model = os.environ.get("GOOGLE_MODEL", "gemini-2.5-pro")
    raise NotImplementedError(
        f"Real Gemini API call not wired up yet (model={model}). "
        "Implement in Phase 4 of AGENT_ARCH.md's implementation order."
    )
