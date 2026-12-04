"""Автономная Windows-сборка. Архив создается только после запуска EXE."""
import json
import os
import platform
import shutil
import struct
import subprocess
import sys
import sysconfig
import tempfile
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]


def main():
    if sys.platform != "win32":
        raise SystemExit("Для создания EXE требуется Windows 10/11 x64.")
    if (sys.implementation.name != "cpython" or sys.version_info[:2] != (3, 14)
            or struct.calcsize("P") != 8 or platform.machine().lower() not in ("amd64", "x86_64")
            or sysconfig.get_config_var("Py_GIL_DISABLED")):
        raise SystemExit("Для сборки используйте CPython 3.14 x64 (целевая версия 3.14.10).")
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    subprocess.run([sys.executable,"-m","pytest","-q","tests"],cwd=ROOT,
                   env=env,check=True)
    subprocess.run([sys.executable,"-m","PyInstaller","--noconfirm","--clean",
                    "CoursePrice.spec"],cwd=ROOT,check=True)
    folder = ROOT/"dist"/"CoursePrice"
    executable = folder/"CoursePrice.exe"
    if not executable.is_file():
        raise RuntimeError("В сборке отсутствует CoursePrice.exe")
    with tempfile.TemporaryDirectory(prefix="courseprice-portable-test-") as directory:
        output = Path(directory)/"smoke.json"
        # Исключаем внешние библиотеки Python из PATH при проверке пакета.
        clean_env = env.copy()
        clean_env["PATH"] = os.pathsep.join([str(Path(os.environ["SystemRoot"])/"System32"),
                                           os.environ["SystemRoot"]])
        clean_env.pop("PYTHONHOME",None)
        clean_env.pop("PYTHONPATH",None)
        subprocess.run([str(executable),"--data-dir",str(Path(directory)/"data"),
                        "--smoke-test",str(output)],cwd=folder,env=clean_env,check=True,timeout=180)
        result = json.loads(output.read_text(encoding="utf-8"))
        if not result.get("ok"):
            raise RuntimeError(f"Дымовая проверка не пройдена: {result}")
        shutil.copy2(output,folder/"Windows_smoke_test.json")
    shutil.copy2(ROOT/"docs"/"PORTABLE_README.txt",folder/"START_HERE.txt")
    shutil.copy2(ROOT/"docs"/"THIRD_PARTY_NOTICE.md",folder/"THIRD_PARTY_NOTICE.md")
    archive = ROOT/"dist"/"CoursePrice_Portable.zip"
    with ZipFile(archive,"w",compression=ZIP_DEFLATED,compresslevel=6) as package:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                package.write(path,Path(folder.name)/path.relative_to(folder))
    # Вывод совместим с кодировкой консоли Windows и журналом CI.
    print("Archive created: dist/CoursePrice_Portable.zip")


if __name__=="__main__":
    main()

