"""Расчет отдельных методов прогнозирования на контролируемых рядах."""
import numpy as np
import pytest

from courseprice.ml import _extrapolate, metrics


def test_last_price_remains_constant():
    actual = _extrapolate('Последняя цена', np.arange(7), np.arange(7)*100, [7, 8])
    np.testing.assert_array_equal(actual, [600, 600])


def test_median_uses_seven_latest_values():
    values = np.array([10000, 1, 2, 3, 4, 5, 6, 7])
    np.testing.assert_array_equal(_extrapolate('Медиана 7 наблюдений', np.arange(8), values, [8, 9]), [4, 4])


def test_linear_method_respects_actual_day_spacing():
    days = np.array([0, 2, 5, 9, 12])
    forecast = _extrapolate('Линейный тренд', days, 100 + 10*days, [13, 14])
    np.testing.assert_allclose(forecast, [230, 240])


def test_metric_values_match_hand_calculation():
    result = metrics([100, 200, 300], [110, 180, 310])
    assert result['mae'] == pytest.approx(40/3)
    assert result['rmse'] == pytest.approx((600/3)**0.5)
    assert result['r2'] == pytest.approx(0.97)
