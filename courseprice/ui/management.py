"""Личный кабинет, отчеты, управление пользователями и параметры программы."""
import json
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QLineEdit,QCheckBox,
    QTabWidget,QFileDialog,QTextBrowser,QTextEdit,QDialogButtonBox,QWidget,QMessageBox)

from .common import (Page,Panel,DataTable,button,label,combo,selected,set_combo,form_row,
                     money,number,decimal,short_date,show_error,run_task,confirm,file_output)
from ..reports import export_table
from ..config import AUTHOR
from . import theme


class ReportPage(Page):
    TYPES = [
        ("Каталог курсов","catalog"),("Сводка по школам","schools"),("Метрики моделей","models"),
        ("Мои оценки стоимости","predictions"),("Мои временные прогнозы","forecasts"),
        ("Динамика рынка","history"),
    ]

    def __init__(self,window):
        super().__init__(window,"Отчеты","Предпросмотр и выгрузка данных в DOCX, XLSX и CSV")
        controls = QHBoxLayout()
        self.type = combo(self.TYPES)
        self.type.setMinimumWidth(210)
        self.category = combo([],"Все направления")
        self.school = combo([],"Все школы")
        controls.addWidget(self.type,1)
        controls.addWidget(self.category,1)
        controls.addWidget(self.school,1)
        controls.addWidget(button("Предпросмотр","search",callback=self.load_report))
        self.export = button("Сохранить отчет","download",True,self.save)
        controls.addWidget(self.export)
        self.layout.addLayout(controls)
        self.note = label("","Muted")
        self.note.setWordWrap(True)
        self.layout.addWidget(self.note)
        self.tabs = QTabWidget()
        self.preview_holder = QWidget()
        self.preview_layout = QVBoxLayout(self.preview_holder)
        self.preview_layout.setContentsMargins(0,0,0,0)
        self.preview = None
        self.log = DataTable([("created_at","Дата",short_date),("report_type","Отчет",None),
                               ("file_name","Имя файла",None)],stretch=1)
        self.tabs.addTab(self.preview_holder,"Предпросмотр")
        self.tabs.addTab(self.log,"Выгруженные отчеты")
        self.layout.addWidget(self.tabs,1)
        self.type.currentIndexChanged.connect(self.load_report)
        self.category.currentIndexChanged.connect(self.load_report)
        self.school.currentIndexChanged.connect(self.load_report)
        self.actions.addWidget(button("Обновить","refresh-cw",callback=self.reload))

    def refresh(self):
        refs = self.api.get("/dictionaries")
        set_combo(self.school,refs["schools"],"Все школы")
        set_combo(self.category,[c for c in refs["categories"] if c!="Исторические позиции"],"Все направления")
        self.log.fill(self.api.get("/report-log"))
        self.load_report()

    def make_report(self):
        kind = selected(self.type)
        category = selected(self.category)
        school = selected(self.school)
        if kind == "catalog":
            rows = self.api.get("/catalog/all",category=category,school=school)["rows"]
            columns = [("title","Курс",None),("school","Школа",None),("category","Направление",None),
                       ("total","Цена, ₽",money),("duration","Срок",None),("observed_on","Дата цены",None),
                       ("page","Источник",None)]
            extra = "Полная стоимость; отсутствующие значения не заменяются нулем."
        elif kind == "schools":
            rows = self.api.get("/schools")
            columns = [("name","Школа",None),("count","Курсы",number),("priced","С ценой",number),
                       ("median","Медиана, ₽",money),("min","Минимум, ₽",money),("max","Максимум, ₽",money)]
            extra = "Все школы активного каталога."
        elif kind == "models":
            rows = self.api.get("/models")["scores"]
            columns = [("name","Модель",None),("cv_mae","MAE CV, ₽",money),("mae","MAE тест, ₽",money),
                       ("rmse","RMSE, ₽",money),("r2","R²",decimal)]
            extra = "20% данных в тестовой выборке. Выбор модели по MAE кросс-валидации."
        elif kind == "predictions":
            rows = self.api.get("/predictions")
            columns = [("created_at","Дата",short_date),("model_name","Модель",None),("estimate","Оценка, ₽",money),
                       ("lower_bound","Нижняя, ₽",money),("upper_bound","Верхняя, ₽",money),("features","Параметры",None)]
            extra = "Расчеты текущего пользователя; диапазон ошибок эмпирический."
        elif kind == "forecasts":
            rows = []
            for entry in self.api.get("/time-forecasts"):
                result = json.loads(entry["result"])
                for point in result["points"]:
                    rows.append({"title":entry["title"],"method":entry["method"],"created":entry["created_at"],
                                 **point})
            columns = [("title","Курс",None),("method","Метод",None),("date","Дата прогноза",None),
                       ("estimate","Оценка, ₽",money),("lower","Нижняя, ₽",money),("upper","Верхняя, ₽",money)]
            extra = "Прогноз от последней даты фактического ряда."
        else:
            rows = self.api.get("/history",category=category)
            columns = [("date","Дата",None),("median","Медиана, ₽",money),("n","Наблюдений",number)]
            extra = "Состав выборки по дням может изменяться."
        return columns,rows,extra

    def load_report(self,*_):
        self.school.setEnabled(selected(self.type)=="catalog")
        self.category.setEnabled(selected(self.type) in ("catalog","history"))
        try:
            self.columns,self.rows,self.extra = self.make_report()
        except Exception as exc:
            self.notify(str(exc))
            return
        if self.preview:
            self.preview_layout.removeWidget(self.preview)
            self.preview.deleteLater()
        self.preview = DataTable(self.columns,self.rows[:250],stretch=0)
        self.preview_layout.addWidget(self.preview)
        self.note.setText(f"Записей: {len(self.rows)}. {self.extra} "
                          "В файл выгружается весь отчет.")
        self.export.setEnabled(bool(self.rows))
        self.tabs.setCurrentIndex(0)

    def save(self):
        if not getattr(self,"rows",[]):
            return self.notify("Нет данных для выгрузки.")
        path = file_output(self,f"CoursePrice_{selected(self.type)}.xlsx",self.window.settings.get("export_dir",""))
        if path:
            self.save_to(path)

    def save_to(self,path):
        columns = [c[1] for c in self.columns]
        rows = [[r.get(c[0]) for c in self.columns] for r in self.rows]
        title = self.type.currentText()
        note = self.extra
        def action():
            export_table(path,title,columns,rows,note)
            return Path(path).name
        def done(name):
            self.api.post("/report-log",{"file_name":name,"type":title})
            self.log.fill(self.api.get("/report-log"))
            self.notify("Отчет сохранен: "+str(path))
        run_task(self,action,done,self.export)


