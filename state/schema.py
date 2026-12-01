from typing import Literal, Optional, TypedDict


class SuperhirnState(TypedDict):
    # Inputs
    user_prompt: str
    task_type: Literal["audit", "new_project"]
    project_path: str
    models: dict  # {"orchestrator": ..., "coder": ..., "researcher": ...}

    # Owner: OrchestratorAgent
    plan: dict
    # Owner: OrchestratorAgent — deterministic Bestandsaufnahme (audit: Pflicht)
    inventory: Optional[dict]
    # Owner: OrchestratorAgent — files the coder may write (deepseek steps)
    plan_write_scope_files: list
    # Owner: Runtime — definition-of-done check at finish
    definition_of_done: Optional[dict]

    # Owner: ResearcherAgent (Gemini)
    research_output: Optional[dict]
    # Owner: OrchestratorAgent (verifier role)
    research_verdict: Optional[dict]

    # Owner: CoderAgent (DeepSeek)
    code_output: Optional[dict]
    # Owner: OrchestratorAgent (verifier role)
    code_verdict: Optional[dict]

    attempts_research: int
    attempts_code: int

    # Owner: OrchestratorAgent (records the human's decision)
    plan_approved: Optional[bool]
    write_approved: Optional[bool]
    human_feedback: Optional[str]

    # Owner: OrchestratorAgent
    final_report: Optional[str]
