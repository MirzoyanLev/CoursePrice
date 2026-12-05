"""Номера ошибок соответствуют физическим строкам исходного файла."""
from courseprice.ingest import parse_csv


def test_error_after_quoted_multiline_field():
    content = 'id,school,course,direction,course_total_rub,checked,page\na,S,"Первый\nкурс",D,100,2026-01-01,https://example.org/a\nb,S,Другой,D,-5,2026-01-01,https://example.org/b'
    rows, errors = parse_csv(content, 'catalog')
    assert len(rows) == 1 and errors[0]['line'] == 4
