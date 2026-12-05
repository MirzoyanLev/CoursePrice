"""Граничные форматы входных данных каталога."""
import pytest

from courseprice.ingest import numeric, duration_months, iso_day, parse_csv


@pytest.mark.parametrize('value,expected', [('1\u00a0234,50', 1234.5), ('—', None), ('-', None)])
def test_price_notation(value, expected):
    assert numeric(value) == expected


@pytest.mark.parametrize('value', ['8–14 месяцев', '32 урока', 'по запросу'])
def test_ambiguous_duration_is_not_guessed(value):
    assert duration_months(value) is None


def test_calendar_validation():
    assert iso_day('2024-02-29') == '2024-02-29'
    with pytest.raises(ValueError):
        iso_day('2025-02-29')


def test_import_accepts_utf8_bom_and_quoted_title():
    content = '\ufeffid,school,course,direction,course_total_rub,checked,page\na,S,"Python, SQL",IT,12000,2026-12-03,https://example.org/a'
    rows, errors = parse_csv(content, 'catalog')
    assert not errors
    assert rows[0]['title'] == 'Python, SQL'
