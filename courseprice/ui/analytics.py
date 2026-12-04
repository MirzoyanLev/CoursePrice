"""Рабочие формы исследования рынка и прогнозирования."""
import json
import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QHBoxLayout, QVBoxLayout, QFormLayout, QFrame, QLineEdit,
    QDialog, QDoubleSpinBox, QSpinBox, QSplitter, QComboBox, QTabWidget, QInputDialog,
    QCheckBox, QPlainTextEdit, QWidget)

from . import theme
from .common import (Page, Panel, DataTable, Chart, button, label, combo, selected,
    set_combo, form_row, money, number, decimal, percent, short_date, unix_dates,
    show_error, run_task, confirm)
from .catalog import CourseDetail


class DashboardPage(Page):
    def __init__(self, window):
        super().__init__(window, "Обзор рынка", "Мониторинг стоимости образовательных программ")
        self.category = combo([], "Все направления")
        self.category.setMinimumWidth(210)
        self.actions.addWidget(self.category)
        self.actions.addWidget(button("Обновить", "refresh-cw", callback=self.reload))
        strip = Panel()
        metrics = QHBoxLayout()
        self.metrics = {}
        for key, title in (("courses", "Активные курсы"), ("median", "Медианная цена"),
                           ("schools", "Онлайн-школы"), ("priced", "Курсы с ценой")):
            column = QVBoxLayout()
            column.setContentsMargins(8, 0, 8, 0)
            column.addWidget(label(title, "MetricLabel"))
            value = label("—", "MetricValue")
            self.metrics[key] = value
            column.addWidget(value)
            metrics.addLayout(column, 1)
            if key != "priced":
                line = QFrame()
                line.setFrameShape(QFrame.Shape.VLine)
                line.setStyleSheet("color:"+theme.palette().border)
                metrics.addWidget(line)
        strip.content.addLayout(metrics)
        self.layout.addWidget(strip)
        top = QSplitter(Qt.Orientation.Horizontal)
        market = Panel("Динамика медианной цены")
        self.trend = Chart(dates=True)
        market.content.addWidget(self.trend, 1)
        self.trend_note = label("", "Muted")
        self.trend_note.setWordWrap(True)
        market.content.addWidget(self.trend_note)
        top.addWidget(market)
        categories = Panel("Направления")
        self.category_grid = DataTable([("name","Направление",None),("count","Курсов",number),
                                        ("median","Медиана",money)], stretch=0)
        self.category_grid.setColumnWidth(1,72)
        self.category_grid.setColumnWidth(2,106)
        categories.content.addWidget(self.category_grid)
        top.addWidget(categories)
        top.setSizes([610,450])
        self.layout.addWidget(top, 3)
        bottom = QSplitter(Qt.Orientation.Horizontal)
        dist = Panel("Распределение полной стоимости")
        self.hist = Chart(y_label="Количество курсов")
        self.hist.setLabel("bottom", "Цена, тыс. ₽")
        dist.content.addWidget(self.hist)
        bottom.addWidget(dist)
        changes = Panel("Наибольшие изменения цен")
        self.changes = DataTable([("title","Курс",None),("first","Было",money),
                                  ("last","Стало",money),("change","Изм., %",percent)],stretch=0)
        self.changes.setColumnWidth(1,94)
        self.changes.setColumnWidth(2,94)
        self.changes.setColumnWidth(3,76)
        self.changes.doubleClicked.connect(self.details)
        changes.content.addWidget(self.changes)
        bottom.addWidget(changes)
        bottom.setSizes([440,570])
        self.layout.addWidget(bottom, 2)
        self.category.currentIndexChanged.connect(self.reload)

    def refresh(self):
        dictionaries = self.api.get("/dictionaries")
        set_combo(self.category, [c for c in dictionaries["categories"] if c != "Исторические позиции"],
                  "Все направления")
        data = self.api.get("/dashboard", category=selected(self.category))
        for key, value in self.metrics.items():
            value.setText(money(data[key]) if key == "median" else number(data[key]))
        self.category_grid.fill(data["categories"])
        self.changes.fill(data["changes"])
        trend = data["trend"]
        self.trend.update_theme()
        self.trend.clear()
        if trend:
            self.trend.line(unix_dates([r["date"] for r in trend]), [r["median"]/1000 for r in trend])
            self.trend.enableAutoRange()
            self.trend_note.setText(f"{trend[0]['date']} — {trend[-1]['date']}  |  "
                                    f"Последний день: {trend[-1]['n']} цен. Состав выборки меняется.")
        else:
            self.trend.note("Нет наблюдений")
            self.trend_note.setText("Загрузите историю цен.")
        self.hist.update_theme()
        self.hist.clear()
        prices = np.array(data["prices"], dtype=float)/1000
        if len(prices):
            # Последний интервал объединяет длинный хвост, чтобы он не скрывал основную массу.
            bounds = [0,50,100,200,500,np.inf]
            counts, _ = np.histogram(prices, bins=bounds)
            names = ["0–50","50–100","100–200","200–500","500+"]
            self.hist.bars(list(range(len(counts))), counts, names)
        else:
            self.hist.note("Нет полных цен")

    def details(self, *_):
        row = self.changes.current()
        if row:
            CourseDetail(self, self.api, row["id"]).exec()


