"""Проверки границ цен и запросов за пределами каталога."""
import pytest
from courseprice.server import catalog_filter, query_catalog, grouped_market
from courseprice.db import Database


@pytest.mark.parametrize('params', [{'min_price':'nan'}, {'max_price':'inf'}, {'min_price':'-1'}, {'min_price':'200', 'max_price':'100'}])
def test_invalid_price_range(params):
    with pytest.raises(ValueError):
        catalog_filter(params)


def test_out_of_range_page_is_empty(environment):
    result = query_catalog(Database(environment[0]), {'page':'10000000000000000000000'})
    assert not result['rows'] and result['total'] > 0


def test_zero_is_not_counted_as_published_positive_price():
    group = grouped_market([{'school':'A','total':0}, {'school':'A','total':100}], 'school')[0]
    assert group['count'] == 2 and group['priced'] == 1 and group['median'] == 100
