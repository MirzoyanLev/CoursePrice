"""Неудачная выгрузка не повреждает ранее записанный документ."""
from unittest.mock import patch
import pytest
from courseprice.reports import export_table


def test_export_failure_preserves_existing_file(tmp_path):
    path = tmp_path / 'old.xlsx'
    path.write_bytes(b'previous report')
    with patch('courseprice.reports.export_xlsx', side_effect=OSError('disk error')):
        with pytest.raises(OSError):
            export_table(path, 'Отчет', ['Курс'], [['Python']])
    assert path.read_bytes() == b'previous report'
    assert list(tmp_path.iterdir()) == [path]