class CoursePicker(QDialog):
    def __init__(self, parent, api, multiple=False):
        super().__init__(parent)
        self.api = api
        self.multiple = multiple
        self.ids = []
        self.setWindowTitle("Выбор курсов")
        self.resize(850, 530)
        layout = QVBoxLayout(self)
        layout.addWidget(label("Выбор курсов", "PageTitle"))
        row = QHBoxLayout()
        self.query = QLineEdit()
        self.query.setPlaceholderText("Название курса или школа")
        self.category = combo(api.get("/dictionaries")["categories"], "Все направления")
        row.addWidget(self.query, 2)
        row.addWidget(self.category, 1)
        row.addWidget(button("Найти","search",callback=self.refresh))
        layout.addLayout(row)
        self.grid = DataTable([("title","Курс",None),("school","Школа",None),
                                ("total","Цена",money),("category","Направление",None)], stretch=0)
        for index,width in ((1,135),(2,115),(3,200)):
            self.grid.setColumnWidth(index,width)
        if multiple:
            from PySide6.QtWidgets import QAbstractItemView
            self.grid.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.grid.doubleClicked.connect(self.choose)
        layout.addWidget(self.grid, 1)
        footer = QHBoxLayout()
        footer.addWidget(label("Ctrl / Shift: несколько позиций" if multiple else "Выберите одну позицию", "Muted"))
        footer.addStretch()
        footer.addWidget(button("Отмена", callback=self.reject))
        footer.addWidget(button("Выбрать", "check", True, self.choose))
        layout.addLayout(footer)
        self.query.returnPressed.connect(self.refresh)
        self.category.currentIndexChanged.connect(self.refresh)
        self.refresh()

    def refresh(self, *_):
        self.grid.fill(self.api.get("/catalog/all",q=self.query.text(),
                                    category=selected(self.category))["rows"])

    def choose(self, *_):
        self.ids = [self.grid.model_data.rows[i.row()]["id"] for i in self.grid.selectionModel().selectedRows()]
        if self.ids:
            self.accept()


