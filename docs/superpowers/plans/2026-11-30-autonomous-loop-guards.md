# Autonomous Loop Guards Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close two gaps found in a loop-guard review of Superhirn's autonomous runtime against a user-supplied checklist: (1) `--mode autonomous` has no deterministic escalation when the orchestrator repeatedly flags its own result as failing self-assessment — the only existing signal for contradictory agent results — and (2) nothing stops `delegate_coding` from targeting files outside the scope the human actually approved in the plan.

**Architecture:** Two independent, additive changes to `tools/agent_runtime.py` (plus one new `config.py` constant for the first), both built on mechanisms already present in the file — the orchestrator's own `assessment` field (produced every round today, never acted on) for the escalation guard, and the existing `plan`/`plan_approved` state plus `delegate_coding`'s existing `files` handling for the scope guard. No changes to `tools/pipeline.py`, `tools/orchestrator.py`, or `--mode pipeline`.

**Tech Stack:** Python 3.10+, stdlib only, pytest.

**Spec:** No separate spec document — derived from an in-conversation gap analysis against a user-supplied checklist of loop-guard requirements, cross-checked against `tools/agent_runtime.py` and `config.py` at commit `9178dac` (current `main`, 119 tests passing).

## Global Constraints

- Python 3.10+, stdlib only — no new third-party dependencies.
- Every new tunable constant lives in `config.py`, is overridable via an environment variable named `SUPERHIRN_*`, matching the existing autonomous-budget constants.
- Both run modes stay mockable with zero API keys; `mock=True` behavior is unchanged except where a task explicitly adds new mock-mode coverage.
- No existing public function's signature changes in a way that breaks an existing call site or test; this plan only adds a new `Budget`/`AgentState` field (with a default) and new, additive branches in existing functions.
- `python3 -m pytest -q` must stay fully green after every task (currently 119 passed).
- Both guards apply to `--mode autonomous` only — `--mode pipeline`'s existing retry-once-then-HITL and review flow are unchanged.

## Review Focus

- **A resumed session predating this plan breaks or gets spuriously blocked.** `--resume-session` loads old `sessions/*.json` files that have neither `plan_scope_files` nor an `assessment`-aware history. Task 2's `AgentState.from_dict` must default `plan_scope_files` to `[]` (guard inactive, same as a plan that never declared files) rather than erroring or blocking everything.
- **A plan that declares `files` on some steps but not others.** Task 2's scope computation must not crash on a step missing the `files` key — each step contributes `step.get("files") or []` to the union.
- **A model that's simply inconsistent in its JSON, not actually contradicting itself.** If `assessment` is missing or malformed on one round, Task 1's streak counter must not let that round "paper over" a real streak by resetting it after a missing assessment and still letting two non-consecutive failures combine into an abort — the guard fires only on *consecutive* explicit `pass: False` rounds.
- **Research scope creep is not the risk this is guarding against.** Task 2 intentionally gates only `delegate_coding` (what gets written), not `delegate_research` (read-only); a plan with a narrow coding scope must still let the orchestrator read whatever files it wants for investigation.
- **An orchestrator that legitimately needs a wider scope.** Task 2 must not be a dead end — resubmitting `submit_plan` with the wider file set and getting it (re-)approved must lift the block for exactly those files, without requiring a code change or env var.

---

### Task 1: Escalate on repeated failed self-assessment

