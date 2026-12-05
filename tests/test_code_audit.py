"""Подсчет логических строк исключает комментарии и документацию."""
from tools.inspect_project import logical_lines


def test_logical_line_counter(tmp_path):
    path = tmp_path/'example.py'
    path.write_text('"""Описание модуля."""\n# Комментарий\n\nx = (\n  1 + 2\n)\ny = x * 3\n',encoding='utf-8')
    assert logical_lines(path) == 2