class HistoryPage(Page):
    def __init__(self, window):
        super().__init__(window, "История цен", "Наблюдения из открытого источника и прогноз на 1–14 дней")
        self.course_id = None
        row = QHBoxLayout()
        self.course_label = label("Выберите конкретный курс", "Section")
        self.course_label.setWordWrap(True)
        row.addWidget(self.course_label, 1)
        row.addWidget(button("Выбрать курс", "search", callback=self.pick))
        row.addWidget(button("Карточка", "external-link", callback=self.card))
        self.layout.addLayout(row)
        panel = Panel("Стоимость курса по датам")
        self.chart = Chart(dates=True)
        panel.content.addWidget(self.chart, 1)
        self.note = label("История отражает фактически опубликованные цены.", "Muted")
        self.note.setWordWrap(True)
        panel.content.addWidget(self.note)
        self.layout.addWidget(panel, 3)
        controls = QHBoxLayout()
        controls.addWidget(label("Горизонт, дней"))
        self.horizon = QSpinBox()
        self.horizon.setRange(1,14)
        self.horizon.setValue(int(window.settings.get("horizon","7")))
        controls.addWidget(self.horizon)
        self.forecast_button = button("Рассчитать прогноз", "chart-line", True, self.forecast)
        controls.addWidget(self.forecast_button)
        controls.addStretch()
        self.status = label("", "Muted")
        controls.addWidget(self.status)
        self.layout.addLayout(controls)
        tabs = QTabWidget()
        self.history = DataTable([("observed_on","Дата",None),("total","Полная стоимость",money),
                                  ("old_price","До скидки",money),("payment","Платеж",money),
                                  ("payment_per","Период",None)], stretch=0)
        self.future = DataTable([("date","Дата прогноза",None),("estimate","Оценка",money),
                                 ("lower","Нижняя граница",money),("upper","Верхняя граница",money)], stretch=0)
        tabs.addTab(self.history, "Фактические наблюдения")
        tabs.addTab(self.future, "Прогноз")
        self.tabs = tabs
        self.layout.addWidget(tabs,2)
        self.actions.addWidget(button("Обновить", "refresh-cw", callback=self.reload))

    def refresh(self):
        if not self.course_id:
            data = self.api.get("/dashboard")
            if data["changes"]:
                self.course_id = data["changes"][0]["id"]
            else:
                rows = self.api.get("/catalog",size=10)["rows"]
                if rows:
                    self.course_id = rows[0]["id"]
        if self.course_id:
            self.load_course()

    def pick(self):
        dialog = CoursePicker(self, self.api)
        if dialog.exec():
            self.course_id = dialog.ids[0]
            self.load_course()

    def card(self):
        if self.course_id:
            CourseDetail(self,self.api,self.course_id).exec()

    def load_course(self):
        self.data = self.api.get(f"/courses/{self.course_id}")
        self.course_label.setText(self.data["title"]+" / "+self.data["school"])
        self.actual = [r for r in self.data["history"] if r["total"] is not None]
        self.history.fill(list(reversed(self.data["history"])))
        self.future.fill([])
        self.status.setText("")
        self.chart.update_theme()
        self.draw_actual()
        self.note.setText(f"Фактические полные цены: {len(self.actual)}. "
                          "Прогноз строится от последней даты ряда, не от системной даты.")

    def draw_actual(self):
        self.chart.clear()
        if self.actual:
            self.chart.line(unix_dates([x["observed_on"] for x in self.actual]),
                            [x["total"]/1000 for x in self.actual])
            self.chart.enableAutoRange()
        else:
            self.chart.note("Нет наблюдений с полной ценой")

    def forecast(self):
        if not self.course_id:
            return self.notify("Выберите курс.")
        try:
            data = self.api.post("/forecast",{"course_id":self.course_id,"horizon":self.horizon.value()})
        except Exception as exc:
            return show_error(self,exc)
        self.last_forecast = data
        self.draw_actual()
        points = data["points"]
        dates = [data["last_date"],*[r["date"] for r in points]]
        price = [data["last_price"],*[r["estimate"] for r in points]]
        self.chart.line(unix_dates(dates), [x/1000 for x in price], secondary=True, dashed=True)
        self.chart.line(unix_dates([r["date"] for r in points]), [r["upper"]/1000 for r in points],
                        secondary=True, dashed=True, symbols=False)
        self.chart.line(unix_dates([r["date"] for r in points]), [r["lower"]/1000 for r in points],
                        secondary=True, dashed=True, symbols=False)
        self.future.fill(points)
        self.tabs.setCurrentIndex(1)
        backtest = data["backtest"][data["method"]]["mae"]
        self.status.setText(f"MAE проверки: {money(backtest)}")
        suffix = " Ряд постоянный; нет оснований прогнозировать изменение." if data["unique_prices"] == 1 else ""
        self.note.setText(f"{data['method']}; проверка на {data['backtest'][data['method']]['n']} прогнозах из прошлых дат. "
                          "Пунктир: прогноз и эмпирические границы." + suffix)
        self.chart.enableAutoRange()
        self.notify("Прогноз записан в личную историю.")


