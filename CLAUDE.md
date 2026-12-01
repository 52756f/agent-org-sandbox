# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

Superhirn: a Python CLI (`superhirn.py`) that runs code audits or scaffolds new
projects using three external model APIs instead of Claude:

- **Orchestrator** — `deepseek-v4-pro` (`tools/orchestrator.py`, `tools/agent_runtime.py`): plans, reviews worker output, writes the final report. Never researches or codes itself.
- **Researcher** — `zai-org/GLM-5.3` via Hugging Face (`tools/call_huggingface.py`): read-only research/root-cause findings. `tools/call_gemini.py` remains an explicit fallback.
- **Coder** — `deepseek-flash` (`tools/call_deepseek.py`): proposes full file contents, never writes to disk itself.

Claude Code (via `.claude/skills/superhirn/SKILL.md`, triggered by `/superhirn <prompt>`)
is only a thin launcher that invokes `superhirn.py` and relays HITL prompts to the
human — it must not plan, review, or write files itself; see that file's "Guardrails"
section before touching anything in this area. Full architecture: `AGENT_ARCH.md`.

## Commands

```bash
# Run the full test suite (should show "119 passed")
python3 -m pytest -q

# Run a single test file / test
python3 -m pytest tests/test_agent_runtime.py -q
python3 -m pytest tests/test_pipeline.py::test_name -q

# Lint
ruff check .

# Dry run without any API calls (both modes work with --mock)
python3 superhirn.py --mock --yes --path /tmp/testproject "Audit the project"

# Real runs (need DEEPSEEK_API_KEY / HF_TOKEN, see howto/README.md)
python3 superhirn.py "<prompt>" --path <project_path> --mode autonomous
python3 superhirn.py "<prompt>" --path <project_path> --mode pipeline
```

Must run from the repo root (or with `PYTHONPATH` set to it) — `tools/` and
`state/` are not an installed package, just importable because `conftest.py`
and `superhirn.py` both insert the repo root into `sys.path`.

`pytest.ini` restricts collection to `tests/` — the root-level `fix_*.py`,
`step*.py`, `rerun_*.py`, `run_gogin_audit.py`, `debug_deepseek_once.py` are
one-off ad-hoc driver scripts against an unrelated external project
(`/home/franz/golang/gogin`), not tests and not part of the Superhirn
framework; pytest would otherwise import them and trigger real model calls.

## Architecture

### Two run modes, one set of primitives

`superhirn.py` dispatches to one of two engines, both built on the same
building blocks in `tools/`:

- **`--mode pipeline`** (`tools/pipeline.py::run_pipeline`/`execute_write`): the
  original fixed `Research → Code` sequence. One retry on a failed review, then
  escalates to HITL via a raised `HitlPending` exception (never blocks/waits —
  the CLI's `input()` call *is* the pause, so callers re-enter with the human's
  decision).
- **`--mode autonomous`** (`tools/agent_runtime.py::run_autonomous`): an
  iterative decision loop. Each round, `deepseek-v4-pro` sees a compact text
  summary of run state (`_decision_prompt`) and returns exactly one JSON action:
  `delegate_research`, `delegate_coding`, `discard_patch`, `submit_plan`,
  `submit_changes`, `finish`, or `abort`. The runtime (`_execute_action`) is the
  only thing that enforces ordering rules (e.g. no `delegate_coding` before an
  approved plan, no second `delegate_coding` while a patch is pending) — the
  model cannot bypass them by claiming otherwise.

Both modes share: `tools/call_researcher.py`/`tools/call_deepseek.py` (API wrappers),
`tools/context.py` (loads file contents into prompts), `tools/path_safety.py`
(path-escape guard), `tools/verify_code.py` (syntax/diff-shape checks),
`tools/apply_changes.py` (the only code that writes to disk),
`tools/cost_tracker.py` + `tools/usage.py` (token/cost accounting),
`tools/session_log.py` (per-run JSON log, auto-redacts secret-shaped keys),
and `tools/retry.py` (exponential backoff for transient API errors only).

### The hard write gate

There is exactly one path from a model's proposed changes to disk:
`execute_write()` → `apply_changes()`, and it only runs after HITL Checkpoint 2
approval. `tools/path_safety.py::resolve_project_path` is called on every
proposed file path before anything is written or even diffed; writes are
all-or-nothing per approved batch. The coder's `write_executed` field in its
own JSON response is never trusted — `call_deepseek()` always forces it to
`False`.

### Contract vs. judgment review (two layers)

Every worker output is checked twice before it can proceed:

1. **Mechanical contract check** (`tools/pipeline.py::verify_research_contract`/
   `verify_code_contract`) — deterministic: required keys present, paths inside
   `project_path`, content is a full file (not a diff — see
   `tools/verify_code.py::is_probably_diff`), syntax check passes.
2. **Orchestrator judgment review** (`tools/orchestrator.py::review_output`,
   used by both modes) — `deepseek-v4-pro` judges spec/quality/consistency
   against the mechanical result; all three plus the contract must pass or the
   output is rejected with `fix_instructions` for a retry.

### Model routing (`config.py`)

Researcher model choice is routed by `task_type` via `researcher_model_for()`.
The default provider is Hugging Face with `zai-org/GLM-5.3:featherless-ai`; setting
`SUPERHIRN_RESEARCHER_PROVIDER=gemini` restores the legacy Gemini path. DeepSeek
routing separates the cheap/fast coder model from the orchestrator model;
`DEEPSEEK_MODEL` is a legacy alias that always resolves to the coder. All
model names, timeouts, and the autonomous-mode budget guards
(`AUTONOMOUS_MAX_*`) are environment-overridable — see `howto/README.md` for
the full list and `~/.superhirn_env` setup (API keys must not go directly in
`~/.bashrc`; see that file for why).

### Session state

`sessions/<timestamp>.json` is a full log/snapshot per run (plan, worker
outputs, verdicts, HITL decisions, cost), written by `tools/session_log.py`
and readable back via `--resume-session` in autonomous mode
(`AgentState.from_dict`/`to_dict` in `tools/agent_runtime.py`). `state/schema.py`
documents the pipeline-mode state shape (`SuperhirnState` `TypedDict`) that this
JSON follows; it is documentation only, not an enforced runtime type.

### Everything is mockable

Every worker call (`call_researcher`, `call_deepseek`/`call_deepseek_json`) and the
autonomous decision maker (`ScriptedDecisionMaker`/`default_mock_actions`)
accept `mock=True` and return deterministic fixtures with no network access —
this is what makes `--mock` and the whole test suite run without API keys.
