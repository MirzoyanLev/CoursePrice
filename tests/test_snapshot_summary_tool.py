"""Сводка реальной поставки не изменяет файл исходной базы."""
import hashlib
from courseprice.config import DEMO_DB
from tools.snapshot_summary import summarize


def test_snapshot_counts_and_integrity():
    before = hashlib.sha256(DEMO_DB.read_bytes()).digest()
    result = summarize(DEMO_DB)
    assert result['active_courses'] == 887
    assert result['full_prices'] == 850
    assert result['observations'] == 18120
    assert result['integrity'] == 'ok' and result['foreign_key_violations'] == 0
    assert hashlib.sha256(DEMO_DB.read_bytes()).digest() == before
