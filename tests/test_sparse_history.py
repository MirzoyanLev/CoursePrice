"""Прогноз не строится без достаточного числа ценовых наблюдений."""
import pytest
from unittest.mock import Mock
from courseprice.ml import _history_values


def test_short_history_has_clear_error():
    db = Mock()
    db.rows.return_value = [{'observed_on':'2026-12-01','total':100}]
    with pytest.raises(ValueError,match='минимум 7'):
        _history_values(db,1)
