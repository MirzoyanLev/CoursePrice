"""Каталог, карточка курса, справочники и журнал импорта."""
from datetime import date
from pathlib import Path

from PySide6.QtCore import QDate, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLineEdit,
    QDateEdit, QLabel, QDialogButtonBox, QFileDialog, QTabWidget, QSplitter, QComboBox,
    QPlainTextEdit, QWidget, QScrollArea, QAbstractItemView, QSpinBox)

from .common import (Page, Panel, DataTable, Chart, button, label, combo, selected,
    set_combo, form_row, money, number, decimal, short_date, unix_dates, show_error,
    confirm, run_task)

CATALOG_COLUMNS = [
    ("title", "Курс", None), ("school", "Школа", None), ("category", "Направление", None),
    ("total", "Полная цена", money), ("duration", "Срок обучения", None),
    ("payment", "Платеж", money), ("observed_on", "Дата цены", short_date),
]
HISTORY_COLUMNS = [
    ("observed_on", "Дата", short_date), ("total", "Полная цена", money),
    ("payment", "Платеж", money), ("payment_per", "Период", None), ("old_price", "До скидки", money),
]


class CourseDetail(QDialog):
    def __init__(self, parent, api, course_id):
        super().__init__(parent)
        self.api = api
        self.data = api.get(f"/courses/{course_id}")
        self.setWindowTitle("Карточка курса")
        self.resize(880, 660)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        name = label(self.data["title"], "PageTitle")
        name.setWordWrap(True)
        layout.addWidget(name)
        layout.addWidget(label(self.data["school"]+" / "+self.data["category"], "Subtitle"))
        row = QHBoxLayout()
        price = label(money(self.data["total"]), "MetricValue")
        row.addWidget(price)
        row.addStretch()
        row.addWidget(button("Открыть источник", "external-link",
                             callback=lambda: QDesktopServices.openUrl(QUrl(self.data["page"]))))
        layout.addLayout(row)
        form = QFormLayout()
        for key, title in (("duration", "Продолжительность"), ("document", "Документ"),
                           ("guarantee", "Гарантия трудоустройства"), ("checked", "Дата карточки"),
                           ("source", "Источник")):
            value = label(str(self.data.get(key) or "Не указано"))
            value.setWordWrap(True)
            form.addRow(title, value)
        layout.addLayout(form)
        chart_panel = Panel("История полной стоимости")
        chart = Chart(dates=True)
        actual = [r for r in self.data["history"] if r["total"] is not None]
        if actual:
            chart.line(unix_dates([r["observed_on"] for r in actual]),
                       [r["total"]/1000 for r in actual])
            chart.setLabel("bottom", "Дата")
        else:
            chart.note("Полная стоимость не указана в источнике")
        chart_panel.content.addWidget(chart)
        layout.addWidget(chart_panel, 2)
        grid = DataTable(HISTORY_COLUMNS, list(reversed(self.data["history"])), stretch=0)
        layout.addWidget(grid, 1)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.button(QDialogButtonBox.StandardButton.Close).setText("Закрыть")
        close.rejected.connect(self.reject)
        layout.addWidget(close)


class CourseEditor(QDialog):
    def __init__(self, parent, api, record=None):
        super().__init__(parent)
        self.api = api
        self.record = record or {}
        self.setWindowTitle("Изменить курс" if record else "Новый курс")
        self.resize(640, 620)
        layout = QVBoxLayout(self)
        layout.addWidget(label(self.windowTitle(), "PageTitle"))
        layout.addWidget(label("Поля названия, школы, направления, даты и ссылки обязательны.", "Subtitle"))
        form = QFormLayout()
        self.fields = {}
        dicts = api.get("/dictionaries")
        for key, title, source_key in (
            ("course", "Название", "title"), ("school", "Школа", "school"),
            ("direction", "Направление", "category"), ("duration", "Срок обучения", "duration"),
            ("document", "Документ", "document"), ("guarantee", "Гарантия", "guarantee"),
            ("course_total_rub", "Полная стоимость, ₽", "total"),
            ("payment_rub", "Размер платежа, ₽", "payment"),
            ("payment_per", "Период платежа", "payment_per"),
            ("installment_months", "Рассрочка, мес.", "installment_months"),
            ("hour_price_rub", "Цена часа, ₽", "hour_price"),
            ("page", "Ссылка на источник", "page"),
        ):
            initial = self.record.get(source_key)
            if key in ("school", "direction"):
                field = combo(dicts["schools" if key == "school" else "categories"])
                field.setEditable(True)
                field.setCurrentText(str(initial or ""))
            else:
                field = QLineEdit(str(initial) if initial is not None else "")
            form_row(form, title, field)
            self.fields[key] = field
        self.day = QDateEdit(QDate.currentDate())
        self.day.setCalendarPopup(True)
        self.day.setDisplayFormat("yyyy-MM-dd")
        form_row(form, "Дата наблюдения", self.day)
        layout.addLayout(form)
        self.error = label("", "Error")
        self.error.setWordWrap(True)
        layout.addWidget(self.error)
        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(button("Отмена", callback=self.reject))
        buttons.addWidget(button("Сохранить", "save", True, self.save))
        layout.addLayout(buttons)
        self.fields["course"].setFocus()

    def save(self):
        payload = {}
        for key, widget in self.fields.items():
            payload[key] = widget.currentText() if isinstance(widget, QComboBox) else widget.text()
        payload["checked"] = self.day.date().toString("yyyy-MM-dd")
        try:
            if self.record:
                self.api.put(f"/courses/{self.record['id']}", payload)
            else:
                self.api.post("/courses", payload)
        except Exception as exc:
            self.error.setText(str(exc))
            return
        self.accept()