**Files:**
- Modify: `config.py` (new constant near `AUTONOMOUS_MAX_IDENTICAL_ACTIONS`)
- Modify: `tools/agent_runtime.py` (`Budget` dataclass at `tools/agent_runtime.py:43-50`; `run_autonomous`'s loop at `tools/agent_runtime.py:678-734`)
- Test: `tests/test_agent_runtime.py`

**Interfaces:**
- Produces (`config.py`): `AUTONOMOUS_MAX_FAILED_ASSESSMENTS: int` (env `SUPERHIRN_MAX_FAILED_ASSESSMENTS`, default `2`).
- Produces (`tools/agent_runtime.py`): `Budget` gains a 7th field `max_failed_assessments: int = config.AUTONOMOUS_MAX_FAILED_ASSESSMENTS`.
- Changes (`run_autonomous`): a new `consecutive_failed_assessments = 0` counter, initialized alongside `last_key`/`repeated`/`consecutive_errors`. On every round, after the existing repeated-identical-action check and before `_execute_action` is called: read `assessment = decision.get("assessment")`; if `isinstance(assessment, dict) and assessment.get("pass") is False`, increment the counter; for every other case (missing, non-dict, or `pass` is anything other than exactly `False`), reset the counter to `0`. When the counter exceeds `budget.max_failed_assessments`, set `state.status = "aborted"` and `state.abort_reason` to a message naming the streak length and the last assessment's `reason`, then `break` — the same placement and style as the existing `repeated > budget.max_identical_actions` block, so the offending round is never executed or added to `state.history`.

- [ ] **Step 1: Write the failing tests**

```python
def test_repeated_failed_self_assessment_escalates_for_human_review(tmp_path):
    decisions = [
        {
            "thought": "r1",
            "assessment": {"pass": False, "reason": "Gemini and DeepSeek disagree on root cause"},
            "action": "delegate_research",
            "args": {"task": "one"},
        },
        {
            "thought": "r2",
            "assessment": {"pass": False, "reason": "still unresolved"},
            "action": "delegate_research",
            "args": {"task": "two"},
        },
        {
            "thought": "r3",
            "assessment": {"pass": False, "reason": "still unresolved"},
            "action": "delegate_research",
            "args": {"task": "three"},
        },
    ]

    state = _run(
        tmp_path,
        decisions,
        budget=Budget(max_agent_calls=10, max_iterations=10, max_identical_actions=10, max_failed_assessments=2),
    )

    assert state.status == "aborted"
    assert "failed self-assessment" in state.abort_reason
    assert "still unresolved" in state.abort_reason
    assert len(state.history) == 2


def test_missing_assessment_breaks_the_failed_assessment_streak(tmp_path):
    decisions = [
        {
            "thought": "r1",
            "assessment": {"pass": False, "reason": "x"},
            "action": "delegate_research",
            "args": {"task": "one"},
        },
        {"thought": "r2", "action": "delegate_research", "args": {"task": "two"}},  # no assessment at all
        {
            "thought": "r3",
            "assessment": {"pass": False, "reason": "y"},
            "action": "delegate_research",
            "args": {"task": "three"},
        },
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "partial"}},
    ]

    state = _run(
        tmp_path,
        decisions,
        budget=Budget(max_agent_calls=10, max_iterations=10, max_identical_actions=10, max_failed_assessments=2),
    )

    assert state.status == "done"  # the missing assessment in r2 reset the streak, so 2 never accumulated
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m pytest tests/test_agent_runtime.py -k failed_assessment -v`
Expected: both FAIL with `TypeError: Budget.__init__() got an unexpected keyword argument 'max_failed_assessments'` — the field doesn't exist yet.

- [ ] **Step 3: Add the constant, the `Budget` field, and the loop check**

Add `AUTONOMOUS_MAX_FAILED_ASSESSMENTS = int(os.environ.get("SUPERHIRN_MAX_FAILED_ASSESSMENTS", "2"))` to `config.py` next to `AUTONOMOUS_MAX_IDENTICAL_ACTIONS`. Add the `max_failed_assessments` field to `Budget`. In `run_autonomous`, add `consecutive_failed_assessments = 0` next to the other counters, and add the check described in Interfaces right after the existing `if repeated > budget.max_identical_actions: ... break` block, before the `try: observation = _execute_action(...)` line.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest tests/test_agent_runtime.py -v`
Expected: PASS, including every pre-existing test in the file (none of them set a failing `assessment.pass`, so the new counter never fires for them).

- [ ] **Step 5: Run full suite**

Run: `python3 -m pytest -q`
Expected: `119 passed` → `121 passed`.

- [ ] **Step 6: Commit**

```bash
git add config.py tools/agent_runtime.py tests/test_agent_runtime.py
git commit -m "feat: escalate when the orchestrator repeatedly fails its own self-assessment"
```

---

### Task 2: Guard against delegate_coding expanding scope beyond the approved plan

**Files:**
- Modify: `tools/agent_runtime.py` (`AgentState` dataclass, `to_dict`/`from_dict` at `tools/agent_runtime.py:72-159`; `_decision_prompt`'s tool list at `tools/agent_runtime.py:329`; `_execute_action`'s `submit_plan` branch at `tools/agent_runtime.py:541-564` and `delegate_coding` branch at `tools/agent_runtime.py:478-519`)
- Test: `tests/test_agent_runtime.py`

**Interfaces:**
- Produces (`AgentState`): new field `plan_scope_files: list[str] = field(default_factory=list)` — the deduplicated union of every `files` list declared across the currently-approved plan's steps. Empty when the plan declares no files anywhere, in which case the guard below is inactive (backward compatible with today's plans, which don't declare file scope at all).
- Changes (`to_dict`/`from_dict`): `plan_scope_files` round-trips like every other field; `from_dict` defaults it to `[]` when the key is absent from older session JSON.
- Changes (`_execute_action`, `submit_plan` branch): right after `state.plan = final_plan`, compute `state.plan_scope_files` as the deduplicated union of `step.get("files") or []` for every `step` in `final_plan["steps"]` (replacing, not merging with, any previous value — a freshly (re-)approved plan is the new authoritative scope).
- Changes (`_execute_action`, `delegate_coding` branch): right after the existing `files = args.get("files") or state.project_files` line, if `state.plan_scope_files` is non-empty, compute `outside = [f for f in files if f not in state.plan_scope_files]`; if `outside` is non-empty, return `{"error": "scope_expansion_blocked", "files_outside_plan": outside, "hint": "call submit_plan again with these files included, or narrow args.files to the approved plan's scope"}` instead of calling `run_code_step` (and without appending anything to `state.patches`).
- Changes (`_decision_prompt`): the `submit_plan` line in the `WERKZEUGE` tool list gains `"files": [str]` per step in the JSON schema shown to the model, e.g. `"steps": [{{"step": int, "agent": "gemini"|"deepseek", "goal": str, "detail_prompt": str, "files": [str]}}]`, so the orchestrator is told how to declare scope.

- [ ] **Step 1: Write the failing tests**

```python
def test_delegate_coding_blocked_when_file_outside_approved_plan_scope(tmp_path):
    decisions = [
        {
            "thought": "plan",
            "action": "submit_plan",
            "args": {
                "plan": {
                    "summary": "fix app.py only",
                    "steps": [
                        {"step": 1, "agent": "deepseek", "goal": "fix", "detail_prompt": "f", "files": ["app.py"]},
                    ],
                }
            },
        },
        {"thought": "scope creep", "action": "delegate_coding", "args": {"task": "fix", "files": ["other.py"]}},
        {"thought": "done", "action": "finish", "args": {"report": "blocked", "outcome": "blocked"}},
    ]

    state = _run(tmp_path, decisions)

    assert state.history[1]["result"]["error"] == "scope_expansion_blocked"
    assert state.history[1]["result"]["files_outside_plan"] == ["other.py"]
    assert state.patches == []


def test_delegate_coding_allowed_within_approved_plan_scope(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "run_code_step", _coding)
    decisions = [
        {
            "thought": "plan",
            "action": "submit_plan",
            "args": {
                "plan": {
                    "summary": "fix app.py",
                    "steps": [
                        {"step": 1, "agent": "deepseek", "goal": "fix", "detail_prompt": "f", "files": ["app.py"]},
                    ],
                }
            },
        },
        {"thought": "code", "action": "delegate_coding", "args": {"task": "fix", "files": ["app.py"]}},
        {"thought": "write", "action": "submit_changes", "args": {}},
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "solved"}},
    ]

    state = _run(tmp_path, decisions)

    assert "error" not in state.history[1]["result"]
    assert state.applied_patches == [0]


