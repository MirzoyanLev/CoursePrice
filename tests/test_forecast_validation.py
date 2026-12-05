"""Горизонт и число реально проверенных срезов исторического ряда."""
from datetime import date
from unittest.mock import Mock, patch
import numpy as np
import pytest
from courseprice.ml import temporal_forecast


@pytest.mark.parametrize('horizon', [True, 1.5, '2.5', float('nan'), 0, 15])
def test_invalid_horizon_rejected(horizon):
    with pytest.raises(ValueError):
        temporal_forecast(None, 1, 1, horizon)


def test_validation_points_counts_only_evaluated_windows():
    days = np.array([0,1,2,3,4,5,20,21])
    dates = [date.fromordinal(date(2026,1,1).toordinal()+int(d)) for d in days]
    values = np.arange(len(days))*100+1000
    with patch('courseprice.ml._history_values', return_value=(dates, days, values)):
        result = temporal_forecast(Mock(), 1, 1, 1)
    assert result['validation_points'] == 2
    assert len(result['points']) == 1
