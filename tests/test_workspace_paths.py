"""Пустая переменная среды не должна переводить рабочие данные в cwd."""
from pathlib import Path
from courseprice import config


def test_empty_xdg_dir_falls_back_to_home(monkeypatch, tmp_path):
    monkeypatch.setattr(config.sys, 'platform', 'linux')
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    monkeypatch.setenv('XDG_DATA_HOME', '')
    assert config.workspace_root() == tmp_path / '.local' / 'share' / 'CoursePrice'