def test_resubmitting_plan_with_wider_scope_lifts_the_block(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "run_code_step", _coding)
    decisions = [
        {
            "thought": "plan v1",
            "action": "submit_plan",
            "args": {
                "plan": {
                    "summary": "fix app.py only",
                    "steps": [
                        {"step": 1, "agent": "deepseek", "goal": "fix", "detail_prompt": "f", "files": ["app.py"]},
                    ],
                }
            },
        },
        {
            "thought": "scope creep",
            "action": "delegate_coding",
            "args": {"task": "fix", "files": ["app.py", "other.py"]},
        },
        {
            "thought": "plan v2",
            "action": "submit_plan",
            "args": {
                "plan": {
                    "summary": "fix app.py and other.py",
                    "steps": [
                        {
                            "step": 1,
                            "agent": "deepseek",
                            "goal": "fix",
                            "detail_prompt": "f",
                            "files": ["app.py", "other.py"],
                        },
                    ],
                }
            },
        },
        {"thought": "code", "action": "delegate_coding", "args": {"task": "fix", "files": ["app.py", "other.py"]}},
        {"thought": "write", "action": "submit_changes", "args": {}},
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "solved"}},
    ]

    state = _run(tmp_path, decisions)

    assert state.history[1]["result"]["error"] == "scope_expansion_blocked"
    assert "error" not in state.history[3]["result"]
    assert state.applied_patches == [0]


