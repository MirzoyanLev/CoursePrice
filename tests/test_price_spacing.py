"""Разделители разрядов из разных электронных таблиц."""
from courseprice.ingest import numeric


def test_narrow_nonbreaking_space_in_price():
    assert numeric('125\u202f000,75') == 125000.75


def test_thin_space_in_price():
    assert numeric('18\u2009000') == 18000
