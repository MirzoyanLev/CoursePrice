"""Получение сводки SQLite без изменения базы данных."""
import argparse
import json
from pathlib import Path
import sqlite3


def summarize(path):
    with sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro', uri=True) as db:
        sql = {
            'active_courses':'SELECT COUNT(*) FROM courses WHERE active=1',
            'full_prices':'SELECT COUNT(*) FROM course_view WHERE active=1 AND total>0',
            'schools':'SELECT COUNT(DISTINCT school_id) FROM courses WHERE active=1',
            'directions':'SELECT COUNT(DISTINCT category_id) FROM courses WHERE active=1',
            'observations':'SELECT COUNT(*) FROM price_observations',
            'model_runs':'SELECT COUNT(*) FROM model_runs',
        }
        result = {key: db.execute(query).fetchone()[0] for key,query in sql.items()}
        result['integrity'] = db.execute('PRAGMA integrity_check').fetchone()[0]
        result['foreign_key_violations'] = len(db.execute('PRAGMA foreign_key_check').fetchall())
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database', type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize(args.database), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