class ProfilePage(Page):
    def __init__(self,window):
        super().__init__(window,"Личный кабинет","Параметры учетной записи и результаты собственных расчетов")
        profile = Panel("Учетная запись")
        form = QFormLayout()
        self.name = QLineEdit()
        self.identity = label("")
        self.old = QLineEdit()
        self.new = QLineEdit()
        for field in (self.old,self.new):
            field.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Логин и роль",self.identity)
        form_row(form,"Имя пользователя",self.name)
        form_row(form,"Текущий пароль",self.old)
        form_row(form,"Новый пароль",self.new)
        profile.content.addLayout(form)
        profile.content.addWidget(button("Сохранить изменения","save",True,self.save))
        self.layout.addWidget(profile)
        self.summary = label("","Section")
        self.layout.addWidget(self.summary)
        self.tabs = QTabWidget()
        self.predictions = DataTable([("created_at","Дата",short_date),("model_name","Модель",None),
                                      ("estimate","Оценка",money),("lower_bound","От",money),
                                      ("upper_bound","До",money)],stretch=1)
        self.forecasts = DataTable([("created_at","Дата",short_date),("title","Курс",None),
                                    ("horizon","Дней",number),("method","Метод",None)],stretch=1)
        self.reports = DataTable([("created_at","Дата",short_date),("report_type","Вид",None),
                                  ("file_name","Файл",None)],stretch=1)
        self.tabs.addTab(self.predictions,"Оценки стоимости")
        self.tabs.addTab(self.forecasts,"Прогнозы по датам")
        self.tabs.addTab(self.reports,"Отчеты")
        self.layout.addWidget(self.tabs,1)
        self.actions.addWidget(button("Выйти","log-out",callback=window.logout))
        self.actions.addWidget(button("Обновить","refresh-cw",callback=self.reload))
        self.predictions.doubleClicked.connect(self.prediction_detail)
        self.forecasts.doubleClicked.connect(self.forecast_detail)

    def refresh(self):
        info = self.api.get("/profile")
        self.name.setText(info["display_name"])
        self.identity.setText(info["login"]+" / "+info["role_name"])
        self.summary.setText(f"Оценок: {info['predictions']}  |  Прогнозов: {info['forecasts']}  |  Отчетов: {info['reports']}")
        self.predictions.fill(self.api.get("/predictions"))
        self.forecasts.fill(self.api.get("/time-forecasts"))
        self.reports.fill(self.api.get("/report-log"))

    def save(self):
        try:
            self.api.post("/profile",{"display_name":self.name.text(),"old_password":self.old.text(),
                                      "new_password":self.new.text()})
            self.old.clear()
            self.new.clear()
            self.api.user["display_name"] = self.name.text()
            self.window.update_identity()
            self.refresh()
            self.notify("Учетная запись обновлена.")
        except Exception as exc:
            show_error(self,exc)

    def prediction_detail(self,*_):
        r = self.predictions.current()
        if r:
            features = json.loads(r["features"])
            names = {"school":"Школа","category":"Направление","duration_months":"Срок, мес.",
                     "document_type":"Документ","guarantee_type":"Гарантия"}
            body = "\n".join(f"{names[k]}: {v if v is not None else 'Не указан'}" for k,v in features.items())
            QMessageBox.information(self,"Сохраненная оценка",body+"\n\nСтоимость: "+money(r["estimate"]))

    def forecast_detail(self,*_):
        r = self.forecasts.current()
        if r:
            result = json.loads(r["result"])
            message = "\n".join(f"{x['date']}   {money(x['estimate'])}" for x in result["points"])
            QMessageBox.information(self,"Сохраненный прогноз",r["title"]+"\n\n"+message)


