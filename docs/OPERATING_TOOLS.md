# Вспомогательные команды проверки

Команды выполняются из каталога исходного проекта с Python 3.14.10 и установленными зависимостями.

```text
python tools/verify_snapshot.py
python tools/snapshot_summary.py data/courseprice.sqlite3
python tools/validate_data.py catalog data/raw/courses.csv
python tools/validate_data.py history data/raw/prices_daily.csv
python tools/export_model_metrics.py data/courseprice.sqlite3 metrics.xlsx --run 1
```

Проверка контрольных сумм использует manifest.json. Проверка CSV не записывает данные в SQLite; код завершения 1 обозначает ошибки в строках, 2 — ошибку чтения или формата файла. Сводка базы и экспорт метрик используют соединение только для чтения. Последняя команда создает файл отчета без обучения модели.
