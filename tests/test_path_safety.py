from pathlib import Path

import pytest

from tools.path_safety import PathEscapeError, ensure_within


def test_allows_path_literally_inside_root(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    target = root / "src" / "main.py"

    result = ensure_within(str(target), str(root))

    assert Path(result) == target.resolve()


def test_rejects_dotdot_escape_from_root(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    escaping = root / ".." / "outside.py"

    with pytest.raises(PathEscapeError):
        ensure_within(str(escaping), str(root))


def test_rejects_absolute_path_outside_root_without_dotdot(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    sibling = tmp_path / "other" / "file.py"

    with pytest.raises(PathEscapeError):
        ensure_within(str(sibling), str(root))
