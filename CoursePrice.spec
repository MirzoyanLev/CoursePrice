# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

root = Path(SPECPATH)
data_files = [
    (str(root / 'data' / 'courseprice.sqlite3'), 'data'),
    (str(root / 'resources'), 'resources'),
    (str(root / 'models'), 'models'),
]

a = Analysis(
    [str(root / 'main.py')],
    pathex=[str(root)],
    binaries=[],
    datas=data_files,
    hiddenimports=['PySide6.QtSvg', 'PySide6.QtSvgWidgets',
                   'sklearn.neighbors._partition_nodes',
                   'sklearn.ensemble._forest', 'sklearn.ensemble._gb',
                   'sklearn.dummy', 'sklearn.linear_model._ridge',
                   'sklearn.compose._target', 'sklearn.compose._column_transformer',
                   'sklearn.preprocessing._encoders', 'sklearn.impute._base',
                   'sklearn.tree._tree', 'sklearn.tree._splitter',
                   'sklearn.tree._criterion', 'sklearn.tree._utils'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['PyQt5', 'PyQt6', 'PySide2', 'PySide6.QtWebEngineCore',
              'PySide6.QtWebEngineWidgets', 'PySide6.QtWebEngineQuick',
              'matplotlib', 'IPython', 'tkinter', 'pytest', 'notebook', 'pyqtgraph.opengl'],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True, name='CoursePrice', debug=False,
    bootloader_ignore_signals=False, strip=False, upx=False,
    console=False, disable_windowed_traceback=False,
)
coll = COLLECT(
    exe, a.binaries, a.datas,
    strip=False, upx=False, name='CoursePrice',
)