class UserDialog(QDialog):
    def __init__(self,parent,api,record=None):
        super().__init__(parent)
        self.record = record or {}
        self.api = api
        self.setWindowTitle("Учетная запись")
        self.resize(490,320)
        layout = QVBoxLayout(self)
        layout.addWidget(label("Пользователь","PageTitle"))
        form = QFormLayout()
        self.login = QLineEdit(self.record.get("login",""))
        self.name = QLineEdit(self.record.get("display_name",""))
        self.role = combo([("Администратор","admin"),("Аналитик","analyst"),("Пользователь","viewer")])
        self.role.setCurrentIndex(self.role.findData(self.record.get("role","viewer")))
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.active = QCheckBox("Учетная запись активна")
        self.active.setChecked(bool(self.record.get("active",True)))
        for title,field in (("Логин",self.login),("Имя",self.name),("Роль",self.role),("Пароль",self.password)):
            form_row(form,title,field)
        form.addRow("",self.active)
        layout.addLayout(form)
        self.error = label("","Error")
        self.error.setWordWrap(True)
        layout.addWidget(self.error)
        if self.record:
            layout.addWidget(label("Пустой пароль оставляет действующий пароль.","Muted"))
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button("Отмена",callback=self.reject))
        row.addWidget(button("Сохранить","save",True,self.save))
        layout.addLayout(row)

    def save(self):
        data = {"login":self.login.text(),"display_name":self.name.text(),"role":selected(self.role),
                "password":self.password.text(),"active":self.active.isChecked()}
        try:
            if self.record:
                self.api.put(f"/users/{self.record['id']}",data)
            else:
                self.api.post("/users",data)
        except Exception as exc:
            self.error.setText(str(exc))
            return
        self.accept()


