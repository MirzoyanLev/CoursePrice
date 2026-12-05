"""HTTP API. Клиент не выполняет запросы SQL и не получает хеши паролей."""
from datetime import datetime, timedelta, timezone
from functools import wraps
from pathlib import Path
from statistics import median
import hmac
import json
import secrets
import sqlite3
import threading

from flask import Flask, g, jsonify, request
from waitress import create_server

from .db import Database, now, password_digest, token_digest, lookup, source_id
from .ingest import parse_csv, apply_rows, validate, upsert_catalog, valid_page, numeric
from .ml import model_info, predict, temporal_forecast, train_models

ADMIN = ("admin",)
EDITORS = ("admin", "analyst")
SETTINGS = {"theme": ("light", "dark"), "page_size": ("25", "50", "100"),
            "horizon": ("3", "7", "14"), "start_page": ("dashboard", "catalog"),
            "export_dir": None}


class APIError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def json_body():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise APIError("Ожидается объект JSON.")
    return payload


def auth(*roles):
    def decorator(fn):
        @wraps(fn)
        def guarded(*args, **kwargs):
            token = request.headers.get("Authorization", "").removeprefix("Bearer ")
            if not token or len(token) > 200 or not token.isascii():
                raise APIError("Выполните вход.", 401)
            user = g.db.row("""SELECT u.id,u.login,u.display_name,r.code AS role,r.name AS role_name
                FROM sessions s JOIN users u ON u.id=s.user_id JOIN roles r ON r.id=u.role_id
                WHERE s.token_hash=? AND s.expires_at>? AND u.active=1""", (token_digest(token), now()))
            if user is None:
                raise APIError("Сеанс завершен. Выполните вход повторно.", 401)
            if roles and user["role"] not in roles:
                raise APIError("Недостаточно прав для этой операции.", 403)
            g.user = user
            g.token = token
            return fn(*args, **kwargs)
        return guarded
    return decorator


def catalog_filter(params):
    clauses = ["active=1"]
    values = []
    for key in ("school", "category"):
        value = params.get(key)
        if value:
            clauses.append(f"{key}=?")
            values.append(value)
    query = params.get("q", "").strip()
    if query:
        # COLLATE NOCASE SQLite не выполняет регистронезависимый поиск по
        # кириллице. LOWER заменяется зарегистрированной в запросе функцией.
        clauses.append("(instr(casefold(title),?)>0 OR instr(casefold(school),?)>0)")
        values.extend([query.casefold(), query.casefold()])
    limits = {}
    for option, operator in (("min_price", ">="), ("max_price", "<=")):
        if params.get(option) not in (None, ""):
            amount = numeric(params[option])
            if amount is None:
                raise ValueError("Введите числовую границу цены.")
            clauses.append(f"total{operator}?")
            values.append(amount)
            limits[option] = amount
    if limits.get("min_price", 0) > limits.get("max_price", float("inf")):
        raise ValueError("Минимальная цена не может превышать максимальную.")
    return " AND ".join(clauses), values


def query_catalog(db, params, all_rows=False):
    where, args = catalog_filter(params)
    sorts = {"title": "title", "price": "total", "duration": "duration_months",
             "date": "observed_on", "school": "school"}
    order = sorts.get(params.get("sort"), "title")
    direction = "DESC" if params.get("desc") == "1" else "ASC"
    page = max(1, int(params.get("page", 1)))
    size = min(100, max(10, int(params.get("size", 50))))
    with db.connect() as conn:
        conn.create_function("casefold", 1, lambda x: (x or "").casefold(), deterministic=True)
        count = conn.execute(f"SELECT COUNT(*) FROM course_view WHERE {where}", args).fetchone()[0]
        if not all_rows and (page - 1) * size >= count:
            return {"rows": [], "total": count, "page": page, "size": size}
        sql = f"SELECT * FROM course_view WHERE {where} ORDER BY ({order} IS NULL),{order} {direction},id"
        if not all_rows:
            sql += " LIMIT ? OFFSET ?"
            args = [*args, size, (page-1)*size]
        rows = [dict(x) for x in conn.execute(sql, args)]
    return {"rows": rows, "total": count, "page": page, "size": size}


