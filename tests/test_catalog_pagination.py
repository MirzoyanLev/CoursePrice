"""Общая сортировка каталога и согласованность страниц."""
from courseprice.db import Database
from courseprice.server import query_catalog


def test_pagination_equals_full_sorted_query(environment):
    db = Database(environment[0])
    params = {'sort': 'price', 'desc': '1', 'size': '25'}
    all_rows = query_catalog(db, params, all_rows=True)['rows']
    first = query_catalog(db, params)
    second = query_catalog(db, {**params, 'page': '2'})
    assert first['total'] == second['total'] == len(all_rows)
    assert first['rows'] + second['rows'] == all_rows[:50]
    prices = [row['total'] for row in all_rows if row['total'] is not None]
    assert prices == sorted(prices, reverse=True)
    assert all(row['total'] is None for row in all_rows[len(prices):])


def test_page_size_is_bounded(environment):
    db = Database(environment[0])
    assert query_catalog(db, {'size': '1'})['size'] == 10
    assert query_catalog(db, {'size': '10000'})['size'] == 100
