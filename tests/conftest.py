import os
from pathlib import Path

import pytest

REAL_HOME = Path(os.path.expanduser("~")).resolve()


@pytest.fixture(autouse=True)
def fake_home(tmp_path, monkeypatch):
    """Point HOME at a temp folder so '~' never reaches the real Steam or backup folders."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    assert Path(os.path.expanduser("~")).resolve() != REAL_HOME
    return home