def grouped_market(rows, field):
    groups = {}
    for row in rows:
        key = row[field]
        item = groups.setdefault(key, {"name": key, "count": 0, "values": []})
        item["count"] += 1
        if row["total"] is not None and row["total"] > 0:
            item["values"].append(row["total"])
    result = []
    for item in groups.values():
        prices = item.pop("values")
        result.append({**item, "priced": len(prices), "median": median(prices) if prices else None,
                       "min": min(prices) if prices else None, "max": max(prices) if prices else None})
    return sorted(result, key=lambda x: (-x["count"], x["name"]))


def market_history(db, category=None):
    args = []
    condition = "p.total>0 AND c.active=1"
    if category:
        condition += " AND g.name=?"
        args.append(category)
    rows = db.rows(f"""SELECT p.observed_on,p.total FROM price_observations p
        JOIN courses c ON c.id=p.course_id JOIN categories g ON c.category_id=g.id
        WHERE {condition} ORDER BY p.observed_on""", args)
    by_day = {}
    for r in rows:
        by_day.setdefault(r["observed_on"], []).append(r["total"])
    return [{"date": d, "median": median(v), "n": len(v)} for d, v in by_day.items()]


def dashboard(db, category=None):
    rows = query_catalog(db, {"category": category}, all_rows=True)["rows"]
    prices = [r["total"] for r in rows if r["total"] is not None and r["total"] > 0]
    categories = grouped_market(rows, "category")
    schools = grouped_market(rows, "school")
    changes = db.rows("""WITH ends AS (
        SELECT course_id,MIN(observed_on) AS first_day,MAX(observed_on) AS last_day
        FROM price_observations WHERE total>0 GROUP BY course_id)
        SELECT c.id,c.title,s.name AS school,g.name AS category,a.total AS first,b.total AS last,
               e.first_day,e.last_day,ROUND((b.total/a.total-1)*100,2) AS change
        FROM ends e JOIN courses c ON c.id=e.course_id JOIN schools s ON s.id=c.school_id
        JOIN categories g ON c.category_id=g.id
        JOIN price_observations a ON a.course_id=e.course_id AND a.observed_on=e.first_day
        JOIN price_observations b ON b.course_id=e.course_id AND b.observed_on=e.last_day
        WHERE c.active=1 AND e.first_day<>e.last_day AND a.total<>b.total
        ORDER BY ABS(b.total/a.total-1) DESC""")
    if category:
        changes = [r for r in changes if r["category"] == category]
    return {"courses": len(rows), "priced": len(prices), "median": median(prices) if prices else None,
            "schools": len(schools), "categories_count": len(categories),
            "categories": categories, "school_groups": schools,
            "trend": market_history(db, category), "changes": changes[:14], "prices": prices}


