"""Формирование демонстрационной БД и воспроизводимое обучение моделей."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from courseprice.config import DEMO_DB, RAW_DIR, SEED_MODELS
from courseprice.db import Database
from courseprice.ingest import load_seed
from courseprice.ml import train_models


def main():
    if DEMO_DB.exists():
        raise SystemExit("Начальная БД уже существует. Для пересоздания перенесите ее в другой каталог.")
    database = Database(DEMO_DB)
    database.initialize()
    load_seed(database, RAW_DIR)
    print(database.row("SELECT COUNT(*) AS courses FROM courses WHERE active=1"))
    print(database.row("SELECT COUNT(*) AS observations FROM price_observations"))
    data = train_models(database, SEED_MODELS)
    for score in data["scores"]:
        print(score["name"], "MAE", round(score["mae"], 2), "R2", round(score["r2"], 3))
    with database.connect() as conn:
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")


if __name__ == "__main__":
    main()
