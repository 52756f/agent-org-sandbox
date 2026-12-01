import pytest

from superhirn import _print_changes, main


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
