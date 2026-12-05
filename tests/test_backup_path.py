"""Защита от резервного копирования поверх исходной базы."""
import pytest
from courseprice.db import Database


def test_backup_rejects_source_path(environment):
    db = Database(environment[0])
    with pytest.raises(ValueError, match='отдельный путь'):
        db.backup(environment[0])
