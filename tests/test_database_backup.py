"""Резервная копия должна открываться независимо от исходной базы."""
from courseprice.db import Database


def test_backup_contains_catalog_and_history(environment, tmp_path):
    db = Database(environment[0])
    path = tmp_path / 'backup.sqlite3'
    db.backup(path)
    copy = Database(path)
    for table in ('courses', 'price_observations', 'model_runs'):
        assert copy.row(f'SELECT count(*) AS n FROM {table}') == db.row(f'SELECT count(*) AS n FROM {table}')
    with copy.connect() as conn:
        assert conn.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        assert not conn.execute('PRAGMA foreign_key_check').fetchall()