def test_plan_scope_is_the_union_of_files_across_all_steps(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "run_code_step", _coding)
    decisions = [
        {
            "thought": "plan",
            "action": "submit_plan",
            "args": {
                "plan": {
                    "summary": "two steps, one without declared files",
                    "steps": [
                        {"step": 1, "agent": "gemini", "goal": "research", "detail_prompt": "r"},
                        {
                            "step": 2,
                            "agent": "deepseek",
                            "goal": "fix",
                            "detail_prompt": "f",
                            "files": ["a.py", "b.py"],
                        },
                    ],
                }
            },
        },
        {"thought": "code", "action": "delegate_coding", "args": {"task": "fix", "files": ["b.py"]}},
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "solved"}},
    ]

    state = _run(tmp_path, decisions)

    assert "error" not in state.history[1]["result"]


def test_delegate_research_is_not_restricted_by_plan_scope(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "run_research_step", _research)
    decisions = [
        {
            "thought": "plan",
            "action": "submit_plan",
            "args": {
                "plan": {
                    "summary": "fix app.py only",
                    "steps": [
                        {"step": 1, "agent": "deepseek", "goal": "fix", "detail_prompt": "f", "files": ["app.py"]},
                    ],
                }
            },
        },
        {
            "thought": "look elsewhere",
            "action": "delegate_research",
            "args": {"task": "investigate", "files": ["unrelated.py"]},
        },
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "solved"}},
    ]

    state = _run(tmp_path, decisions)

    assert "error" not in state.history[1]["result"]


def test_resumed_session_without_plan_scope_files_leaves_guard_inactive(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("x = 1\n")
    state = runtime.AgentState.from_dict(
        {
            "user_prompt": "fix",
            "task_type": "audit",
            "project_path": str(project),
            "project_files": ["app.py"],
            "plan": {"summary": "p", "steps": [{"step": 1, "agent": "deepseek", "goal": "fix"}]},
            "plan_approved": True,
            # no "plan_scope_files" key at all — simulates a session JSON from before this plan
        },
        {"app.py": "x = 1\n"},
    )

    assert state.plan_scope_files == []
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m pytest tests/test_agent_runtime.py -k "scope or resumed" -v`
Expected: three FAIL for the reason the guard doesn't exist yet — `test_delegate_coding_blocked_when_file_outside_approved_plan_scope` (no error is returned, since nothing blocks the call), `test_resubmitting_plan_with_wider_scope_lifts_the_block`'s first assertion (same reason), and `test_resumed_session_without_plan_scope_files_leaves_guard_inactive` (`AttributeError: 'AgentState' object has no attribute 'plan_scope_files'` — the field doesn't exist on `AgentState` at all yet). The other three (`test_delegate_coding_allowed_within_approved_plan_scope`, `test_plan_scope_is_the_union_of_files_across_all_steps`, `test_delegate_research_is_not_restricted_by_plan_scope`) already pass trivially today, since nothing blocks anything yet — no regression risk to check for, but run them to confirm the baseline before changing anything, same as the other two in the suite.

- [ ] **Step 3: Implement the scope guard**

Add the `plan_scope_files` field to `AgentState` and round-trip it in `to_dict`/`from_dict` as described in Interfaces. In the `submit_plan` branch of `_execute_action`, compute and set `state.plan_scope_files` right after `state.plan = final_plan`. In the `delegate_coding` branch, add the `outside`-files check right after the `files = args.get("files") or state.project_files` line, returning the `scope_expansion_blocked` error before any call to `run_code_step`. Add `"files": [str]` to the `submit_plan` schema shown in `_decision_prompt`'s `WERKZEUGE` list.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest tests/test_agent_runtime.py -v`
Expected: PASS, including every pre-existing test in the file — in particular `test_full_flow_research_plan_coding_write_finish` and the other tests using `_plan_action()` (whose steps declare no `files` key at all) must still succeed unmodified, proving the guard stays inactive for plans that don't declare scope.

- [ ] **Step 5: Run full suite**

Run: `python3 -m pytest -q`
Expected: `121 passed` → `127 passed` (6 new tests).

- [ ] **Step 6: Commit**

```bash
git add tools/agent_runtime.py tests/test_agent_runtime.py
git commit -m "feat: block delegate_coding from targeting files outside the approved plan's scope"
```
