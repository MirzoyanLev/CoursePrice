"""Дымовой прогон Qt через реальный HTTP-сервер."""
from pathlib import Path
import time

from PySide6.QtWidgets import QApplication

from courseprice.api import Client
from courseprice.config import read_initial_credentials
from courseprice.server import LocalServer
from courseprice.ui import theme
from courseprice.ui.window import MainWindow,LoginDialog
from courseprice.ui.catalog import CourseDetail,CourseEditor
from courseprice.ui.management import UserDialog


def test_ui_workflow(environment,tmp_path):
    app=QApplication.instance() or QApplication([])
    theme.initialize_font(app)
    theme.apply_theme(app,"light")
    server=LocalServer(*environment)
    api=Client(server.start())
    credentials=read_initial_credentials(environment[0].parent)
    try:
        login=LoginDialog(api)
        login.login_field.setText("admin")
        login.password.setText(credentials["admin"])
        login.authenticate()
        assert login.result()==1
        window=MainWindow(api,tmp_path)
        window.resize(1440,900)
        window.show()
        app.processEvents()
        for key in window.definitions:
            page=window.open_page(key)
            page.refresh()
            app.processEvents()
            assert window.stack.currentWidget()==page
        catalog=window.open_page("catalog")
        catalog.query.setText("Python")
        catalog.first_page()
        assert catalog.grid.model_data.rows
        selected=catalog.grid.model_data.rows[0]
        detail=CourseDetail(window,api,selected["id"])
        detail.show()
        app.processEvents()
        assert detail.data["history"]
        detail.close()
        editor=CourseEditor(window,api,selected)
        assert editor.fields["course"].text()==selected["title"]
        editor.close()
        admin=window.open_page("admin")
        assert admin.users.model_data.rows
        user=UserDialog(window,api)
        user.close()
        importer=window.open_page("import")
        from courseprice.config import RAW_DIR
        importer.load_file(RAW_DIR/"courses.csv")
        importer.preview()
        deadline=time.monotonic()+15
        while time.monotonic()<deadline and getattr(importer,"_jobs",set()):
            app.processEvents()
            time.sleep(0.02)
        assert importer.rows.model_data.rows
        assert importer.import_button.isEnabled()
        prediction=window.open_page("predict")
        prediction.predict()
        assert prediction.last_result["estimate"]>0
        history=window.open_page("history")
        history.forecast()
        assert len(history.last_forecast["points"])==7
        comparison=window.open_page("compare")
        comparison.add_ids([1,2])
        assert len(comparison.rows)==2
        report=window.open_page("reports")
        report.type.setCurrentIndex(report.type.findData("models"))
        report.load_report()
        output=tmp_path/"ui_report.xlsx"
        report.save_to(output)
        deadline=time.monotonic()+15
        while time.monotonic()<deadline and getattr(report,"_jobs",set()):
            app.processEvents()
            time.sleep(0.02)
        assert output.is_file()
        assert not report._jobs
        window.close()
        app.processEvents()
        # Роль пользователя влияет и на набор форм, и на доступ к API.
        api.login("viewer",credentials["viewer"])
        readonly=MainWindow(api,tmp_path)
        readonly.show()
        assert "import" not in readonly.definitions
        assert "training" not in readonly.definitions
        assert "admin" not in readonly.definitions
        assert readonly.open_page("catalog").api.can_edit is False
        readonly.close()
        api.login("analyst",credentials["analyst"])
        analyst=MainWindow(api,tmp_path)
        analyst.show()
        assert "import" in analyst.definitions
        assert "training" in analyst.definitions
        assert "admin" not in analyst.definitions
        analyst.close()
    finally:
        server.close()

