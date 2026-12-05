"""Отдельная проверка файла до его загрузки в приложение."""
from tools.validate_data import inspect_file


def test_validation_tool_reports_bad_price(tmp_path):
    path = tmp_path / 'catalog.csv'
    path.write_text('id,school,course,direction,course_total_rub,checked,page\na,S,C,D,-10,2026-01-01,https://example.org/a', encoding='utf-8')
    result = inspect_file(path, 'catalog')
    assert result['valid'] == 0 and result['rejected'] == 1
    assert result['errors'][0]['line'] == 2