class ComparePage(Page):
    def __init__(self, window):
        super().__init__(window, "Сравнение курсов", "Сопоставление от двух до шести программ")
        self.ids = []
        tools = QHBoxLayout()
        tools.addWidget(button("Добавить", "plus", True, self.pick))
        tools.addWidget(button("Убрать выбранный", "trash-2", callback=self.remove))
        tools.addWidget(button("Сохранить набор", "save", callback=self.save))
        tools.addStretch()
        self.saved = combo([], "Сохраненные наборы")
        tools.addWidget(self.saved)
        tools.addWidget(button("Открыть", "folder-open", callback=self.restore))
        tools.addWidget(button("Удалить набор", "x", callback=self.delete_saved))
        self.layout.addLayout(tools)
        self.grid = DataTable([("position","№",number),("title","Курс",None),("school","Школа",None),("category","Направление",None),
                                ("total","Цена",money),("duration","Срок",None),
                                ("hour_price","Цена часа",money)], stretch=1)
        self.grid.setColumnWidth(0,45)
        self.layout.addWidget(self.grid,2)
        graph = Panel("Полная стоимость по выбранным программам")
        self.chart = Chart()
        graph.content.addWidget(self.chart)
        self.layout.addWidget(graph,2)
        self.summary = label("Добавьте программы из каталога.", "Muted")
        self.layout.addWidget(self.summary)

    def refresh(self):
        self.saved_rows = self.api.get("/comparisons")
        set_combo(self.saved,[(r["title"],r["id"]) for r in self.saved_rows],"Сохраненные наборы")
        self.reload_courses()

    def add_ids(self, ids):
        merged = list(dict.fromkeys([*self.ids,*ids]))
        if len(merged)>6:
            self.notify("Не более шести курсов; добавлены первые шесть.")
        self.ids = merged[:6]
        self.reload_courses()

    def pick(self):
        dialog = CoursePicker(self,self.api,True)
        if dialog.exec():
            self.add_ids(dialog.ids)

    def reload_courses(self):
        self.rows = [{**self.api.get(f"/courses/{course_id}"),"position":i}
                     for i,course_id in enumerate(self.ids,1)]
        self.grid.fill(self.rows)
        self.chart.update_theme()
        prices = [r for r in self.rows if r["total"] is not None]
        if prices:
            self.chart.bars(list(range(len(prices))), [r["total"]/1000 for r in prices],
                            [f"{r['position']}. {r['school'][:13]}" for r in prices])
            low, high = min(r["total"] for r in prices), max(r["total"] for r in prices)
            self.summary.setText(f"{len(self.rows)} курсов; диапазон {money(low)} – {money(high)}; "
                                 f"разница {money(high-low)}")
        else:
            self.chart.note("Добавьте курсы с полной стоимостью")
            self.summary.setText("Для сравнения выберите программы.")

    def remove(self):
        row = self.grid.current()
        if row:
            self.ids.remove(row["id"])
            self.reload_courses()

    def save(self):
        if len(self.ids)<2:
            return self.notify("Выберите минимум два курса.")
        name,ok = QInputDialog.getText(self,"Сохранить сравнение","Название набора")
        if ok and name.strip():
            self.api.post("/comparisons",{"title":name,"ids":self.ids})
            self.refresh()
            self.notify("Сравнение сохранено.")

    def restore(self):
        record = next((r for r in self.saved_rows if r["id"]==selected(self.saved)),None)
        if record:
            self.ids = json.loads(record["course_ids"])
            self.reload_courses()

    def delete_saved(self):
        key = selected(self.saved)
        if key and confirm(self,"Удалить набор","Удалить сохраненное сравнение? Курсы останутся в каталоге."):
            self.api.delete(f"/comparisons/{key}")
            self.refresh()