def create_app(database_path, model_directory):
    db = Database(database_path)
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024

    @app.before_request
    def database_context():
        g.db = db

    @app.errorhandler(APIError)
    def custom_error(error):
        return jsonify(error=str(error)), error.status

    @app.errorhandler(ValueError)
    @app.errorhandler(TypeError)
    def invalid(error):
        return jsonify(error=str(error) or "Некорректные данные."), 400

    @app.errorhandler(sqlite3.IntegrityError)
    def conflict(error):
        return jsonify(error="Запись уже существует или нарушает связь в БД."), 409

    @app.errorhandler(413)
    def too_large(_):
        return jsonify(error="Размер запроса превышает 20 МБ."), 413

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.post("/login")
    def login():
        data = json_body()
        username = str(data.get("login", "")).strip()
        password = str(data.get("password", ""))
        user = db.row("""SELECT u.*,r.code AS role,r.name AS role_name FROM users u
                         JOIN roles r ON r.id=u.role_id WHERE login=? AND active=1""", (username,))
        if not user or not hmac.compare_digest(password_digest(password, user["salt"])[0],
                                                user["password_hash"]):
            raise APIError("Неверный логин или пароль.", 401)
        token = secrets.token_urlsafe(32)
        expires = (datetime.now(timezone.utc)+timedelta(hours=12)).isoformat(timespec="seconds")
        with db.connect() as conn:
            conn.execute("DELETE FROM sessions WHERE expires_at<=?", (now(),))
            conn.execute("INSERT INTO sessions VALUES (?,?,?)", (token_digest(token), user["id"], expires))
        db.audit(user["id"], "Вход", username)
        return {"token": token, "user": {k: user[k] for k in ("id","login","display_name","role","role_name")}}

    @app.post("/logout")
    @auth()
    def logout():
        db.execute("DELETE FROM sessions WHERE token_hash=?", (token_digest(g.token),))
        db.audit(g.user["id"], "Выход", g.user["login"])
        return {"ok": True}

    @app.get("/profile")
    @auth()
    def profile():
        stats = db.row("""SELECT (SELECT COUNT(*) FROM predictions WHERE user_id=?) AS predictions,
                  (SELECT COUNT(*) FROM report_log WHERE user_id=?) AS reports,
                  (SELECT COUNT(*) FROM time_forecasts WHERE user_id=?) AS forecasts""",
                       (g.user["id"],)*3)
        return {**g.user, **stats}

    @app.post("/profile")
    @auth()
    def save_profile():
        data = json_body()
        name = str(data.get("display_name", "")).strip()
        if not 2 <= len(name) <= 100:
            raise APIError("Имя должно содержать от 2 до 100 символов.")
        password = str(data.get("new_password", ""))
        if password:
            user = db.row("SELECT salt,password_hash FROM users WHERE id=?", (g.user["id"],))
            if not hmac.compare_digest(password_digest(str(data.get("old_password","")), user["salt"])[0],
                                       user["password_hash"]):
                raise APIError("Текущий пароль введен неверно.")
            if len(password) < 8:
                raise APIError("Новый пароль: минимум 8 символов.")
            digest, salt = password_digest(password)
            db.execute("UPDATE users SET display_name=?,password_hash=?,salt=? WHERE id=?",
                       (name, digest, salt, g.user["id"]))
            db.execute("DELETE FROM sessions WHERE user_id=? AND token_hash<>?",
                       (g.user["id"], token_digest(g.token)))
        else:
            db.execute("UPDATE users SET display_name=? WHERE id=?", (name,g.user["id"]))
        db.audit(g.user["id"], "Профиль", "Изменены данные профиля")
        return {"ok": True}

    @app.get("/dictionaries")
    @auth()
    def dictionaries():
        return {k: [r["name"] for r in db.rows(f"SELECT name FROM {table} ORDER BY name")]
                for k, table in (("schools","schools"),("categories","categories"))}

    @app.get("/catalog")
    @auth()
    def catalog():
        return query_catalog(db, request.args)

    @app.get("/catalog/all")
    @auth()
    def catalog_all():
        return query_catalog(db, request.args, all_rows=True)

    @app.get("/courses/<int:course_id>")
    @auth()
    def detail(course_id):
        row = db.row("SELECT * FROM course_view WHERE id=?", (course_id,))
        if not row:
            raise APIError("Курс не найден.", 404)
        row["history"] = db.rows("""SELECT observed_on,total,payment,payment_per,old_price
                             FROM price_observations WHERE course_id=? ORDER BY observed_on""", (course_id,))
        return row

    @app.post("/courses")
    @auth(*EDITORS)
    def add_course():
        return save_course(None)

    @app.put("/courses/<int:course_id>")
    @auth(*EDITORS)
    def edit_course(course_id):
        return save_course(course_id)

    def save_course(course_id):
        payload = json_body()
        if course_id is not None:
            existing = db.row("SELECT external_id,checked FROM courses WHERE id=?", (course_id,))
            if not existing:
                raise APIError("Курс не найден.", 404)
            payload["id"] = existing["external_id"]
            if payload.get("checked","") < existing["checked"]:
                raise APIError("Дата изменения не может быть раньше даты карточки.")
        else:
            payload["id"] = "manual-" + secrets.token_hex(10)
        row = validate(payload, "catalog")
        with db.connect() as conn:
            src = source_id(conn, "Ручной ввод", row["page"], "Сведения с указанием источника")
            new_id = upsert_catalog(conn, row, src)
        db.audit(g.user["id"], "Курс", f"Сохранена запись {new_id}: {row['title']}")
        return {"id": new_id}

    @app.delete("/courses/<int:course_id>")
    @auth(*EDITORS)
    def archive(course_id):
        if not db.row("SELECT id FROM courses WHERE id=?", (course_id,)):
            raise APIError("Курс не найден.", 404)
        db.execute("UPDATE courses SET active=0 WHERE id=?", (course_id,))
        db.audit(g.user["id"], "Архив", f"Курс {course_id}")
        return {"ok": True}

    @app.get("/schools")
    @auth()
    def schools():
        return grouped_market(query_catalog(db, {}, all_rows=True)["rows"], "school")

    @app.get("/dashboard")
    @auth()
    def dash():
        return dashboard(db, request.args.get("category"))

    @app.get("/history")
    @auth()
    def history():
        return market_history(db, request.args.get("category"))

    @app.get("/sources")
    @auth()
    def sources():
        return db.rows("SELECT * FROM sources ORDER BY id")

    @app.post("/import/preview")
    @auth(*EDITORS)
    def preview():
        payload = json_body()
        rows, errors = parse_csv(str(payload.get("content","")), payload.get("kind"))
        return {"valid": len(rows), "rejected": len(errors), "rows": rows[:100], "errors": errors[:100]}

    @app.post("/import/apply")
    @auth(*EDITORS)
    def import_data():
        payload = json_body()
        rows, errors = parse_csv(str(payload.get("content","")), payload.get("kind"))
        url = valid_page(payload.get("source_url", "https://kurs-radar.pro/"))
        result = apply_rows(db, rows, errors, payload.get("kind"), payload.get("file_name","import.csv"),
                            g.user["id"], url, str(payload.get("source_name","Импорт"))[:200],
                            str(payload.get("license",""))[:200])
        db.audit(g.user["id"], "Импорт", f"Принято {result['accepted']}; ошибок {result['rejected']}")
        return result

    @app.get("/imports")
    @auth(*EDITORS)
    def imports():
        return db.rows("SELECT * FROM import_batches ORDER BY id DESC LIMIT 100")

    @app.get("/models")
    @auth()
    def models():
        raw = request.args.get("run_id")
        return model_info(db, int(raw) if raw else None)

    @app.get("/model-runs")
    @auth()
    def model_runs():
        return db.rows("SELECT * FROM model_runs ORDER BY id DESC")

    @app.post("/models/train")
    @auth(*EDITORS)
    def train():
        seed = int(json_body().get("seed",42))
        if not 0 <= seed <= 999999:
            raise APIError("Seed должен быть от 0 до 999999.")
        return train_models(db, model_directory, g.user["id"], seed)

    @app.post("/predict")
    @auth()
    def prediction():
        payload = json_body()
        return predict(db, model_directory, g.user["id"], payload.get("features",{}),
                       payload.get("model"), payload.get("run_id"))

    @app.get("/predictions")
    @auth()
    def predictions():
        return db.rows("""SELECT id,created_at,model_name,estimate,lower_bound,upper_bound,features
                          FROM predictions WHERE user_id=? ORDER BY id DESC LIMIT 200""", (g.user["id"],))

    @app.get("/time-forecasts")
    @auth()
    def time_forecasts():
        return db.rows("""SELECT f.id,f.created_at,f.horizon,f.method,f.result,c.title,c.id AS course_id
                          FROM time_forecasts f JOIN courses c ON c.id=f.course_id
                          WHERE f.user_id=? ORDER BY f.id DESC LIMIT 200""", (g.user["id"],))

    @app.post("/forecast")
    @auth()
    def forecast():
        data = json_body()
        return temporal_forecast(db,g.user["id"],int(data.get("course_id")),data.get("horizon",7))

    @app.get("/comparisons")
    @auth()
    def comparisons():
        return db.rows("""SELECT * FROM saved_comparisons WHERE user_id=? ORDER BY id DESC""", (g.user["id"],))

    @app.post("/comparisons")
    @auth()
    def save_comparison():
        data = json_body()
        ids = list(dict.fromkeys(int(i) for i in data.get("ids",[])))
        title = str(data.get("title","")).strip()
        if not title or not 2 <= len(ids) <= 6:
            raise APIError("Укажите название и от 2 до 6 курсов.")
        placeholders = ','.join('?' for _ in ids)
        if db.row(f"SELECT COUNT(*) AS n FROM courses WHERE id IN ({placeholders})", ids)["n"] != len(ids):
            raise APIError("Один из выбранных курсов не найден.")
        db.execute("INSERT INTO saved_comparisons(user_id,created_at,title,course_ids) VALUES (?,?,?,?)",
                   (g.user["id"],now(),title[:100],json.dumps(ids)))
        return {"ok": True}

    @app.delete("/comparisons/<int:comparison_id>")
    @auth()
    def delete_comparison(comparison_id):
        db.execute("DELETE FROM saved_comparisons WHERE id=? AND user_id=?", (comparison_id,g.user["id"]))
        return {"ok": True}

    @app.get("/report-log")
    @auth()
    def report_log():
        return db.rows("SELECT * FROM report_log WHERE user_id=? ORDER BY id DESC", (g.user["id"],))

    @app.post("/report-log")
    @auth()
    def report_created():
        data = json_body()
        db.execute("INSERT INTO report_log(user_id,created_at,report_type,file_name) VALUES (?,?,?,?)",
                   (g.user["id"],now(),str(data.get("type","Отчет"))[:200],
                    Path(str(data.get("file_name",""))).name))
        return {"ok": True}

    @app.get("/settings")
    @auth()
    def settings():
        return {r["key"]: r["value"] for r in db.rows("SELECT * FROM settings WHERE user_id=?", (g.user["id"],))}

    @app.put("/settings")
    @auth()
    def save_settings():
        data = json_body()
        with db.connect() as conn:
            for key, value in data.items():
                if key not in SETTINGS or (SETTINGS[key] and value not in SETTINGS[key]):
                    raise APIError("Недопустимое значение настройки: " + key)
                conn.execute("""INSERT INTO settings(user_id,key,value) VALUES (?,?,?)
                                ON CONFLICT(user_id,key) DO UPDATE SET value=excluded.value""",
                             (g.user["id"],key,str(value)[:1000]))
        return {"ok": True}

    @app.get("/users")
    @auth(*ADMIN)
    def users():
        return db.rows("""SELECT u.id,u.login,u.display_name,u.active,r.code AS role,
                        r.name AS role_name,u.created_at FROM users u JOIN roles r ON u.role_id=r.id
                        ORDER BY u.id""")

    @app.post("/users")
    @auth(*ADMIN)
    def new_user():
        return update_user(None)

    @app.put("/users/<int:uid>")
    @auth(*ADMIN)
    def edit_user(uid):
        return update_user(uid)

    def update_user(uid):
        data = json_body()
        username = str(data.get("login","")).strip()
        name = str(data.get("display_name","")).strip()
        role = data.get("role")
        password = str(data.get("password",""))
        active = int(bool(data.get("active",True)))
        if not 3 <= len(username) <= 50 or not 2 <= len(name) <= 100 or role not in ("admin","analyst","viewer"):
            raise APIError("Проверьте логин, имя и роль.")
        if (uid is None or password) and len(password) < 8:
            raise APIError("Пароль должен содержать минимум 8 символов.")
        if uid == g.user["id"] and (role != "admin" or not active):
            raise APIError("Нельзя отключить или понизить собственную учетную запись.")
        if uid is None:
            digest,salt = password_digest(password)
            db.execute("""INSERT INTO users(login,display_name,password_hash,salt,role_id,active,created_at)
                       VALUES (?,?,?,?,(SELECT id FROM roles WHERE code=?),?,?)""",
                       (username,name,digest,salt,role,active,now()))
        else:
            db.execute("""UPDATE users SET login=?,display_name=?,role_id=(SELECT id FROM roles WHERE code=?),
                       active=? WHERE id=?""", (username,name,role,active,uid))
            if password:
                digest,salt = password_digest(password)
                db.execute("UPDATE users SET password_hash=?,salt=? WHERE id=?", (digest,salt,uid))
                db.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
        db.audit(g.user["id"], "Пользователи", f"Сохранен {username}, роль {role}")
        return {"ok": True}

    @app.get("/audit")
    @auth(*ADMIN)
    def audit():
        return db.rows("""SELECT a.created_at,a.action,a.detail,COALESCE(u.login,'система') AS login
                       FROM audit_log a LEFT JOIN users u ON u.id=a.user_id ORDER BY a.id DESC LIMIT 300""")

    return app


class LocalServer:
    """Запуск WSGI на свободном порту обратной петли без доступа из внешней сети."""
    def __init__(self, database_path, model_directory):
        self.app = create_app(database_path, model_directory)
        self.server = create_server(self.app, host="127.0.0.1", port=0, threads=4)
        self.url = f"http://127.0.0.1:{self.server.effective_port}"
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def start(self):
        self.thread.start()
        return self.url

    def close(self):
        self.server.close()