class AdminPage(Page):
    def __init__(self,window):
        super().__init__(window,"Администрирование","Разграничение прав доступа и журнал действий")
        self.actions.addWidget(button("Обновить","refresh-cw",callback=self.reload))
        tabs = QTabWidget()
        users_panel = QWidget()
        ul = QVBoxLayout(users_panel)
        row = QHBoxLayout()
        row.addWidget(button("Добавить","plus",True,self.new))
        row.addWidget(button("Изменить","pencil",callback=self.edit))
        row.addStretch()
        ul.addLayout(row)
        self.users = DataTable([("login","Логин",None),("display_name","Имя",None),("role_name","Роль",None),
                                 ("active","Статус",lambda x:"Активна" if x else "Отключена"),
                                 ("created_at","Создана",short_date)],stretch=1)
        ul.addWidget(self.users,1)
        self.users.doubleClicked.connect(self.edit)
        self.audit = DataTable([("created_at","Время UTC",lambda x:str(x).replace("T"," ")[:19]),
                                 ("login","Логин",None),("action","Действие",None),
                                 ("detail","Описание",None)],stretch=3)
        self.sources = DataTable([("name","Источник",None),("url","Ссылка",None),("license","Лицензия",None)],stretch=1)
        self.sources.doubleClicked.connect(self.open_source)
        tabs.addTab(users_panel,"Пользователи")
        tabs.addTab(self.audit,"Журнал")
        tabs.addTab(self.sources,"Источники")
        self.layout.addWidget(tabs,1)
        perms = label("Администратор: управление пользователями и все операции. "
                      "Аналитик: импорт, каталог и обучение. Пользователь: просмотр, прогнозы, сравнение и отчеты.",
                      "Muted")
        perms.setWordWrap(True)
        self.layout.addWidget(perms)

    def refresh(self):
        self.users.fill(self.api.get("/users"))
        self.audit.fill(self.api.get("/audit"))
        self.sources.fill(self.api.get("/sources"))

    def new(self):
        if UserDialog(self,self.api).exec():
            self.reload()

    def edit(self,*_):
        row = self.users.current()
        if not row:
            return self.notify("Выберите учетную запись.")
        if UserDialog(self,self.api,row).exec():
            self.reload()

    def open_source(self,*_):
        row = self.sources.current()
        if row:
            QDesktopServices.openUrl(QUrl(row["url"]))


class SettingsPage(Page):
    def __init__(self,window):
        super().__init__(window,"Настройки","Параметры рабочего места сохраняются для каждой учетной записи")
        pane = Panel("Интерфейс и расчет")
        form = QFormLayout()
        self.theme = combo([("Светлая","light"),("Темная","dark")])
        self.size = combo(["25","50","100"])
        self.horizon = combo(["3","7","14"])
        self.start = combo([("Обзор рынка","dashboard"),("Каталог курсов","catalog")])
        self.directory = QLineEdit()
        for title,widget in (("Цветовая тема",self.theme),("Строк на странице каталога",self.size),
                             ("Горизонт по умолчанию, дней",self.horizon),("Начальная форма",self.start)):
            form_row(form,title,widget)
        row = QHBoxLayout()
        row.addWidget(self.directory,1)
        row.addWidget(button("Выбрать","folder-open",callback=self.pick))
        form.addRow("Папка экспорта",row)
        pane.content.addLayout(form)
        buttons = QHBoxLayout()
        buttons.addWidget(button("По умолчанию","refresh-cw",callback=self.reset))
        buttons.addStretch()
        buttons.addWidget(button("Сохранить настройки","save",True,self.save))
        pane.content.addLayout(buttons)
        self.layout.addWidget(pane)
        source = Panel("Файлы программы")
        source.content.addWidget(label(str(window.data_dir),"Muted"))
        source.content.addWidget(button("Открыть папку данных","folder-open",
                                         callback=lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(window.data_dir)))))
        self.layout.addWidget(source)
        self.layout.addStretch()

    def refresh(self):
        defaults = {"theme":"light","page_size":"50","horizon":"7","start_page":"dashboard","export_dir":""}
        values = {**defaults,**self.api.get("/settings")}
        for key,control in (("theme",self.theme),("page_size",self.size),("horizon",self.horizon),("start_page",self.start)):
            control.setCurrentIndex(control.findData(values[key]))
        self.directory.setText(values["export_dir"])

    def pick(self):
        folder = QFileDialog.getExistingDirectory(self,"Папка для отчетов",self.directory.text())
        if folder:
            self.directory.setText(folder)

    def reset(self):
        for control,value in ((self.theme,"light"),(self.size,"50"),(self.horizon,"7"),(self.start,"dashboard")):
            control.setCurrentIndex(control.findData(value))
        self.directory.clear()

    def save(self):
        path = self.directory.text().strip()
        if path and not Path(path).is_dir():
            return show_error(self,"Папка экспорта не существует.")
        if any(getattr(page,"_jobs",set()) for page in self.window.pages.values()):
            return self.notify("Дождитесь завершения фоновой операции.")
        data = {"theme":selected(self.theme),"page_size":selected(self.size),"horizon":selected(self.horizon),
                "start_page":selected(self.start),"export_dir":path}
        try:
            self.api.put("/settings",data)
            self.window.settings.update(data)
            self.window.refresh_theme()
            self.notify("Настройки сохранены.")
        except Exception as exc:
            show_error(self,exc)