SCORE_COLUMNS = [("name","Модель",None),("cv_mae","MAE CV, ₽",money),
                 ("mae","MAE тест, ₽",money),("rmse","RMSE, ₽",money),("r2","R²",decimal)]


class TrainingPage(Page):
    def __init__(self, window):
        super().__init__(window,"Обучение моделей","Регрессия полной стоимости по наблюдаемым характеристикам")
        controls = QHBoxLayout()
        controls.addWidget(label("Случайное зерно"))
        self.seed = QSpinBox()
        self.seed.setRange(0,999999)
        self.seed.setValue(42)
        controls.addWidget(self.seed)
        self.train_button = button("Обучить модели","brain-circuit",True,self.train)
        controls.addWidget(self.train_button)
        controls.addStretch()
        self.running = label("","Muted")
        controls.addWidget(self.running)
        self.layout.addLayout(controls)
        self.stats = label("","Section")
        self.layout.addWidget(self.stats)
        self.scores = DataTable(SCORE_COLUMNS,stretch=0)
        self.layout.addWidget(self.scores, 2)
        graph = Panel("Ошибка кросс-валидации")
        self.chart = Chart(y_label="MAE, тыс. ₽")
        graph.content.addWidget(self.chart)
        self.layout.addWidget(graph,2)
        explanation = label("80% — обучение и 5-блочная проверка; 20% — независимый тест. "
                            "Выбор алгоритма по MAE кросс-валидации. Цена рассрочки и цена часа "
                            "не используются как признаки. Модели сохраняются автоматически.","Muted")
        explanation.setWordWrap(True)
        self.layout.addWidget(explanation)
        self.actions.addWidget(button("Метрики тестирования","chart-scatter",
                                      callback=lambda:self.window.open_page("evaluation")))
        self.actions.addWidget(button("Обновить","refresh-cw",callback=self.reload))

    def refresh(self):
        self.display(self.api.get("/models"))

    def display(self,data):
        self.scores.fill(data["scores"])
        self.chart.update_theme()
        if data["run"]:
            run = data["run"]
            self.stats.setText(f"Набор № {run['id']}  |  {run['sample_count']} курсов  |  "
                               f"Обучение {run['train_count']}, тест {run['test_count']}  |  {run['best_name']}")
            self.chart.bars(list(range(len(data["scores"]))),[r["cv_mae"]/1000 for r in data["scores"]],
                            [r["name"] for r in data["scores"]])
        else:
            self.stats.setText("Модели еще не обучены.")
            self.chart.note("Запустите обучение")

    def train(self):
        seed = self.seed.value()
        self.running.setText("Обучение и кросс-валидация...")
        run_task(self,lambda:self.api.post("/models/train",{"seed":seed},timeout=600),self.trained,
                 self.train_button,self.failed)

    def trained(self,data):
        self.running.setText("Обучение завершено")
        self.display(data)
        self.notify("Новый набор моделей сохранен.")

    def failed(self,error):
        self.running.setText("Обучение не выполнено")
        show_error(self,error)