class CatalogPage(Page):
    def __init__(self, window):
        super().__init__(window, "Каталог курсов", "Рыночные предложения и проверяемые источники цен")
        self.page = 1
        self.sort = "title"
        self.desc = False
        self.total = 0
        self.actions.addWidget(button("Обновить", "refresh-cw", callback=self.reload))
        self.add = button("Новый курс", "plus", True, self.add_course)
        self.add.setVisible(self.api.can_edit)
        self.actions.addWidget(self.add)
        fields = QHBoxLayout()
        self.query = QLineEdit()
        self.query.setPlaceholderText("Название курса или школа")
        self.query.setAccessibleName("Поиск по каталогу")
        self.query.addAction(window.icon("search"), QLineEdit.ActionPosition.LeadingPosition)
        self.category = combo([], "Все направления")
        self.school = combo([], "Все школы")
        self.category.setMinimumWidth(170)
        self.school.setMinimumWidth(130)
        self.category.setAccessibleName("Направление")
        self.school.setAccessibleName("Школа")
        fields.addWidget(self.query, 2)
        fields.addWidget(self.category, 1)
        fields.addWidget(self.school, 1)
        self.min_price = QLineEdit()
        self.min_price.setPlaceholderText("Цена от, ₽")
        self.min_price.setMaximumWidth(110)
        self.max_price = QLineEdit()
        self.max_price.setPlaceholderText("Цена до, ₽")
        self.max_price.setMaximumWidth(110)
        fields.addWidget(self.min_price)
        fields.addWidget(self.max_price)
        fields.addWidget(button("Сброс", "x", callback=self.reset_filters))
        self.layout.addLayout(fields)
        self.grid = DataTable(CATALOG_COLUMNS, stretch=0, sort=False)
        for index, width in ((1,145),(2,165),(3,115),(4,160),(5,100),(6,108)):
            self.grid.setColumnWidth(index, width)
        self.grid.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.grid.doubleClicked.connect(self.open_detail)
        self.grid.horizontalHeader().sectionClicked.connect(self.change_sort)
        self.grid.horizontalHeader().setSortIndicatorShown(True)
        self.grid.horizontalHeader().setSortIndicator(0, Qt.SortOrder.AscendingOrder)
        self.layout.addWidget(self.grid, 1)
        foot = QHBoxLayout()
        foot.addWidget(button("Карточка", "external-link", callback=self.open_detail))
        self.edit = button("Изменить", "pencil", callback=self.edit_course)
        self.edit.setVisible(self.api.can_edit)
        foot.addWidget(self.edit)
        self.archive = button("В архив", "trash-2", callback=self.archive_course)
        self.archive.setVisible(self.api.can_edit)
        foot.addWidget(self.archive)
        foot.addWidget(button("Сравнить", "git-compare", callback=self.compare_selected))
        foot.addStretch()
        self.count = label("", "Muted")
        foot.addWidget(self.count)
        self.previous = button("Назад", callback=lambda: self.move(-1))
        self.next = button("Далее", callback=lambda: self.move(1))
        foot.addWidget(self.previous)
        foot.addWidget(self.next)
        self.layout.addLayout(foot)
        self.debounce = QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.setInterval(250)
        self.debounce.timeout.connect(self.first_page)
        for field in (self.query,self.min_price,self.max_price):
            field.textChanged.connect(lambda _: self.debounce.start())
        for field in (self.category,self.school):
            field.currentIndexChanged.connect(self.first_page)

    def parameters(self):
        return {"q": self.query.text(), "school": selected(self.school), "category": selected(self.category),
                "min_price": self.min_price.text(), "max_price": self.max_price.text(), "sort": self.sort,
                "desc": "1" if self.desc else "0", "page": self.page,
                "size": int(self.window.settings.get("page_size", "50"))}

    def refresh(self):
        dictionaries = self.api.get("/dictionaries")
        set_combo(self.school, dictionaries["schools"], "Все школы")
        set_combo(self.category, [x for x in dictionaries["categories"] if x != "Исторические позиции"],
                  "Все направления")
        data = self.api.get("/catalog", **self.parameters())
        self.total = data["total"]
        size = data["size"]
        if self.page > 1 and not data["rows"]:
            self.page = max(1, (self.total+size-1)//size)
            data = self.api.get("/catalog", **self.parameters())
        self.grid.fill(data["rows"])
        first = (self.page-1)*size+1 if self.total else 0
        self.count.setText(f"{first}–{min(self.page*size,self.total)} из {self.total}")
        self.previous.setEnabled(self.page > 1)
        self.next.setEnabled(self.page*size < self.total)

    def first_page(self, *_):
        self.page = 1
        self.reload()

    def reset_filters(self):
        for field in (self.query, self.min_price, self.max_price):
            field.clear()
        self.school.setCurrentIndex(0)
        self.category.setCurrentIndex(0)
        self.first_page()

    def set_school(self, value):
        self.refresh()
        self.school.setCurrentIndex(self.school.findData(value))
        self.first_page()

    def change_sort(self, column):
        mapping = {0:"title",1:"school",3:"price",4:"duration",6:"date"}
        new = mapping.get(column)
        if not new:
            return
        self.desc = not self.desc if self.sort == new else False
        self.sort = new
        self.grid.horizontalHeader().setSortIndicator(column, Qt.SortOrder.DescendingOrder
                                                       if self.desc else Qt.SortOrder.AscendingOrder)
        self.first_page()

    def move(self, delta):
        self.page += delta
        self.reload()

    def current(self):
        result = self.grid.current()
        if not result:
            self.notify("Выберите курс в таблице.")
        return result

    def open_detail(self, *_):
        course = self.current()
        if course:
            try:
                CourseDetail(self, self.api, course["id"]).exec()
            except Exception as exc:
                show_error(self, exc)

    def add_course(self):
        if CourseEditor(self, self.api).exec():
            self.reload()
            self.notify("Курс добавлен.")

    def edit_course(self):
        course = self.current()
        if course and CourseEditor(self, self.api, course).exec():
            self.reload()
            self.notify("Курс сохранен.")

    def archive_course(self):
        course = self.current()
        if course and confirm(self, "Архивирование", f"Убрать «{course['title']}» из активного каталога? История сохранится."):
            try:
                self.api.delete(f"/courses/{course['id']}")
                self.reload()
            except Exception as exc:
                show_error(self, exc)

    def compare_selected(self):
        ids = [self.grid.model_data.rows[i.row()]["id"] for i in self.grid.selectionModel().selectedRows()]
        if not ids:
            return self.notify("Выберите хотя бы один курс.")
        page = self.window.open_page("compare")
        page.add_ids(ids)


class SchoolPage(Page):
    def __init__(self, window):
        super().__init__(window, "Образовательные организации", "Сопоставление цен и масштаба предложений школ")
        self.actions.addWidget(button("Обновить", "refresh-cw", callback=self.reload))
        self.grid = DataTable([
            ("name","Школа",None),("count","Курсы",number),("priced","С ценой",number),
            ("median","Медиана",money),("min","Минимум",money),("max","Максимум",money),
        ], stretch=0)
        self.grid.doubleClicked.connect(self.open_school)
        self.layout.addWidget(self.grid, 2)
        panel = Panel("Школы с наибольшим числом предложений")
        self.chart = Chart(y_label="Количество курсов")
        panel.content.addWidget(self.chart)
        self.layout.addWidget(panel, 1)
        self.layout.addWidget(button("Открыть каталог выбранной школы", "arrow-right", True, self.open_school))

    def refresh(self):
        rows = self.api.get("/schools")
        self.grid.fill(rows)
        top = rows[:8]
        self.chart.update_theme()
        self.chart.bars(list(range(len(top))), [r["count"] for r in top],
                        [r["name"][:14] for r in top])

    def open_school(self, *_):
        row = self.grid.current()
        if row:
            self.window.open_page("catalog").set_school(row["name"])
        else:
            self.notify("Выберите школу в таблице.")


class ImportPage(Page):
    def __init__(self, window):
        super().__init__(window, "Импорт данных", "Проверка записей перед обновлением каталога и истории")
        self.content_text = ""
        self.file_name = ""
        self.kind = combo([("Каталог курсов", "catalog"), ("История цен", "history")])
        self.source = QLineEdit("https://kurs-radar.pro/")
        self.source_name = QLineEdit("Kurs-Radar")
        self.source_license = QLineEdit("CC BY 4.0")
        form = QFormLayout()
        self.file_field = QLineEdit()
        self.file_field.setReadOnly(True)
        line = QHBoxLayout()
        line.addWidget(self.file_field, 1)
        line.addWidget(button("Выбрать CSV", "folder-open", callback=self.pick))
        form.addRow("Файл", line)
        form_row(form, "Тип данных", self.kind)
        form_row(form, "Источник", self.source_name)
        form_row(form, "Ссылка", self.source)
        form_row(form, "Лицензия / условия", self.source_license)
        panel = Panel()
        panel.content.addLayout(form)
        self.layout.addWidget(panel)
        tools = QHBoxLayout()
        self.preview_button = button("Проверить", "search", callback=self.preview)
        self.import_button = button("Импортировать", "import", True, self.apply)
        self.import_button.setEnabled(False)
        tools.addWidget(self.preview_button)
        tools.addWidget(self.import_button)
        tools.addStretch()
        self.result = label("Выберите файл в формате CSV (UTF-8).", "Muted")
        tools.addWidget(self.result)
        self.layout.addLayout(tools)
        tabs = QTabWidget()
        self.rows = DataTable([
            ("title","Курс",None),("school","Школа",None),("day","Дата",None),
            ("total","Цена",money),("page","Источник",None),
        ], stretch=0)
        self.errors = DataTable([("line","Строка",number),("error","Причина",None)], stretch=1)
        self.log = DataTable([
            ("file_name","Файл",None),("kind","Тип",None),("accepted","Принято",number),
            ("rejected","Ошибок",number),("started_at","Дата",short_date),
        ], stretch=0)
        tabs.addTab(self.rows, "Предпросмотр")
        tabs.addTab(self.errors, "Ошибки")
        tabs.addTab(self.log, "Журнал импорта")
        self.layout.addWidget(tabs, 1)
        self.kind.currentIndexChanged.connect(lambda _: self.import_button.setEnabled(False))
        self.actions.addWidget(button("Схема CSV", "book-open", callback=self.show_schema))

    def refresh(self):
        self.log.fill(self.api.get("/imports"))

    def pick(self):
        path, _ = QFileDialog.getOpenFileName(self, "Открыть CSV", "", "CSV (*.csv)")
        if path:
            self.load_file(path)

    def load_file(self, path):
        try:
            if Path(path).stat().st_size > 12*1024*1024:
                raise ValueError("Размер файла не должен превышать 12 МБ.")
            self.content_text = Path(path).read_text(encoding="utf-8-sig")
            self.file_name = Path(path).name
            self.file_field.setText(str(path))
            self.import_button.setEnabled(False)
            self.result.setText("Файл открыт. Выполните проверку.")
            self.rows.fill([])
            self.errors.fill([])
        except Exception as exc:
            show_error(self, exc)

    def payload(self):
        if not self.content_text:
            raise ValueError("Сначала выберите CSV.")
        return {"content":self.content_text, "kind":selected(self.kind), "file_name":self.file_name,
                "source_url":self.source.text(), "source_name":self.source_name.text(),
                "license":self.source_license.text()}

    def preview(self):
        try:
            payload = self.payload()
        except Exception as exc:
            return show_error(self, exc)
        self.import_button.setEnabled(False)
        self.result.setText("Проверка...")
        run_task(self, lambda: self.api.post("/import/preview", payload, timeout=90),
                 self.preview_done, self.preview_button)

    def preview_done(self, data):
        self.rows.fill(data["rows"])
        self.errors.fill(data["errors"])
        self.result.setText(f"Корректных: {data['valid']}; ошибок: {data['rejected']}")
        self.import_button.setEnabled(data["valid"] > 0)

    def apply(self):
        try:
            payload = self.payload()
        except Exception as exc:
            return show_error(self, exc)
        if not confirm(self,"Импорт","Записать корректные строки в базу? Повторные наблюдения будут обновлены."):
            return
        self.result.setText("Запись в базу...")
        run_task(self, lambda: self.api.post("/import/apply", payload, timeout=150),
                 self.import_done, self.import_button)

    def import_done(self, data):
        self.result.setText(f"Импортировано: {data['accepted']}; ошибок: {data['rejected']}")
        self.errors.fill(data["errors"])
        self.refresh()
        self.notify("Импорт завершен.")

    def show_schema(self):
        from ..ingest import CATALOG_FIELDS, HISTORY_FIELDS
        from PySide6.QtWidgets import QMessageBox
        schema = "Каталог:\n"+", ".join(CATALOG_FIELDS)+"\n\nИстория:\n"+", ".join(HISTORY_FIELDS)
        QMessageBox.information(self, "Обязательные столбцы CSV", schema)

