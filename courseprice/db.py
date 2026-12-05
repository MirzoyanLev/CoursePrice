"""Работа с реляционным хранилищем. Соединения разделены по запросам."""
from contextlib import contextmanager
from datetime import datetime, timezone
import sqlite3
import hashlib
import json
import os
import secrets
from pathlib import Path

SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS roles(
    id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL, name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS users(
    id INTEGER PRIMARY KEY, login TEXT UNIQUE COLLATE NOCASE NOT NULL,
    display_name TEXT NOT NULL, password_hash TEXT NOT NULL, salt TEXT NOT NULL,
    role_id INTEGER NOT NULL REFERENCES roles(id), active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(
    token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
    expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS schools(
    id INTEGER PRIMARY KEY, name TEXT UNIQUE COLLATE NOCASE NOT NULL);
CREATE TABLE IF NOT EXISTS categories(
    id INTEGER PRIMARY KEY, name TEXT UNIQUE COLLATE NOCASE NOT NULL);
CREATE TABLE IF NOT EXISTS sources(
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, url TEXT UNIQUE NOT NULL, license TEXT);
CREATE TABLE IF NOT EXISTS courses(
    id INTEGER PRIMARY KEY, external_id TEXT UNIQUE NOT NULL, title TEXT NOT NULL,
    school_id INTEGER NOT NULL REFERENCES schools(id),
    category_id INTEGER NOT NULL REFERENCES categories(id),
    source_id INTEGER NOT NULL REFERENCES sources(id), page TEXT NOT NULL,
    duration TEXT, duration_months REAL, document TEXT, guarantee TEXT,
    installment_months REAL, hour_price REAL, active INTEGER NOT NULL DEFAULT 1,
    checked TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS price_observations(
    id INTEGER PRIMARY KEY, course_id INTEGER NOT NULL REFERENCES courses(id),
    observed_on TEXT NOT NULL, total REAL CHECK(total >= 0),
    payment REAL CHECK(payment >= 0), payment_per TEXT, old_price REAL,
    source_id INTEGER NOT NULL REFERENCES sources(id),
    UNIQUE(course_id, observed_on));
CREATE INDEX IF NOT EXISTS idx_prices_date ON price_observations(observed_on);
CREATE INDEX IF NOT EXISTS idx_prices_course ON price_observations(course_id,observed_on);
CREATE INDEX IF NOT EXISTS idx_courses_category ON courses(category_id, school_id);
CREATE TABLE IF NOT EXISTS import_batches(
    id INTEGER PRIMARY KEY, file_name TEXT NOT NULL, kind TEXT NOT NULL,
    started_at TEXT NOT NULL, user_id INTEGER REFERENCES users(id),
    accepted INTEGER NOT NULL, rejected INTEGER NOT NULL, notes TEXT);
CREATE TABLE IF NOT EXISTS model_runs(
    id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, user_id INTEGER REFERENCES users(id),
    sample_count INTEGER NOT NULL, train_count INTEGER NOT NULL, test_count INTEGER NOT NULL,
    seed INTEGER NOT NULL, best_name TEXT NOT NULL, dataset_hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS model_scores(
    id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES model_runs(id),
    name TEXT NOT NULL, cv_mae REAL NOT NULL, mae REAL NOT NULL, rmse REAL NOT NULL,
    r2 REAL NOT NULL, artifact TEXT, details TEXT NOT NULL, UNIQUE(run_id,name));
CREATE TABLE IF NOT EXISTS predictions(
    id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
    run_id INTEGER NOT NULL REFERENCES model_runs(id), model_name TEXT NOT NULL,
    created_at TEXT NOT NULL, features TEXT NOT NULL, estimate REAL NOT NULL,
    lower_bound REAL NOT NULL, upper_bound REAL NOT NULL);
CREATE TABLE IF NOT EXISTS time_forecasts(
    id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
    course_id INTEGER NOT NULL REFERENCES courses(id), created_at TEXT NOT NULL,
    horizon INTEGER NOT NULL, method TEXT NOT NULL, result TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS report_log(
    id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL, report_type TEXT NOT NULL, file_name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS settings(
    user_id INTEGER NOT NULL REFERENCES users(id), key TEXT NOT NULL,
    value TEXT NOT NULL, PRIMARY KEY(user_id,key));
CREATE TABLE IF NOT EXISTS audit_log(
    id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id),
    created_at TEXT NOT NULL, action TEXT NOT NULL, detail TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS saved_comparisons(
    id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL, title TEXT NOT NULL, course_ids TEXT NOT NULL);
CREATE VIEW IF NOT EXISTS course_view AS
SELECT c.id,c.external_id,c.title,s.name AS school,g.name AS category,c.page,
       c.duration,c.duration_months,c.document,c.guarantee,c.installment_months,
       c.hour_price,c.active,c.checked,p.total,p.payment,p.payment_per,p.old_price,
       p.observed_on,src.name AS source,src.url AS source_url
FROM courses c JOIN schools s ON s.id=c.school_id
JOIN categories g ON g.id=c.category_id JOIN sources src ON src.id=c.source_id
LEFT JOIN price_observations p ON p.id=(
    SELECT x.id FROM price_observations x WHERE x.course_id=c.id
    ORDER BY x.observed_on DESC LIMIT 1);
"""

DEMO_USERS = [
    ("admin", "Администратор", "admin"),
    ("analyst", "Аналитик", "analyst"),
    ("viewer", "Пользователь", "viewer"),
]


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def password_digest(password, salt=None):
    # Пароли не храним в открытом виде; соль индивидуальна для каждой записи.
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                 bytes.fromhex(salt), 310000).hex()
    return digest, salt


def token_digest(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()


class Database:
    def __init__(self, path):
        self.path = Path(path)

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=15000")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript(SCHEMA)
            for code, name in (("admin", "Администратор"), ("analyst", "Аналитик"),
                               ("viewer", "Пользователь")):
                conn.execute("INSERT OR IGNORE INTO roles(code,name) VALUES (?,?)", (code, name))
    def provision_users(self, credentials_path):
        """Создать уникальные начальные пароли только в новой рабочей базе."""
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if conn.execute("SELECT 1 FROM users LIMIT 1").fetchone():
                return False
            credentials = {}
            for login, name, code in DEMO_USERS:
                password = secrets.token_urlsafe(18)
                digest, salt = password_digest(password)
                conn.execute("""INSERT INTO users(login,display_name,password_hash,salt,role_id,created_at)
                              VALUES (?,?,?,?,(SELECT id FROM roles WHERE code=?),?)""",
                             (login, name, digest, salt, code, now()))
                credentials[login] = password
            # Файл остается только в личном каталоге пользователя, а не в репозитории.
            target = Path(credentials_path)
            temporary = target.with_suffix(".tmp")
            fd = os.open(temporary, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(credentials, stream, ensure_ascii=False, indent=2)
            os.replace(temporary, target)
            return True

    def rows(self, sql, args=()):
        with self.connect() as conn:
            return [dict(row) for row in conn.execute(sql, args)]

    def row(self, sql, args=()):
        result = self.rows(sql, args)
        return result[0] if result else None

    def execute(self, sql, args=()):
        with self.connect() as conn:
            return conn.execute(sql, args).lastrowid

    def audit(self, user_id, action, detail):
        self.execute("INSERT INTO audit_log(user_id,created_at,action,detail) VALUES (?,?,?,?)",
                     (user_id, now(), action, str(detail)[:2000]))

    def backup(self, destination):
        destination = Path(destination)
        if destination.resolve() == self.path.resolve():
            raise ValueError("Резервная копия должна иметь отдельный путь.")
        with self.connect() as source, sqlite3.connect(destination) as target:
            source.backup(target)


def lookup(conn, table, value):
    """Идентификаторы справочников создает только этот ограниченный метод."""
    if table not in ("schools", "categories"):
        raise ValueError("Неизвестный справочник")
    conn.execute(f"INSERT OR IGNORE INTO {table}(name) VALUES (?)", (value,))
    return conn.execute(f"SELECT id FROM {table} WHERE name=?", (value,)).fetchone()[0]


def source_id(conn, name, url, license_name=""):
    conn.execute("INSERT OR IGNORE INTO sources(name,url,license) VALUES (?,?,?)",
                 (name, url, license_name))
    return conn.execute("SELECT id FROM sources WHERE url=?", (url,)).fetchone()[0]