class PredictPage(Page):
    def __init__(self,window):
        super().__init__(window,"Прогноз стоимости","Рыночная оценка по параметрам нового или существующего курса")
        self.school = combo([])
        self.category = combo([])
        self.months = QDoubleSpinBox()
        self.months.setRange(0.1,120)
        self.months.setDecimals(1)
        self.months.setValue(6.0)
        self.unknown = QCheckBox("Срок не указан")
        self.unknown.toggled.connect(lambda checked:self.months.setEnabled(not checked))
        self.document = combo(["Не указан","Сертификат","Переподготовка","Повышение квалификации",
                               "Бакалавриат","Магистратура","СПО","Другой диплом"])
        self.guarantee = combo(["Не указана","Нет","Заявлена"])
        self.model = combo([])
        params = Panel("Параметры курса")
        form = QFormLayout()
        form_row(form,"Школа",self.school)
        form_row(form,"Направление",self.category)
        period = QHBoxLayout()
        period.addWidget(self.months)
        period.addWidget(self.unknown)
        form.addRow("Продолжительность, мес.",period)
        form_row(form,"Документ",self.document)
        form_row(form,"Гарантия",self.guarantee)
        form_row(form,"Модель",self.model)
        params.content.addLayout(form)
        params.content.addWidget(button("Заполнить из каталога","search",callback=self.pick))
        self.calculate = button("Рассчитать стоимость","target",True,self.predict)
        params.content.addWidget(self.calculate)
        result = Panel("Результат расчета")
        self.estimate = label("— ₽","MetricValue")
        result.content.addWidget(self.estimate)
        self.bounds = label("Диапазон ошибки появится после расчета.","Muted")
        self.bounds.setWordWrap(True)
        result.content.addWidget(self.bounds)
        self.method = label("","Section")
        self.method.setWordWrap(True)
        result.content.addWidget(self.method)
        self.chart = Chart(y_label="Стоимость, тыс. ₽")
        result.content.addWidget(self.chart,1)
        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(params)
        split.addWidget(result)
        split.setSizes([510,590])
        self.layout.addWidget(split,3)
        peers = Panel("Близкие предложения выбранного направления")
        self.grid = DataTable([("position","№",number),("title","Курс",None),("school","Школа",None),
                                ("total","Полная цена",money),("duration_months","Срок, мес.",decimal)],stretch=1)
        self.grid.setColumnWidth(0,45)
        peers.content.addWidget(self.grid)
        self.layout.addWidget(peers,2)
        self.actions.addWidget(button("Мои расчеты","clock",callback=lambda:self.window.open_page("profile")))

    def refresh(self):
        dictionaries = self.api.get("/dictionaries")
        set_combo(self.school,dictionaries["schools"],previous=selected(self.school) or "Skillbox")
        set_combo(self.category,[c for c in dictionaries["categories"] if c!="Исторические позиции"],
                  previous=selected(self.category) or "Python-разработка")
        info = self.api.get("/models")
        self.run_id = info["run"]["id"] if info["run"] else None
        entries = [(r["name"],r["name"]) for r in info["scores"]]
        set_combo(self.model,entries,previous=info["run"]["best_name"] if info["run"] else "")
        self.calculate.setEnabled(bool(self.run_id))
        if not self.run_id:
            self.method.setText("Вначале обучите модели.")

    def pick(self):
        from ..ml import document_type, guarantee_type
        picker = CoursePicker(self,self.api)
        if picker.exec():
            record = self.api.get(f"/courses/{picker.ids[0]}")
            self.school.setCurrentIndex(self.school.findData(record["school"]))
            self.category.setCurrentIndex(self.category.findData(record["category"]))
            self.unknown.setChecked(record["duration_months"] is None)
            if record["duration_months"]:
                self.months.setValue(record["duration_months"])
            self.document.setCurrentText(document_type(record["document"]))
            self.guarantee.setCurrentText(guarantee_type(record["guarantee"]))
            self.method.setText("Фактическая цена выбранного курса: "+money(record["total"]))

    def predict(self):
        payload = {"features":{"school":selected(self.school),"category":selected(self.category),
                    "duration_months":None if self.unknown.isChecked() else self.months.value(),
                    "document_type":selected(self.document),"guarantee_type":selected(self.guarantee)},
                   "model":selected(self.model),"run_id":self.run_id}
        try:
            result = self.api.post("/predict",payload)
        except Exception as exc:
            return show_error(self,exc)
        self.last_result = result
        self.estimate.setText(money(result["estimate"]))
        note = "" if result["known_combination"] else " Школа и направление не встречались вместе в каталоге."
        self.bounds.setText(f"Эмпирический диапазон: {money(result['lower'])} – {money(result['upper'])}. "
                            "Не является гарантированным доверительным интервалом." + note)
        self.method.setText(f"{result['model']}  |  MAE теста: {money(result['test_mae'])}")
        self.grid.fill([{**row,"position":i} for i,row in enumerate(result["peers"],1)])
        self.chart.update_theme()
        prices = [result["estimate"],*[r["total"] for r in result["peers"][:4]]]
        self.chart.bars(list(range(len(prices))),[x/1000 for x in prices],
                        ["Прогноз",*[f"{i}. {r['school'][:10]}" for i,r in enumerate(result["peers"][:4],1)]],
                        highlight=0)
        self.notify("Расчет сохранен.")


