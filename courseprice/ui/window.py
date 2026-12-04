"""Основное окно и отдельная форма входа. Навигация зависит от роли пользователя."""
from PySide6.QtCore import Qt, QSize, QSignalBlocker
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (QApplication,QMainWindow,QDialog,QWidget,QFrame,QVBoxLayout,
    QHBoxLayout,QStackedWidget,QButtonGroup,QPushButton,QLineEdit,QFormLayout,QLabel,QMessageBox,
    QScrollArea,QSizePolicy)

from . import theme
from .common import button,label,form_row
from .catalog import CatalogPage,SchoolPage,ImportPage
from .analytics import (DashboardPage,HistoryPage,ComparePage,TrainingPage,PredictPage,EvaluationPage)
from .management import ReportPage,ProfilePage,AdminPage,SettingsPage,HelpPage

NAVIGATION = [
    ("Данные", (
        ("dashboard","Обзор рынка","layout-dashboard",DashboardPage,None),
        ("catalog","Каталог курсов","list",CatalogPage,None),
        ("schools","Онлайн-школы","building-2",SchoolPage,None),
        ("import","Импорт данных","import",ImportPage,("admin","analyst")),
    )),
    ("Анализ и прогноз", (
        ("history","История цен","chart-line",HistoryPage,None),
        ("compare","Сравнение","git-compare",ComparePage,None),
        ("training","Обучение моделей","brain-circuit",TrainingPage,("admin","analyst")),
        ("predict","Прогноз стоимости","target",PredictPage,None),
        ("evaluation","Качество моделей","chart-scatter",EvaluationPage,None),
        ("reports","Отчеты","file-chart-column",ReportPage,None),
    )),
    ("Рабочее место", (
        ("profile","Личный кабинет","user-round",ProfilePage,None),
        ("admin","Администрирование","shield-check",AdminPage,("admin",)),
        ("settings","Настройки","settings",SettingsPage,None),
        ("help","Справка","circle-help",HelpPage,None),
    )),
]


class LoginDialog(QDialog):
    def __init__(self,api,parent=None):
        super().__init__(parent)
        self.api = api
        self.setWindowTitle("CoursePrice — вход")
        self.setFixedSize(680,390)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(0)
        rail = QFrame()
        rail.setObjectName("Rail")
        rail.setFixedWidth(250)
        brand = QVBoxLayout(rail)
        brand.setContentsMargins(24,30,24,30)
        brand.setSpacing(10)
        mark = QLabel()
        mark.setPixmap(theme.icon("chart-no-axes-combined","#9EDBD4",44).pixmap(44,44))
        brand.addWidget(mark)
        brand.addWidget(label("CoursePrice","Brand"))
        note = label("Анализ рынка\nобразовательных\nкурсов")
        note.setStyleSheet("font-size:19px;color:#E0ECEE;")
        brand.addWidget(note)
        brand.addStretch()
        brand.addWidget(label("Локальная аналитическая система"))
        layout.addWidget(rail)
        body = QWidget()
        b = QVBoxLayout(body)
        b.setContentsMargins(29,30,29,30)
        b.setSpacing(15)
        b.addWidget(label("Вход в систему","PageTitle"))
        b.addWidget(label("Введите данные учетной записи.","Subtitle"))
        self.login_field = QLineEdit()
        self.login_field.setAccessibleName("Логин")
        self.login_field.setPlaceholderText("Логин")
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setAccessibleName("Пароль")
        self.password.setPlaceholderText("Пароль")
        form = QFormLayout()
        form_row(form,"Логин",self.login_field)
        form_row(form,"Пароль",self.password)
        b.addLayout(form)
        self.error = label("","Error")
        self.error.setWordWrap(True)
        b.addWidget(self.error)
        self.enter = button("Войти","arrow-right",True,self.authenticate)
        self.enter.setMinimumHeight(36)
        self.enter.setDefault(True)
        b.addWidget(self.enter)
        b.addStretch()
        b.addWidget(label("Доступ определяется ролью пользователя.","Muted"))
        layout.addWidget(body,1)
        self.login_field.setFocus()

    def authenticate(self):
        try:
            self.api.login(self.login_field.text(),self.password.text())
        except Exception as exc:
            self.error.setText(str(exc))
            self.password.setFocus()
            return
        self.accept()


