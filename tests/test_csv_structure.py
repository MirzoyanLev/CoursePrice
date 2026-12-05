"""Структурные ошибки файла не должны незаметно менять значения."""
import pytest
from courseprice.ingest import parse_csv

HEADER = 'id,school,course,direction,course_total_rub,checked,page'


def test_duplicate_header_is_rejected():
    with pytest.raises(ValueError):
        parse_csv(HEADER + ',id\na,S,C,D,100,2026-01-01,https://example.org/a,b', 'catalog')


def test_incomplete_and_extra_fields_are_rejected_individually():
    content = HEADER + '\na,S,C,D,100,2026-01-01,https://example.org/a,extra\nb,S,C,D,100,2026-01-01\nc,S,C,D,100,2026-01-01,https://example.org/c'
    rows, errors = parse_csv(content, 'catalog')
    assert [row['external_id'] for row in rows] == ['c']
    assert [error['line'] for error in errors] == [2, 3]
