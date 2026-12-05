"""Формат страницы и повторение заголовка длинного отчета."""
from docx import Document
from docx.shared import Cm
import csv
from courseprice.reports import export_table


def test_docx_uses_a4_and_repeats_table_header(tmp_path):
    path = tmp_path / 'report.docx'
    export_table(path, 'Отчет', ['Курс'], [['Python']])
    document = Document(path)
    assert abs(document.sections[0].page_width - Cm(21)) < 1000
    assert document.tables[0].rows[0]._tr.xpath('./w:trPr/w:tblHeader')


def test_generator_rows_are_all_exported(tmp_path):
    path = tmp_path / 'report.csv'
    export_table(path, 'Отчет', ['Цена'], ([i] for i in range(3)))
    with path.open(encoding='utf-8-sig', newline='') as stream:
        assert list(csv.reader(stream, delimiter=';')) == [['Цена'], ['0'], ['1'], ['2']]
