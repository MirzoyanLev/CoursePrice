"""Проверки используемых в регрессии категориальных признаков."""
import pytest
from courseprice.ml import document_type, guarantee_type, FEATURES


@pytest.mark.parametrize('label,expected', [('Диплом магистра', 'Магистратура'),
    ('Диплом бакалавра', 'Бакалавриат'), ('Удостоверение о повышении квалификации', 'Повышение квалификации'),
    ('Диплом о переподготовке', 'Переподготовка'), (None, 'Не указан')])
def test_document_grouping(label, expected):
    assert document_type(label) == expected


@pytest.mark.parametrize('label,expected', [('Нет гарантии', 'Нет'), ('Гарантия трудоустройства', 'Заявлена'), ('', 'Не указана')])
def test_employment_guarantee_grouping(label, expected):
    assert guarantee_type(label) == expected


def test_target_and_derived_prices_are_not_input_features():
    assert not {'total', 'hour_price', 'payment', 'old_price'}.intersection(FEATURES)
