"""Подготовка файлов вне базы данных; формулы Excel не подставляются из текста."""
from datetime import datetime
from pathlib import Path
import csv
import os
import tempfile

from docx import Document
from docx.shared import Cm, Pt, RGBColor
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


def safe_cell(value):
    # Тексты из источников записываются как данные, а не формулы Excel.
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def doc_value(value):
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:,.2f}".replace(",", " ").replace(".", ",")
    return str(value)


def export_table(path, title, columns, rows, note=""):
    path = Path(path)
    columns = list(columns)
    rows = list(rows)
    if not columns:
        raise ValueError("Отчет должен содержать хотя бы один столбец.")
    if any(len(row) != len(columns) for row in rows):
        raise ValueError("Количество значений строки не соответствует столбцам отчета.")
    suffix = path.suffix.lower()
    if suffix not in (".xlsx", ".docx", ".csv"):
        raise ValueError("Поддерживаются форматы DOCX, XLSX и CSV.")
    # Готовим документ рядом с целевым файлом; прежний отчет остается
    # нетронутым, если запись или формирование завершились ошибкой.
    fd, name = tempfile.mkstemp(prefix=".courseprice-", suffix=suffix, dir=path.parent)
    os.close(fd)
    temporary = Path(name)
    try:
        if suffix == ".xlsx":
            export_xlsx(temporary, title, columns, rows, note)
        elif suffix == ".docx":
            export_docx(temporary, title, columns, rows, note)
        else:
            export_csv(temporary, columns, rows)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def export_xlsx(path, title, columns, rows, note):
    book = Workbook()
    sheet = book.active
    sheet.title = "Данные"
    sheet.append(columns)
    for cell in sheet[1]:
        cell.font = Font(name="Arial", color="FFFFFF", bold=True)
        cell.fill = PatternFill("solid", fgColor="24454B")
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    for row in rows:
        sheet.append([safe_cell(v) for v in row])
    for index, name in enumerate(columns, 1):
        length = max([len(str(name))] + [len(str(row[index-1] or "")) for row in rows[:150]])
        sheet.column_dimensions[get_column_letter(index)].width = min(58, max(14, length+3))
    for line in sheet.iter_rows(min_row=2):
        for cell in line:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            if isinstance(cell.value, (int, float)):
                cell.number_format = "#,##0.00"
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    meta = book.create_sheet("Описание")
    meta.append(["Отчет", title])
    meta.append(["Создан", datetime.now().isoformat(timespec="seconds")])
    meta.append(["Источник", "https://kurs-radar.pro/ (CC BY 4.0); также ручные и импортированные записи"])
    meta.append(["Примечание", note])
    meta.column_dimensions["A"].width = 22
    meta.column_dimensions["B"].width = 100
    meta["B4"].alignment = Alignment(wrap_text=True)
    book.save(path)


def export_docx(path, title, columns, rows, note):
    document = Document()
    section = document.sections[0]
    section.top_margin = Cm(1.7)
    section.bottom_margin = Cm(1.7)
    section.left_margin = Cm(1.8)
    section.right_margin = Cm(1.8)
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    if len(columns) >= 5:
        section.page_width = Cm(29.7)
        section.page_height = Cm(21)
    style = document.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(11)
    title_p = document.add_heading(title, 0)
    title_p.runs[0].font.color.rgb = RGBColor.from_string("24454B")
    document.add_paragraph("Сформировано: " + datetime.now().strftime("%d.%m.%Y %H:%M"))
    document.add_paragraph("Источник исходного набора: Kurs-Radar (https://kurs-radar.pro/), CC BY 4.0.")
    if note:
        document.add_paragraph(note)
    document.add_paragraph(f"Количество записей: {len(rows)}.")
    table = document.add_table(rows=1, cols=len(columns))
    table.style = "Table Grid"
    from docx.oxml import OxmlElement
    table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    for cell, label in zip(table.rows[0].cells, columns):
        cell.text = label
        for run in cell.paragraphs[0].runs:
            run.bold = True
    for row in rows:
        cells = table.add_row().cells
        for cell, value in zip(cells, row):
            cell.text = doc_value(value)
    document.save(path)


def export_csv(path, columns, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, delimiter=";")
        writer.writerow(columns)
        writer.writerows([[safe_cell(x) for x in row] for row in rows])

