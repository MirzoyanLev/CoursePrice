"""Сводки рынка при отсутствии опубликованных цен."""
from courseprice.server import grouped_market


def test_group_counts_and_price_statistics_are_independent():
    rows = [{'school': 'А', 'total': 100}, {'school': 'А', 'total': None},
            {'school': 'А', 'total': 300}, {'school': 'Б', 'total': None}]
    first, second = grouped_market(rows, 'school')
    assert first == {'name': 'А', 'count': 3, 'priced': 2, 'median': 200, 'min': 100, 'max': 300}
    assert second == {'name': 'Б', 'count': 1, 'priced': 0, 'median': None, 'min': None, 'max': None}


def test_empty_market_returns_no_groups():
    assert grouped_market([], 'category') == []