class MainWindow(QMainWindow):
    def __init__(self,api,data_dir):
        super().__init__()
        self.api = api
        self.data_dir = data_dir
        self.settings = api.get("/settings")
        self.pages = {}
        self.buttons = {}
        self.definitions = {}
        self.current_key = ""
        self.exit_for_logout = False
        self.setWindowTitle("CoursePrice | Аналитика образовательных курсов")
        self.resize(1440,900)
        self.setMinimumSize(1080,720)
        self.setWindowIcon(theme.icon("chart-no-axes-combined"))
        theme.apply_theme(QApplication.instance(),self.settings.get("theme","light"))
        host = QWidget()
        whole = QHBoxLayout(host)
        whole.setContentsMargins(0,0,0,0)
        whole.setSpacing(0)
        self.rail = QFrame()
        self.rail.setObjectName("Rail")
        self.rail.setFixedWidth(226)
        rail_layout = QVBoxLayout(self.rail)
        rail_layout.setContentsMargins(10,17,10,12)
        rail_layout.setSpacing(3)
        brand = QHBoxLayout()
        brand.setContentsMargins(10,0,0,8)
        logo = QLabel()
        logo.setPixmap(theme.icon("chart-no-axes-combined","#9EDBD4",24).pixmap(24,24))
        brand.addWidget(logo)
        brand.addWidget(label("CoursePrice","Brand"))
        brand.addStretch()
        rail_layout.addLayout(brand)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        for title,items in NAVIGATION:
            group_label = label(title,"Group")
            group_label.setContentsMargins(12,9,0,4)
            rail_layout.addWidget(group_label)
            for key,caption,icon_name,cls,roles in items:
                if roles and self.api.user["role"] not in roles:
                    continue
                nav = QPushButton(caption)
                nav.setIcon(theme.icon(icon_name,theme.palette().nav_ink,18))
                nav.setIconSize(QSize(18,18))
                nav.setCheckable(True)
                nav.setAccessibleName(caption)
                nav.clicked.connect(lambda _,k=key:self.open_page(k))
                rail_layout.addWidget(nav)
                self.group.addButton(nav)
                self.buttons[key]=nav
                self.definitions[key]=(caption,icon_name,cls)
        rail_layout.addStretch(1)
        self.quit_button = QPushButton("Выйти")
        self.quit_button.setIcon(theme.icon("log-out",theme.palette().nav_ink,18))
        self.quit_button.clicked.connect(self.logout)
        rail_layout.addWidget(self.quit_button)
        whole.addWidget(self.rail)
        right = QWidget()
        stack_layout = QVBoxLayout(right)
        stack_layout.setContentsMargins(0,0,0,0)
        stack_layout.setSpacing(0)
        top = QFrame()
        top.setObjectName("Topbar")
        row = QHBoxLayout(top)
        row.setContentsMargins(18,8,18,8)
        collapse = button("Панель","panel-left",callback=self.toggle_sidebar)
        row.addWidget(collapse)
        self.breadcrumb = label("","Section")
        row.addWidget(self.breadcrumb)
        row.addStretch()
        self.identity = label("","Muted")
        row.addWidget(self.identity)
        stack_layout.addWidget(top)
        self.stack = QStackedWidget()
        stack_layout.addWidget(self.stack,1)
        whole.addWidget(right,1)
        self.setCentralWidget(host)
        self.statusBar().showMessage("Система готова")
        self.create_menus()
        self.update_identity()
        self.open_page(self.settings.get("start_page","dashboard"))

    def icon(self,name):
        return theme.icon(name)

    def create_menus(self):
        bar = self.menuBar()
        def action(menu,title,callback,shortcut=None):
            item=QAction(title,self)
            if shortcut:
                item.setShortcut(QKeySequence(shortcut))
            item.triggered.connect(callback)
            menu.addAction(item)
            return item
        file = bar.addMenu("Файл")
        action(file,"Отчеты",lambda:self.open_page("reports"),"Ctrl+E")
        action(file,"Сменить пользователя",self.logout)
        action(file,"Закрыть",self.close,"Ctrl+Q")
        data = bar.addMenu("Данные")
        action(data,"Каталог",lambda:self.open_page("catalog"),"Ctrl+F")
        action(data,"Онлайн-школы",lambda:self.open_page("schools"))
        if self.api.can_edit:
            action(data,"Импорт",lambda:self.open_page("import"))
        analysis = bar.addMenu("Анализ")
        for key in ("dashboard","history","compare","training","predict","evaluation"):
            if key in self.definitions:
                action(analysis,self.definitions[key][0],lambda checked=False,k=key:self.open_page(k))
        view = bar.addMenu("Вид")
        action(view,"Обновить",self.refresh_current,"F5")
        action(view,"Панель навигации",self.toggle_sidebar)
        account = bar.addMenu("Учетная запись")
        action(account,"Личный кабинет",lambda:self.open_page("profile"))
        action(account,"Настройки",lambda:self.open_page("settings"))
        if "admin" in self.definitions:
            action(account,"Администрирование",lambda:self.open_page("admin"))
        help_menu=bar.addMenu("Справка")
        action(help_menu,"Руководство",lambda:self.open_page("help"),"F1")

    def open_page(self,key):
        if key not in self.definitions:
            return None
        caption,_,cls=self.definitions[key]
        if key not in self.pages:
            try:
                page=cls(self)
            except Exception as exc:
                self.message(str(exc),error=True)
                raise
            self.pages[key]=page
            self.stack.addWidget(page)
        page=self.pages[key]
        self.stack.setCurrentWidget(page)
        self.buttons[key].setChecked(True)
        self.current_key=key
        self.breadcrumb.setText(caption)
        page.reload()
        return page

    def refresh_current(self):
        if self.current_key:
            self.pages[self.current_key].reload()

    def update_identity(self):
        self.identity.setText(f"{self.api.user['display_name']}  /  {self.api.user['role_name']}")

    def toggle_sidebar(self):
        self.rail.setVisible(not self.rail.isVisible())

    def refresh_theme(self):
        if any(getattr(page,"_jobs",set()) for page in self.pages.values()):
            self.message("Тема изменится после завершения фоновой операции.",True)
            return
        theme.apply_theme(QApplication.instance(),self.settings.get("theme","light"))
        for control in self.findChildren(QPushButton):
            name=control.property("iconName")
            if name:
                color=theme.palette().accent_ink if control.objectName()=="Primary" else theme.palette().ink
                control.setIcon(theme.icon(name,color,18))
        self.message("Настройки интерфейса применены.")
        for key,page in self.pages.items():
            if key!=self.current_key:
                # Пересоздаем страницы при следующем открытии: иконки и графики
                # получат новую палитру. Модели и данные остаются в БД.
                self.stack.removeWidget(page)
                page.deleteLater()
        self.pages={self.current_key:self.pages[self.current_key]}
        self.refresh_current()

    def message(self,text,error=False):
        self.statusBar().showMessage(text,10000 if error else 6500)
        self.statusBar().setStyleSheet(f"color:{theme.palette().danger if error else theme.palette().ink};")

    def logout(self):
        # Закрывать сеанс во время обучения или экспорта нежелательно.
        if any(getattr(page,"_jobs",set()) for page in self.pages.values()):
            self.message("Дождитесь завершения операции.",True)
            return
        self.exit_for_logout=True
        self.close()

    def closeEvent(self,event):
        if any(getattr(page,"_jobs",set()) for page in self.pages.values()):
            self.message("Дождитесь завершения операции.",True)
            event.ignore()
            return
        try:
            self.api.logout()
        except Exception:
            pass
        event.accept()

