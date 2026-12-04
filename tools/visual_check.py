"""Автоматические снимки всех форм на изолированной копии рабочей базы."""
import argparse
import os
import sys
import tempfile
from pathlib import Path

if not os.environ.get("DISPLAY") and sys.platform != "win32":
    os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from PySide6.QtWidgets import QApplication
from courseprice.config import initialize_workspace,read_initial_credentials
from courseprice.api import Client
from courseprice.server import LocalServer
from courseprice.ui import theme
from courseprice.ui.window import MainWindow,LoginDialog
from courseprice.ui.catalog import CourseDetail,CourseEditor
from courseprice.ui.analytics import CoursePicker
from courseprice.ui.management import UserDialog


def capture(app,widget,path):
    widget.show()
    app.processEvents()
    widget.repaint()
    app.processEvents()
    shot=widget.grab()
    if shot.isNull() or not shot.save(str(path)):
        raise RuntimeError(f"Не удалось сохранить {path}")
    print(path.name,shot.width(),shot.height())


def capture_set(app,window,folder,prefix,width,height):
    window.resize(width,height)
    for key in window.definitions:
        page=window.open_page(key)
        page.refresh()
        if key=="predict":
            page.predict()
        if key=="history":
            page.forecast()
        if key=="compare":
            page.add_ids([1,2,3])
        if key=="catalog":
            page.grid.selectRow(0)
        if key=="reports":
            page.type.setCurrentIndex(page.type.findData("models"))
            page.load_report()
        capture(app,window,folder/f"{prefix}_{key}.png")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("--all-dark",action="store_true")
    args=parser.parse_args()
    folder=args.output.resolve()
    folder.mkdir(parents=True,exist_ok=True)
    app=QApplication([])
    theme.initialize_font(app)
    theme.apply_theme(app,"light")
    with tempfile.TemporaryDirectory(prefix="courseprice-ui-") as directory:
        db,models=initialize_workspace(directory)
        server=LocalServer(db,models)
        api=Client(server.start())
        try:
            login=LoginDialog(api)
            capture(app,login,folder/"login.png")
            login.login_field.setText("admin")
            login.password.setText(read_initial_credentials(directory)["admin"])
            login.authenticate()
            window=MainWindow(api,Path(directory))
            capture_set(app,window,folder,"large",1440,900)
            capture_set(app,window,folder,"compact",1280,800)
            course=api.get("/catalog",size=10)["rows"][0]
            for name,dialog in [
                ("course_detail",CourseDetail(window,api,course["id"])),
                ("course_edit",CourseEditor(window,api,course)),
                ("course_pick",CoursePicker(window,api,True)),
                ("user_edit",UserDialog(window,api))]:
                capture(app,dialog,folder/f"{name}.png")
                dialog.close()
            window.open_page("settings")
            api.put("/settings",{"theme":"dark"})
            window.settings["theme"]="dark"
            window.refresh_theme()
            if args.all_dark:
                capture_set(app,window,folder,"dark",1440,900)
            else:
                for key in ("dashboard","catalog","predict","evaluation","settings"):
                    window.open_page(key)
                    if key=="predict":
                        window.pages[key].predict()
                    capture(app,window,folder/f"dark_{key}.png")
            window.close()
        finally:
            server.close()


if __name__=="__main__":
    main()