class HelpPage(Page):
    def __init__(self,window):
        super().__init__(window,"Справка по системе","CoursePrice — прогнозирование цен на образовательные курсы")
        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        browser.document().setDefaultStyleSheet("a {color:"+theme.palette().accent+";}")
        browser.setHtml(f"""
        <h2>Работа с CoursePrice</h2>
        <p>Тема ВКР: «Разработка системы прогнозирования цен на образовательные курсы».<br>
        Студент: {AUTHOR}, направление 38.03.05 «Бизнес-информатика», МУИВ.</p>
        <h3>Начало работы</h3>
        <ol><li>Войдите под своей учетной записью. Доступ определяется ролью.</li>
        <li>Откройте каталог: фильтруйте предложения по школе, направлению и цене.
        Двойной щелчок открывает карточку с историей и ссылкой на источник.</li>
        <li>Для анализа рынка воспользуйтесь обзором и справочником школ.</li>
        <li>В разделе «Прогноз стоимости» задайте параметры курса и выберите модель.
        Результат сохраняется в личном кабинете.</li>
        <li>В разделе «История цен» можно построить краткосрочный прогноз по фактическому ряду.</li>
        <li>В разделе «Отчеты» выберите вид, проверьте данные и сохраните документ.</li></ol>
        <h3>Данные и методика</h3>
        <p>Основной набор — <a href="https://kurs-radar.pro/">Kurs-Radar</a>,
        <a href="https://github.com/pavlshe/kurs-radar.pro">репозиторий CSV</a>,
        лицензия <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.
        В исходном выпуске фиксируются даты наблюдений. Источник покрывает только партнерские школы,
        а не весь рынок. Незаполненные цены не считаются бесплатными курсами.</p>
        <p>Модели оценивают полную опубликованную стоимость в рублях. MAE — среднее абсолютное
        отклонение, RMSE — корень средней квадратичной ошибки, R² — коэффициент детерминации.
        Точность регрессии не выражается метрикой Accuracy. Прогноз — оценка, а не обязательство школы.</p>
        <h3>Доступ и хранение</h3>
        <p>Аналитик и администратор могут импортировать CSV, редактировать каталог и обучать модели.
        Администратор управляет учетными записями. Данные и модели находятся в локальной папке
        приложения. Сервер работает только на адресе 127.0.0.1, интернет нужен для открытия внешних ссылок.</p>
        <h3>Клавиши</h3><p>Ctrl+F — каталог; F5 — обновление; Ctrl+Q — выход.</p>
        """)
        self.layout.addWidget(browser,1)