class EvaluationPage(Page):
    def __init__(self,window):
        super().__init__(window,"Качество прогнозирования","Независимая тестовая выборка и остатки регрессии")
        self.run = combo([])
        self.choice = combo([])
        self.actions.addWidget(self.run)
        self.actions.addWidget(self.choice)
        self.grid = DataTable(SCORE_COLUMNS,stretch=0)
        self.layout.addWidget(self.grid,1)
        figures = QSplitter(Qt.Orientation.Horizontal)
        fit = Panel("Фактическая и расчетная цена")
        self.scatter = Chart(y_label="Прогноз, тыс. ₽")
        self.scatter.setLabel("bottom","Факт, тыс. ₽")
        fit.content.addWidget(self.scatter)
        figures.addWidget(fit)
        errors = Panel("Остатки прогноза")
        self.residual = Chart(y_label="Ошибка, тыс. ₽")
        self.residual.setLabel("bottom","Факт, тыс. ₽")
        errors.content.addWidget(self.residual)
        figures.addWidget(errors)
        figures.setSizes([550,550])
        self.layout.addWidget(figures,3)
        self.details = DataTable([("title","Курс",None),("actual","Факт",money),
                                   ("prediction","Прогноз",money),("error","Абс. ошибка",money)],stretch=0)
        self.layout.addWidget(self.details,2)
        self.run.currentIndexChanged.connect(self.change_run)
        self.choice.currentIndexChanged.connect(self.draw)

    def refresh(self):
        runs = self.api.get("/model-runs")
        set_combo(self.run,[(f"Набор {r['id']} / {r['sample_count']} курсов",r["id"]) for r in runs])
        self.change_run()

    def change_run(self,*_):
        key = selected(self.run)
        self.info = self.api.get("/models",run_id=key) if key else self.api.get("/models")
        self.grid.fill(self.info["scores"])
        best = self.info["run"]["best_name"] if self.info["run"] else ""
        set_combo(self.choice,[(r["name"],r["name"]) for r in self.info["scores"]],previous=best)
        self.draw()

    def draw(self,*_):
        item = next((r for r in self.info["scores"] if r["name"]==selected(self.choice)),None)
        for chart in (self.scatter,self.residual):
            chart.update_theme()
            chart.clear()
        if not item:
            self.scatter.note("Модель отсутствует")
            self.residual.note("Нет тестовой выборки")
            self.details.fill([])
            return
        d = item["details"]
        actual = np.asarray(d["actual"])/1000
        predicted = np.asarray(d["predicted"])/1000
        p = theme.palette()
        self.scatter.plot(actual,predicted,pen=None,symbol="o",symbolSize=6,
                          symbolBrush=pg.mkBrush(p.accent),symbolPen=None)
        maximum = float(max(actual.max(),predicted.max()))
        self.scatter.line([0,maximum],[0,maximum],secondary=True,dashed=True,symbols=False)
        self.residual.plot(actual,predicted-actual,pen=None,symbol="o",symbolSize=6,
                           symbolBrush=pg.mkBrush(p.accent),symbolPen=None)
        self.residual.line([0,maximum],[0,0],secondary=True,dashed=True,symbols=False)
        for chart in (self.scatter,self.residual):
            chart.enableAutoRange()
        self.details.fill([{"title":title,"actual":a,"prediction":b,"error":abs(a-b)}
                           for title,a,b in zip(d["titles"],d["actual"],d["predicted"])])

