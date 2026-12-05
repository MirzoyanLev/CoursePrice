"""Проверки структуры выходных документов, включая пустую выборку."""
import csv

from docx import Document
from openpyxl import load_workbook
import pytest

from courseprice.reports import export_table


def test_csv_preserves_delimiters_and_line_breaks(tmp_path):
    path = tmp_path / 'export.csv'
    export_table(path, 'Отчет', ['Курс', 'Цена'], [['Python; SQL\nПрактика', 12345]])
    with path.open(encoding='utf-8-sig', newline='') as stream:
        assert list(csv.reader(stream, delimiter=';')) == [['Курс', 'Цена'], ['Python; SQL\nПрактика', '12345']]


def test_xlsx_metadata_for_empty_selection(tmp_path):
    path = tmp_path / 'empty.xlsx'
    export_table(path, 'Пустая выборка', ['Курс', 'Цена'], [], 'Нет подходящих записей')
    with_book = load_workbook(path)
    assert with_book['Данные'].max_row == 1
    assert with_book['Описание']['B1'].value == 'Пустая выборка'
    assert with_book['Описание']['B4'].value == 'Нет подходящих записей'
    with_book.close()


def test_docx_preserves_unknown_price(tmp_path):
    path = tmp_path / 'report.docx'
    export_table(path, 'Каталог', ['Курс', 'Цена'], [['Python', None]])
    assert Document(path).tables[0].cell(1, 1).text == '—'


def test_unsupported_export_format_is_rejected(tmp_path):
    with pytest.raises(ValueError):
        export_table(tmp_path / 'export.txt', 'Отчет', ['Курс'], [])
