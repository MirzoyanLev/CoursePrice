"""Выгрузка метрик выбранного запуска из SQLite без переобучения."""
import argparse
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from courseprice.reports import export_table


def export_metrics(database, output, run_id=None):
    with sqlite3.connect(Path(database).resolve().as_uri()+'?mode=ro', uri=True) as db:
        if run_id is None:
            run_id = db.execute('SELECT MAX(id) FROM model_runs').fetchone()[0]
        rows = db.execute('SELECT name,cv_mae,mae,rmse,r2 FROM model_scores WHERE run_id=? ORDER BY cv_mae', (run_id,)).fetchall()
    if not rows:
        raise ValueError('Набор моделей не найден.')
    export_table(output, f'Метрики набора {run_id}', ['Модель','MAE CV','MAE теста','RMSE','R²'], rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--run',type=int)
    args = parser.parse_args()
    export_metrics(args.database,args.output,args.run)


if __name__ == '__main__':
    main()
