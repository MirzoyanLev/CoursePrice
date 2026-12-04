"""Точка входа: локальный WSGI-сервер и графическое приложение."""
import argparse
import json
import logging
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication,QMessageBox,QDialog
from courseprice.config import (initialize_workspace,workspace_root,
                                INITIAL_CREDENTIALS_FILE,read_initial_credentials)
from courseprice.server import LocalServer
from courseprice.api import Client
from courseprice.ui import theme
from courseprice.ui.window import MainWindow,LoginDialog


def smoke_test(app,api,data_dir,output):
    """Проверка запуска упакованной версии и создания всех доступных форм."""
    login=LoginDialog(api)
    login.login_field.setText("admin")
    login.password.setText(read_initial_credentials(data_dir)["admin"])
    login.authenticate()
    if login.result()!=QDialog.DialogCode.Accepted:
        raise RuntimeError("Не удалось войти в упакованное приложение.")
    window=MainWindow(api,data_dir)
    window.show()
    app.processEvents()
    pages=[]
    for key in window.definitions:
        page=window.open_page(key)
        page.refresh()
        app.processEvents()
        pages.append(key)
    from courseprice.ui.catalog import CourseDetail,CourseEditor
    from courseprice.ui.analytics import CoursePicker
    from courseprice.ui.management import UserDialog
    rows=api.get("/catalog",size=10)["rows"]
    dialogs=[CourseDetail(window,api,rows[0]["id"]),CourseEditor(window,api,rows[0]),
             CoursePicker(window,api),UserDialog(window,api)]
    for dialog in dialogs:
        dialog.show()
        app.processEvents()
        dialog.close()
    prediction=api.post("/predict",{"features":{"school":"Skillbox","category":"Python-разработка",
        "duration_months":9,"document_type":"Сертификат","guarantee_type":"Нет"}})
    if prediction["estimate"]<=0:
        raise RuntimeError("Некорректный результат регрессии.")
    from courseprice.reports import export_table
    import tempfile
    with tempfile.TemporaryDirectory() as directory:
        for suffix in ("docx","xlsx","csv"):
            path=Path(directory)/f"check.{suffix}"
            export_table(path,"Контроль",["Прогноз, ₽"],[[prediction["estimate"]]],"Дымовая проверка.")
            if not path.is_file() or path.stat().st_size==0:
                raise RuntimeError("Отчет не создан: "+suffix)
    result={"ok":True,"pages":pages,"dialogs":len(dialogs)+1,"catalog":api.get("/catalog")["total"],
            "model_prediction":prediction["estimate"],"export_formats":["docx","xlsx","csv"]}
    Path(output).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    window.close()
    return 0


def main():
    parser=argparse.ArgumentParser(description="Система прогнозирования цен CoursePrice")
    parser.add_argument("--data-dir",type=Path,default=workspace_root())
    parser.add_argument("--smoke-test",type=Path,help="Записать результат проверки запуска")
    args=parser.parse_args()
    app=QApplication(sys.argv[:1])
    app.setApplicationName("CoursePrice")
    app.setQuitOnLastWindowClosed(False)
    theme.initialize_font(app)
    theme.apply_theme(app,"light")
    server=None
    try:
        credentials_path=args.data_dir.resolve()/INITIAL_CREDENTIALS_FILE
        was_initialized=(args.data_dir.resolve()/"courseprice.sqlite3").exists()
        had_credentials=credentials_path.exists()
        database,models=initialize_workspace(args.data_dir)
        server=LocalServer(database,models)
        api=Client(server.start())
        if args.smoke_test:
            return smoke_test(app,api,args.data_dir,args.smoke_test)
        if (not was_initialized or not had_credentials) and credentials_path.is_file():
            QMessageBox.information(None,"Первый запуск",
                "Созданы три учетные записи: admin, analyst и viewer.\n\n"
                "Уникальные начальные пароли записаны в личный файл:\n"
                +str(credentials_path)+"\n\n"
                "Сохраните нужные пароли, смените их в личном кабинете и удалите этот файл.")
        while True:
            login=LoginDialog(api)
            if login.exec()!=QDialog.DialogCode.Accepted:
                return 0
            window=MainWindow(api,args.data_dir)
            window.show()
            # Quit завершается только с закрытием последнего рабочего окна,
            # а не при закрытии диалогов внутри него.
            app.setQuitOnLastWindowClosed(True)
            app.exec()
            app.setQuitOnLastWindowClosed(False)
            if not window.exit_for_logout:
                return 0
    except Exception as exc:
        logging.exception("Ошибка запуска")
        if args.smoke_test:
            Path(args.smoke_test).write_text(json.dumps({"ok":False,"error":str(exc)},ensure_ascii=False),
                                            encoding="utf-8")
        else:
            QMessageBox.critical(None,"Не удалось запустить CoursePrice",str(exc))
        return 1
    finally:
        if server:
            server.close()


if __name__=="__main__":
    sys.exit(main())
