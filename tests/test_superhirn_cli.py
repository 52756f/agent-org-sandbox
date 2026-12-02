import pytest

import superhirn
from superhirn import (
    _build_project_dossier,
    _discover_files,
    _print_changes,
    _resolve_project,
    main,
)
from tools import project_context


def test_discover_files_uses_filesystem_without_git(tmp_path, monkeypatch):
    project = tmp_path / "project"
    (project / "src").mkdir(parents=True)
    (project / "node_modules" / "pkg").mkdir(parents=True)
    (project / "src" / "main.py").write_text("print('ok')\n")
    (project / "src" / "worker.js").write_text("export const ok = true;\n")
    (project / ".env.example").write_text("DATABASE_URL=example\n")
    (project / ".env").write_text("DATABASE_URL=secret\n")
    (project / "service.pem").write_text("secret\n")
    (project / "image.png").write_bytes(b"\x89PNG\r\n")
    (project / "node_modules" / "pkg" / "index.js").write_text("ignored\n")

    def fail_git(*args, **kwargs):
        raise AssertionError("filesystem discovery must not depend on git")

    monkeypatch.setattr(superhirn.subprocess, "run", fail_git)

    files = _discover_files(project)

    assert files[:2] == ["src/main.py", "src/worker.js"]
    assert ".env.example" in files
    assert ".env" not in files
    assert "service.pem" not in files
    assert "image.png" not in files
    assert "node_modules/pkg/index.js" not in files


def test_discover_files_prioritizes_source_files_before_limit(tmp_path):
    project = tmp_path / "project"
    data_dir = project / "data"
    source_dir = project / "src"
    data_dir.mkdir(parents=True)
    source_dir.mkdir()
    for index in range(project_context.MAX_DISCOVERED_FILES + 10):
        (data_dir / f"{index:04d}.json").write_text("{}\n")
    (source_dir / "important.py").write_text("def run():\n    return True\n")

    files = _discover_files(project)

    assert len(files) == project_context.MAX_DISCOVERED_FILES
    assert files[0] == "src/important.py"


def test_discover_files_uses_git_only_as_empty_tree_fallback(tmp_path, monkeypatch):
    project = tmp_path / "project"
    project.mkdir()
    (project / "tracked.py").write_text("tracked = True\n")
    monkeypatch.setattr(project_context, "_walk_project_files", lambda _path: [])
    monkeypatch.setattr(
        project_context.subprocess,
        "run",
        lambda *args, **kwargs: type(
            "Result",
            (),
            {"stdout": b"tracked.py\0"},
        )(),
    )

    assert _discover_files(project) == ["tracked.py"]


def test_resolve_project_uses_registry_selector(tmp_path, monkeypatch):
    project = tmp_path / "project"
    project.mkdir()
    (project / "AGENTS.md").write_text("context")
    monkeypatch.setattr(
        project_context,
        "_load_project_registry",
        lambda: [
            {
                "id": "1",
                "name": "Demo",
                "path": str(project),
                "context_file": str(project / "AGENTS.md"),
            }
        ],
    )

    path, context_file = _resolve_project("1")

    assert path == project
    assert context_file == str(project / "AGENTS.md")


def test_build_project_dossier_loads_context_and_all_md(tmp_path, monkeypatch):
    project = tmp_path / "project"
    (project / "docs").mkdir(parents=True)
    context = project / "AGENTS.md"
    context.write_text("# AGENTS")
    (project / "README.md").write_text("# README")
    (project / "docs" / "ARCH.md").write_text("# ARCH")
    monkeypatch.setattr(
        superhirn,
        "_registry_project",
        lambda _path: {"context_file": str(context)},
    )

    dossier = _build_project_dossier(project, str(context))

    assert "AGENTS.md" in dossier
    assert "README.md" in dossier
    assert "docs/ARCH.md" in dossier


def test_mock_cli_runs_full_flow_without_api_keys(tmp_path, capsys):
    project = tmp_path / "project"
    project.mkdir()
    sessions = tmp_path / "sessions"

    code = main(
        [
            "--mock",
            "--yes",
            "--path",
            str(project),
            "--sessions",
            str(sessions),
            "--no-report",
            "Audit das Projekt",
        ]
    )

    out = capsys.readouterr().out
    assert code == 0
    assert "orchestrator=deepseek-v4-pro" in out
    assert "coder=deepseek-flash" in out
    assert (project / "app" / "new_file.py").exists()
    assert list(sessions.glob("*.json"))


def test_cli_requires_a_prompt(capsys):
    assert main([]) == 2
    assert "kein Auftrag" in capsys.readouterr().err


def test_mock_cli_diagnose_first_shows_findings_before_plan(tmp_path, capsys):
    project = tmp_path / "project"
    project.mkdir()
    sessions = tmp_path / "sessions"

    code = main(
        [
            "--mock",
            "--yes",
            "--diagnose-first",
            "--path",
            str(project),
            "--sessions",
            str(sessions),
            "--no-report",
            "Neue Mails werden nicht angezeigt",
        ]
    )

    out = capsys.readouterr().out
    assert code == 0
    assert out.index("FEHLERSUCHE") < out.index("HITL CHECKPOINT 1")
    assert "Mock finding" in out


def test_autonomous_mock_cli_runs_full_loop(tmp_path, capsys):
    project = tmp_path / "project"
    project.mkdir()
    sessions = tmp_path / "sessions"

    code = main(
        [
            "--mode",
            "autonomous",
            "--mock",
            "--yes",
            "--path",
            str(project),
            "--sessions",
            str(sessions),
            "--no-report",
            "Fix the bug",
        ]
    )

    out = capsys.readouterr().out
    assert code == 0
    assert "AUTONOMER LAUF: status=done" in out
    assert (project / "app" / "new_file.py").exists()
    assert list(sessions.glob("*.json"))


def test_print_changes_shows_scope_drift_note_for_large_rewrite(tmp_path, capsys):
    project = tmp_path / "project"
    project.mkdir()
    (project / "a.py").write_text("\n".join(f"line_{i} = {i}" for i in range(20)) + "\n")
    changes = [
        {
            "file": "a.py",
            "action": "modify",
            "content": "\n".join(f"different_{i} = {i * 2}" for i in range(20)) + "\n",
        }
    ]

    _print_changes(changes, project)

    out = capsys.readouterr().out
    assert "note:" in out
    assert "a.py" in out


def test_autonomous_plan_only_stops_before_coding(tmp_path, capsys):
    project = tmp_path / "project"
    project.mkdir()
    sessions = tmp_path / "sessions"

    code = main(
        [
            "--mode",
            "autonomous",
            "--mock",
            "--yes",
            "--plan-only",
            "--path",
            str(project),
            "--sessions",
            str(sessions),
            "Plan only",
        ]
    )

    out = capsys.readouterr().out
    assert code == 0
    assert "status=plan_approved" in out
    assert not (project / "app" / "new_file.py").exists()


def test_cli_help_lists_event_log_flag(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    assert "--event-log" in capsys.readouterr().out
