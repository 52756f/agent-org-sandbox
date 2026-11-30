# Superhirn Review Fixes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix the concrete, scoped issues surfaced by an architecture review of Superhirn's loop budgets, timeouts, tool surface, and full-file coder design — without changing the overall pipeline/autonomous architecture.

**Architecture:** Six independent, same-size-or-smaller changes layered onto the existing `tools/` modules: two correctness/consistency fixes in the cost and config layers, one new read-only tool in the autonomous runtime's existing tool protocol, and two defense-in-depth additions (coder prompt + contract check) against out-of-scope full-file rewrites. No existing public function signature changes in an incompatible way; no new third-party dependencies.

**Tech Stack:** Python 3.10+, stdlib only (`difflib`, `re`), pytest.

**Spec:** No separate spec document — this plan is derived directly from an in-conversation architecture review of this repository's loop guards (`config.py`, `tools/agent_runtime.py`), timeouts (`tools/retry.py`), tool surface (`tools/agent_runtime.py`), and the full-file coder design (`tools/call_deepseek.py`, `tools/pipeline.py`, `tools/apply_changes.py`), grounded in `AGENT_ARCH.md` and the code at HEAD prior to this plan.

## Global Constraints

- Python 3.10+ (`dict | None` syntax already used throughout).
- Stdlib only — no new third-party dependencies (per `howto/README.md`: "Keine weiteren Pakete nötig für den Betrieb selbst").
- Every new or changed behavior must work fully with `mock=True` and zero API keys, matching every existing test in `tests/`.
- Every new tunable constant must live in `config.py`, be overridable via an environment variable, and follow the existing naming convention (`SUPERHIRN_*` for runtime guards, bare names for others — match whichever existing constant it's closest to).
- No existing public function's signature changes in a way that breaks an existing call site or test; this plan only adds parameters with safe defaults, adds new functions, or changes internal literals/logic behind an unchanged signature.
- `python3 -m pytest -q` must stay fully green after every task (currently 119 passed).

## Review Focus

- **Cost-budget miscalibration:** `AUTONOMOUS_MAX_COST_USD` prices the expensive orchestrator model and the cheap coder model identically today because neither has a verified `cost_tracker.py` row — a run could silently blow past the intended budget shape. Task 1's test proves the two roles now carry different verified rates.
- **Unresponsive incident tuning:** `call_with_backoff`'s attempt count and delay are hardcoded, not env-overridable like every other timing constant — during a real provider incident, nobody can tune retry behavior without a code change. Task 2's test proves `config.API_RETRY_MAX_ATTEMPTS` actually changes behavior.
- **Misleading dead config:** `MIN_RELEVANCE_SCORE` and `REQUIRE_PATH_WHITELIST` look like active toggles but are never read — someone debugging a verifier or a path-escape issue could waste time changing a constant that does nothing. Task 3's test proves they're gone and that `VERIFIER_PASS_THRESHOLD` is now load-bearing.
- **Budget leakage through a new tool:** if the new `search_files` action were ever counted as a worker delegation, it would silently eat into the 12-call `max_agent_calls` budget it was specifically built to stay outside of (it makes no model/API call). Task 4's test proves it's budget-free.
- **Silent full-file scope drift:** nothing today distinguishes a surgical one-line fix from a full accidental rewrite of a file except a human reading a diff at Checkpoint 2 — exactly the "checkpoint fatigue" risk `AGENT_ARCH.md`'s own risk table names. Task 6's test proves a large rewrite gets an explicit note and a small targeted edit doesn't.

---

### Task 1: Model-aware DeepSeek cost tracking

**Files:**
- Modify: `tools/cost_tracker.py:1-9`
- Test: `tests/test_cost_tracker.py`

**Interfaces:**
- Produces: `MODEL_PRICING_PER_1M_USD` gains two new keys, `"deepseek-v4-pro"` and `"deepseek-flash"` (matching `config.DEEPSEEK_ORCHESTRATOR_MODEL`/`config.DEEPSEEK_CODER_MODEL` defaults), each mapping to `{"input": float, "output": float}`. No function signatures change.

- [ ] **Step 1: Write the failing tests**

```python
def test_deepseek_v4_pro_has_a_verified_rate():
    assert "deepseek-v4-pro" in MODEL_PRICING_PER_1M_USD


def test_deepseek_flash_has_a_verified_rate():
    assert "deepseek-flash" in MODEL_PRICING_PER_1M_USD


def test_deepseek_orchestrator_and_coder_are_not_priced_identically():
    orchestrator_rates = MODEL_PRICING_PER_1M_USD["deepseek-v4-pro"]
    coder_rates = MODEL_PRICING_PER_1M_USD["deepseek-flash"]
    assert orchestrator_rates != coder_rates
    assert orchestrator_rates["output"] > coder_rates["output"]
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m pytest tests/test_cost_tracker.py -v`
Expected: the first two FAIL with `KeyError`/assertion failure (keys missing); the third FAILs because both currently resolve to the same `PROVIDER_FALLBACK_PER_1M_USD["deepseek"]` row.

- [ ] **Step 3: Add the two rows to `MODEL_PRICING_PER_1M_USD`**

Add `"deepseek-v4-pro": {"input": 0.435, "output": 0.87}` and `"deepseek-flash": {"input": 0.14, "output": 0.28}`. Add a one-line comment above the two rows noting these came from mixed/conflicting pricing-page snapshots (V4-Pro in particular has been reported anywhere from $0.435/$0.87 to $1.74/$3.48 depending on promo timing) and should be re-verified against `https://api-docs.deepseek.com/quick_start/pricing` before relying on them for strict budget enforcement — matching the existing `gemini-4-carbon` promo-rate comment style already in this file.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest tests/test_cost_tracker.py -v`
Expected: PASS. Also re-run the existing `test_accumulate_sums_tokens_and_cost_across_records` test in the same file — it already recomputes its expected value by calling `estimate_cost_usd` itself, so it passes unchanged with the new rows.

- [ ] **Step 5: Run full suite**

Run: `python3 -m pytest -q`
Expected: `119 passed` → now `122 passed` (3 new tests, no regressions).

- [ ] **Step 6: Commit**

```bash
git add tools/cost_tracker.py tests/test_cost_tracker.py
git commit -m "fix: price deepseek-v4-pro and deepseek-flash separately for cost tracking"
```

---

### Task 2: Centralize API retry backoff tuning in config.py

**Files:**
- Modify: `config.py` (add two constants near `MAX_RETRIES`)
- Modify: `tools/retry.py:15` (`call_with_backoff` signature)
- Test: `tests/test_retry.py`, `tests/test_config.py`

**Interfaces:**
- Produces (`config.py`): `API_RETRY_MAX_ATTEMPTS: int` (env `SUPERHIRN_RETRY_MAX_ATTEMPTS`, default `3`), `API_RETRY_BASE_DELAY_SECONDS: float` (env `SUPERHIRN_RETRY_BASE_DELAY_SECONDS`, default `1.0`).
- Produces (`tools/retry.py`): `call_with_backoff(fn, max_attempts: int | None = None, base_delay: float | None = None, sleep=None)` — when `max_attempts`/`base_delay` is `None`, read `config.API_RETRY_MAX_ATTEMPTS`/`config.API_RETRY_BASE_DELAY_SECONDS` at call time (same "looked up dynamically, not bound at import time" rationale already documented for `sleep` in this file, so monkeypatching `config` in a test takes effect). Existing call sites in `tools/call_gemini.py` and `tools/call_deepseek.py` pass neither argument today and need no changes — they pick up the config-driven defaults automatically.

- [ ] **Step 1: Write the failing test**

```python
def test_call_with_backoff_reads_max_attempts_from_config(monkeypatch):
    import tools.retry as retry_module

    monkeypatch.setattr(retry_module.config, "API_RETRY_MAX_ATTEMPTS", 2)
    calls = []

    def always_fails():
        calls.append(1)
        raise urllib.error.URLError("persistent")

    with pytest.raises(urllib.error.URLError):
        call_with_backoff(always_fails, sleep=lambda s: None)

    assert len(calls) == 2
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_retry.py::test_call_with_backoff_reads_max_attempts_from_config -v`
Expected: FAIL — `tools.retry` has no `config` attribute yet (module isn't imported there), and the default is hardcoded to 3 regardless.

- [ ] **Step 3: Add the two constants to `config.py` and wire them into `call_with_backoff`**

Add `API_RETRY_MAX_ATTEMPTS = int(os.environ.get("SUPERHIRN_RETRY_MAX_ATTEMPTS", "3"))` and `API_RETRY_BASE_DELAY_SECONDS = float(os.environ.get("SUPERHIRN_RETRY_BASE_DELAY_SECONDS", "1.0"))` next to `MAX_RETRIES` in `config.py`. In `tools/retry.py`, `import config` at module level and change the signature's defaults to `None`; inside the function, resolve `max_attempts = max_attempts if max_attempts is not None else config.API_RETRY_MAX_ATTEMPTS` and the same pattern for `base_delay`, before the existing `while True:` loop.

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/test_retry.py -v`
Expected: all PASS, including the new test and every existing one (they all pass explicit `max_attempts`/`base_delay`, which still override the config default).

- [ ] **Step 5: Run full suite**

Run: `python3 -m pytest -q`
Expected: `122 passed` → `123 passed`.

- [ ] **Step 6: Commit**

```bash
git add config.py tools/retry.py tests/test_retry.py
git commit -m "feat: make API retry attempts/delay configurable via env vars"
```

---

### Task 3: Resolve dead verifier config constants

**Files:**
- Modify: `config.py:70-73`
- Modify: `tools/orchestrator.py:231-246` (`review_output`)
- Modify: `AGENT_ARCH.md` ("Key configuration values" code block — delete the two removed lines so the doc doesn't reference constants that no longer exist)
- Test: `tests/test_config.py`, `tests/test_orchestrator.py`

**Interfaces:**
- Removes: `config.MIN_RELEVANCE_SCORE`, `config.REQUIRE_PATH_WHITELIST` (neither is read anywhere in the codebase; `REQUIRE_PATH_WHITELIST` is always-on in `path_safety.py` regardless, and `MIN_RELEVANCE_SCORE` doesn't match the data shape — `relevance` in a finding is free text like `"high"`, not a float).
- Keeps: `config.VERIFIER_PASS_THRESHOLD = 4` (unchanged value/type), but it becomes load-bearing.
- Changes (`tools/orchestrator.py::review_output`): the `passed = bool(contract_ok and spec and quality and consistency)` line becomes a count comparison against `config.VERIFIER_PASS_THRESHOLD`, so the constant actually controls the pass/fail decision instead of being decorative. With the default of `4` and exactly 4 checks, behavior is unchanged for every existing caller.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_config.py
def test_dead_verifier_constants_are_removed():
    assert not hasattr(config, "MIN_RELEVANCE_SCORE")
    assert not hasattr(config, "REQUIRE_PATH_WHITELIST")
```

```python
# tests/test_orchestrator.py
def test_review_output_honors_a_lowered_pass_threshold(monkeypatch):
    def fake_call_deepseek_json(**kwargs):
        return {
            "checks": {"spec": True, "quality": True, "consistency": False},
            "reasoning": "minor inconsistency",
            "fix_instructions": "",
        }

    monkeypatch.setattr(orchestrator_module, "call_deepseek_json", fake_call_deepseek_json)
    monkeypatch.setattr(config, "VERIFIER_PASS_THRESHOLD", 3)

    result = review_output(
        user_prompt="Audit",
        task_type="audit",
        stage="code",
        worker_output={"proposed_changes": []},
        contract_ok=True,
    )

    assert result["verdict"]["pass"] is True  # 3 of 4 checks pass, threshold lowered to 3
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m pytest tests/test_config.py tests/test_orchestrator.py -v`
Expected: `test_dead_verifier_constants_are_removed` FAILs (attributes still exist); `test_review_output_honors_a_lowered_pass_threshold` FAILs (`result["verdict"]["pass"]` is `False` because today's code hardcodes "all 4 must pass" and ignores the threshold).

- [ ] **Step 3: Remove the two constants and wire the third**

Delete the `MIN_RELEVANCE_SCORE` and `REQUIRE_PATH_WHITELIST` lines (and their comments) from `config.py`. In `tools/orchestrator.py::review_output`, replace the hardcoded `passed = bool(contract_ok and spec and quality and consistency)` with `passed = sum([contract_ok, spec, quality, consistency]) >= config.VERIFIER_PASS_THRESHOLD`. In `AGENT_ARCH.md`'s "Key configuration values" code block, delete the `MIN_RELEVANCE_SCORE`/`REQUIRE_PATH_WHITELIST` lines under "Quality thresholds" so the doc matches the code.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest tests/test_config.py tests/test_orchestrator.py -v`
Expected: PASS, including every pre-existing test in both files (e.g. `test_review_output_combines_contract_with_spec_quality_consistency` still fails at the default threshold of 4 since it also has 3-of-4 passing and expects `pass is False` — confirm this still holds before moving on).

- [ ] **Step 5: Run full suite**

Run: `python3 -m pytest -q`
Expected: `123 passed` → `125 passed`.

- [ ] **Step 6: Commit**

```bash
git add config.py tools/orchestrator.py AGENT_ARCH.md tests/test_config.py tests/test_orchestrator.py
git commit -m "refactor: remove unused verifier config, make VERIFIER_PASS_THRESHOLD load-bearing"
```

---

### Task 4: Read-only `search_files` tool for the autonomous runtime

**Files:**
- Modify: `tools/context.py` (new function, alongside `load_project_context`)
- Modify: `tools/agent_runtime.py` (`ALLOWED_ACTIONS`, `_execute_action`, `_decision_prompt`)
- Test: `tests/test_context.py`, `tests/test_agent_runtime.py`

**Interfaces:**
- Produces (`tools/context.py`): `search_project_files(project_path: str, files: list[str], query: str, max_results: int = 20) -> list[dict]`, returning one `{"file": str, "line": int, "snippet": str}` per matching line, case-insensitive substring match of `query`, scanning only paths that resolve inside `project_path` via the existing `resolve_project_path` (reuse the same skip-on-`PathEscapeError`/unreadable/binary handling pattern `load_project_context` already uses), stopping once `max_results` matches have been collected across all files combined.
- Consumes (`tools/agent_runtime.py`): `search_project_files` from `tools.context`.
- Changes (`tools/agent_runtime.py`): `ALLOWED_ACTIONS` gains `"search_files"`. `_execute_action` gains a branch: `args = {"query": str, "files": [str] (optional)}`; empty/missing `query` → `{"error": "search_files requires non-empty args.query"}`; otherwise call `search_project_files(state.project_path, args.get("files") or state.repo_files or state.project_files, args["query"])` and return `{"query": args["query"], "matches": [...], "match_count": len(matches)}`. No change to `_agent_calls()` — it already only matches `"delegate_research"`/`"delegate_coding"`, so `search_files` is budget-free by construction. `_decision_prompt`'s tool list gains a `search_files` bullet documenting it as free (no agent-call budget cost), and the `REGELN` section gains a line recommending it before guessing `files` for `delegate_research`/`delegate_coding` when `repo_files` is large.

- [ ] **Step 1: Write the failing tests in `tests/test_context.py`**

```python
def test_search_project_files_finds_matching_line(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("x = 1\ndef handler():\n    return x\n")

    matches = search_project_files(str(project), ["app.py"], "def handler")

    assert matches == [{"file": "app.py", "line": 2, "snippet": "def handler():"}]


def test_search_project_files_is_case_insensitive(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("TODO: fix this\n")

    matches = search_project_files(str(project), ["app.py"], "todo")

    assert len(matches) == 1


def test_search_project_files_skips_paths_outside_project(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (tmp_path / "outside.py").write_text("secret token here\n")

    matches = search_project_files(str(project), ["../outside.py"], "secret")

    assert matches == []


def test_search_project_files_respects_max_results(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("match\n" * 10)

    matches = search_project_files(str(project), ["app.py"], "match", max_results=3)

    assert len(matches) == 3
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m pytest tests/test_context.py -v`
Expected: FAIL with `ImportError`/`AttributeError` — `search_project_files` doesn't exist yet.

- [ ] **Step 3: Implement `search_project_files` in `tools/context.py`**

Resolve each path the same way `load_project_context` does (skip on `PathEscapeError`/not-a-file/`UnicodeDecodeError`), read line-by-line, collect a match whenever `query.lower()` is a substring of the line's lowercased text, stop as soon as `len(matches) == max_results`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest tests/test_context.py -v`
Expected: PASS.

- [ ] **Step 5: Write the failing tests in `tests/test_agent_runtime.py`**

```python
def test_search_files_finds_matches_without_touching_agent_call_budget(tmp_path):
    # max_agent_calls=1 would stop after a single delegate_research/delegate_coding call;
    # two search_files calls must not trip it, since neither is a delegation.
    decisions = [
        {"thought": "look1", "action": "search_files", "args": {"query": "x ="}},
        {"thought": "look2", "action": "search_files", "args": {"query": "def"}},
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "solved"}},
    ]

    state = _run(
        tmp_path,
        decisions,
        budget=Budget(max_agent_calls=1, max_iterations=10, max_identical_actions=10),
    )

    assert state.status == "done"
    assert state.history[0]["result"]["match_count"] == 1


def test_search_files_requires_non_empty_query(tmp_path):
    decisions = [
        {"thought": "bad", "action": "search_files", "args": {}},
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "solved"}},
    ]

    state = _run(tmp_path, decisions)

    assert "query" in state.history[0]["result"]["error"]
```

- [ ] **Step 6: Run tests to verify they fail**

Run: `python3 -m pytest tests/test_agent_runtime.py -v`
Expected: the two new tests FAIL — `"search_files"` is not in `ALLOWED_ACTIONS` yet, so `_execute_action` returns an `"unknown action"` error instead.

- [ ] **Step 7: Wire `search_files` into `tools/agent_runtime.py`**

Add `"search_files"` to `ALLOWED_ACTIONS`. Add the `_execute_action` branch described in Interfaces above. Add the `search_files` bullet and the "prefer search before guessing files" rule to `_decision_prompt`.

- [ ] **Step 8: Run tests to verify they pass**

Run: `python3 -m pytest tests/test_agent_runtime.py -v`
Expected: PASS, including every pre-existing test in the file (the fixture project has `app.py` containing `"x = 1\n"`, which is why the first new test expects `match_count == 1` for query `"x ="`).

- [ ] **Step 9: Run full suite**

Run: `python3 -m pytest -q`
Expected: `125 passed` → `131 passed`.

- [ ] **Step 10: Commit**

```bash
git add tools/context.py tools/agent_runtime.py tests/test_context.py tests/test_agent_runtime.py
git commit -m "feat: add a free, read-only search_files tool to the autonomous runtime"
```

---

### Task 5: Tighten the coder system prompt against out-of-scope edits

**Files:**
- Modify: `tools/call_deepseek.py:21-26` (`_CODER_SYSTEM_PROMPT`)
- Test: `tests/test_call_deepseek.py`

**Interfaces:**
- Changes: `_CODER_SYSTEM_PROMPT` (a module-level string constant) gains one additional sentence; no function signature changes.

- [ ] **Step 1: Write the failing test**

```python
def test_coder_system_prompt_forbids_incidental_changes(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "fake-key-for-test")
    captured = {}

    def fake_post_json(url, payload, headers, timeout):
        captured["payload"] = payload
        return {"choices": [{"message": {"content": '{"proposed_changes": []}'}}]}

    monkeypatch.setattr(call_deepseek_module, "_post_json", fake_post_json)

    call_deepseek(
        detail_prompt="x", research_findings=None, project_files=[], project_path="/tmp/p", mock=False
    )

    system_message = captured["payload"]["messages"][0]["content"]
    assert "Zeichen-fuer-Zeichen identisch" in system_message
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_call_deepseek.py::test_coder_system_prompt_forbids_incidental_changes -v`
Expected: FAIL — the sentence isn't in `_CODER_SYSTEM_PROMPT` yet.

- [ ] **Step 3: Add the sentence to `_CODER_SYSTEM_PROMPT`**

Append: `"Aendere ausschliesslich das, was die Aufgabe verlangt; alle anderen Zeilen muessen Zeichen-fuer-Zeichen identisch zum Original bleiben, auch wenn Formatierung oder Stil woanders unpassend erscheint."`

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/test_call_deepseek.py -v`
Expected: PASS, including every pre-existing test in the file.

- [ ] **Step 5: Run full suite**

Run: `python3 -m pytest -q`
Expected: `131 passed` → `132 passed`.

- [ ] **Step 6: Commit**

```bash
git add tools/call_deepseek.py tests/test_call_deepseek.py
git commit -m "feat: explicitly forbid incidental out-of-scope edits in the coder system prompt"
```

---

### Task 6: Surface a scope-drift signal in the code contract check

**Files:**
- Modify: `config.py` (two new constants)
- Modify: `tools/pipeline.py:1-73` (`verify_code_contract`)
- Test: `tests/test_pipeline.py`

**Interfaces:**
- Produces (`config.py`): `SCOPE_DRIFT_WARN_RATIO: float` (default `0.5`, env `SUPERHIRN_SCOPE_DRIFT_WARN_RATIO`) and `SCOPE_DRIFT_MIN_LINES: int` (default `5`, env `SUPERHIRN_SCOPE_DRIFT_MIN_LINES`).
- Changes (`tools/pipeline.py::verify_code_contract(output: dict, project_path: str) -> tuple[bool, str]`): signature and pass/fail behavior are **unchanged** — this is purely an informational addition to the returned `message` string when `ok is True`. For every change with `action == "modify"` whose target file already exists on disk and has at least `config.SCOPE_DRIFT_MIN_LINES` lines, compute `changed_fraction = 1 - difflib.SequenceMatcher(None, old_lines, new_lines).ratio()` (reading the current on-disk content as `old_lines`); if `changed_fraction > config.SCOPE_DRIFT_WARN_RATIO`, append `f"; note: {file} changed ~{changed_fraction:.0%} of its lines — verify this wasn't an unintended full rewrite"` to the success message. This message already flows unchanged into `_execute_action`'s returned `contract.message` (`tools/agent_runtime.py`) and from there into `state.history`, which `_decision_prompt`'s `_history_digest` already shows the orchestrator every round — no further wiring needed.

- [ ] **Step 1: Write the failing tests**

```python
def test_verify_code_contract_flags_large_rewrite_of_existing_file(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "a.py").write_text("\n".join(f"line_{i} = {i}" for i in range(20)) + "\n")
    output = {
        "proposed_changes": [
            {
                "file": "a.py",
                "action": "modify",
                "content": "\n".join(f"different_{i} = {i * 2}" for i in range(20)) + "\n",
            }
        ],
        "write_executed": False,
    }

    ok, message = verify_code_contract(output, str(project))

    assert ok is True
    assert "note:" in message
    assert "a.py" in message


def test_verify_code_contract_does_not_flag_small_targeted_edit(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    lines = [f"line_{i} = {i}" for i in range(20)]
    (project / "a.py").write_text("\n".join(lines) + "\n")
    lines[0] = "line_0 = 999"
    output = {
        "proposed_changes": [
            {"file": "a.py", "action": "modify", "content": "\n".join(lines) + "\n"}
        ],
        "write_executed": False,
    }

    ok, message = verify_code_contract(output, str(project))

    assert ok is True
    assert "note:" not in message


def test_verify_code_contract_does_not_flag_newly_created_files(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    output = {
        "proposed_changes": [
            {"file": "new.py", "action": "create", "content": "x = 1\n" * 20}
        ],
        "write_executed": False,
    }

    ok, message = verify_code_contract(output, str(project))

    assert ok is True
    assert "note:" not in message
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m pytest tests/test_pipeline.py -v`
Expected: the first new test FAILs (`message` is just `"contract: ok"`, no `"note:"`); the other two already pass trivially today (no regression risk to check for, but run them to confirm the baseline before changing anything).

- [ ] **Step 3: Add the two constants and the drift note to `verify_code_contract`**

Add `SCOPE_DRIFT_WARN_RATIO = float(os.environ.get("SUPERHIRN_SCOPE_DRIFT_WARN_RATIO", "0.5"))` and `SCOPE_DRIFT_MIN_LINES = int(os.environ.get("SUPERHIRN_SCOPE_DRIFT_MIN_LINES", "5"))` to `config.py`. In `tools/pipeline.py`, `import difflib` and extend the per-change loop in `verify_code_contract` with the logic described in Interfaces, collecting any notes and joining them onto the final `"contract: ok"` message with `"; "`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest tests/test_pipeline.py -v`
Expected: PASS, including every pre-existing test in the file.

- [ ] **Step 5: Run full suite**

Run: `python3 -m pytest -q`
Expected: `132 passed` → `135 passed`.

- [ ] **Step 6: Commit**

```bash
git add config.py tools/pipeline.py tests/test_pipeline.py
git commit -m "feat: surface a scope-drift note when a full-file rewrite changes most of a file"
```
