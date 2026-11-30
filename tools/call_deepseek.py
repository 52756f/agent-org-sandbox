import os


def call_deepseek(
    detail_prompt: str,
    research_findings: dict | None,
    project_files: list[str],
    project_path: str,
    mock: bool = False,
) -> dict:
    """CoderAgent wrapper (AGENT_ARCH.md). DeepSeek proposes changes but never writes
    them itself here — `write_executed` is always False from this call; actual writes
    happen only through tools.apply_changes after HITL Checkpoint 2 approves them.
    """
    if mock:
        target = project_files[0] if project_files else "app/new_file.py"
        return {
            "proposed_changes": [
                {
                    "file": f"{project_path.rstrip('/')}/{target}",
                    "action": "modify",
                    "diff_or_content": f"# mock fix for: {detail_prompt[:60]}\n",
                }
            ],
            "write_executed": False,
        }

    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        raise RuntimeError("DEEPSEEK_API_KEY is not set — cannot call DeepSeek in non-mock mode")

    raise NotImplementedError(
        "Real DeepSeek API call not wired up yet. "
        "Implement in Phase 4 of AGENT_ARCH.md's implementation order."
    )
