"""Транзакция SQLite не оставляет частично записанный справочник."""
import pytest
from courseprice.db import Database, lookup


def test_failed_transaction_rolls_back(environment):
    db = Database(environment[0])
    with pytest.raises(RuntimeError):
        with db.connect() as conn:
            lookup(conn,'schools','Проверка отката')
            raise RuntimeError('Остановка тестовой транзакции')
    assert db.row('SELECT id FROM schools WHERE name=?', ('Проверка отката',)) is None
