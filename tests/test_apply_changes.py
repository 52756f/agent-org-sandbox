from pathlib import Path

import pytest

from tools.apply_changes import apply_changes
from tools.path_safety import PathEscapeError


def test_applies_create_action_inside_project_path(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    changes = [
        {"file": str(project / "src" / "new_file.py"), "action": "create", "diff_or_content": "print('hi')\n"}
    ]

    applied = apply_changes(changes, str(project))

    assert applied == [str((project / "src" / "new_file.py").resolve())]
    assert (project / "src" / "new_file.py").read_text() == "print('hi')\n"


def test_rejects_change_escaping_project_path_and_applies_nothing(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    outside = tmp_path / "outside.py"
    changes = [
        {"file": str(project / "ok.py"), "action": "create", "diff_or_content": "ok\n"},
        {"file": str(outside), "action": "create", "diff_or_content": "evil\n"},
    ]

    with pytest.raises(PathEscapeError):
        apply_changes(changes, str(project))

    assert not (project / "ok.py").exists()
    assert not outside.exists()
