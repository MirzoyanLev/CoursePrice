# Компоненты и источники

- Данные: Kurs-Radar, https://kurs-radar.pro/, репозиторий https://github.com/pavlshe/kurs-radar.pro, CC BY 4.0. Точные файлы, SHA-256 и ревизия перечислены в data/raw/manifest.json. Данные нормализованы для SQLite; ценовые значения не выдумывались.
- Lucide, https://github.com/lucide-icons/lucide, лицензия в resources/icons/LICENSE.txt. SVG взяты из upstream; имена некоторых переименованных иконок адаптированы при загрузке.
- PT Sans, Google Fonts/ParaType, SIL Open Font License, текст в resources/fonts/OFL.txt.
- Qt for Python (PySide6 Essentials), LGPLv3/GPLv3; используется динамическое связывание, библиотеки включаются в каталог portable-сборки.
- Flask, Waitress, requests, NumPy, pandas, SciPy, scikit-learn, joblib, PyQtGraph, openpyxl и python-docx — сторонние открытые библиотеки. Их версии закреплены в requirements.txt; косвенные зависимости Windows-сборки с Python 3.14.10 зафиксированы в constraints-windows314.txt. Уведомления и лицензии распространяются вместе с пакетами; это не собственноручно разработанный код проекта.

