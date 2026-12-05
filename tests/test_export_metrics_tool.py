"""Метрики выгружаются напрямую из выбранного набора."""
import csv
import pytest
from courseprice.config import DEMO_DB
from tools.export_model_metrics import export_metrics


def test_export_seed_metrics(tmp_path):
    file = tmp_path/'metrics.csv'
    export_metrics(DEMO_DB,file,1)
    with file.open(encoding='utf-8-sig',newline='') as stream:
        rows = list(csv.reader(stream,delimiter=';'))
    assert len(rows)==5 and rows[1][0]=='Градиентный бустинг'
    with pytest.raises(ValueError):
        export_metrics(DEMO_DB,tmp_path/'missing.csv',999999)
