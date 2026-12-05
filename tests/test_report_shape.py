"""Экспорт не создает неполные отчеты при неправильном составе строк."""
import pytest
from courseprice.reports import export_table


@pytest.mark.parametrize('suffix', ['csv', 'xlsx', 'docx'])
def test_mismatched_row_is_rejected_before_writing(tmp_path, suffix):
    file = tmp_path / f'report.{suffix}'
    with pytest.raises(ValueError):
        export_table(file, 'Отчет', ['Курс', 'Цена'], [['Python']])
    assert not file.exists()
