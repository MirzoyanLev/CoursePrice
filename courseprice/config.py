import os
import json
import shutil
import sys
from pathlib import Path

APP_NAME = "CoursePrice"
AUTHOR = "Мирзоян Лев Юрьевич"
ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
RESOURCE_DIR = ROOT / "resources"
DEMO_DB = ROOT / "data" / "courseprice.sqlite3"
SEED_MODELS = ROOT / "models"
RAW_DIR = ROOT / "data" / "raw"
INITIAL_CREDENTIALS_FILE = "initial_credentials.json"


def workspace_root():
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home())
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / APP_NAME


def initialize_workspace(path):
    """Исходная база не меняется: работа пользователя ведется в отдельной копии."""
    path = Path(path).resolve()
    path.mkdir(parents=True, exist_ok=True)
    models = path / "models"
    models.mkdir(exist_ok=True)
    database = path / "courseprice.sqlite3"
    if not database.exists():
        if not DEMO_DB.is_file():
            raise FileNotFoundError("Не найдена начальная база данных.")
        shutil.copy2(DEMO_DB, database)
        if SEED_MODELS.is_dir():
            for model in SEED_MODELS.glob("*.joblib"):
                shutil.copy2(model, models / model.name)
    from .db import Database
    Database(database).provision_users(path / INITIAL_CREDENTIALS_FILE)
    return database, models


def read_initial_credentials(path):
    """Используется при первом входе и на изолированной копии в тестах."""
    return json.loads((Path(path) / INITIAL_CREDENTIALS_FILE).read_text(encoding="utf-8"))

