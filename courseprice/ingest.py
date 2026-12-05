"""Нормализация исходных CSV без вымышленных цен и дат."""
import csv
import io
import math
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from .db import lookup, source_id, now

CATALOG_FIELDS = ("id", "school", "course", "direction", "course_total_rub",
                  "checked", "page")
HISTORY_FIELDS = ("date", "id", "school", "course", "course_total_rub", "page")
SOURCE_URL = "https://kurs-radar.pro/"


def text(value, max_length=1000):
    return str(value or "").strip()[:max_length]


def numeric(value):
    if value is None or value == "":
        return None
    value = re.sub(r"\s+", "", str(value)).replace(",", ".")
    if value in ("", "—", "-"):
        return None
    result = float(value)
    if not math.isfinite(result) or result < 0:
        raise ValueError("Числовое поле должно быть конечным и неотрицательным.")
    return result


def iso_day(value):
    day = date.fromisoformat(str(value))
    return day.isoformat()


def duration_months(value):
    # Переводим только однозначно заданные сроки; 32 урока не равны 32 месяцам.
    s = text(value).lower().replace(",", ".")
    match = re.fullmatch(r"(?:до\s+)?(\d+(?:\.\d+)?)\s*(месяц(?:а|ев)?|мес\.?)", s)
    if match:
        return float(match.group(1))
    match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(год(?:а)?|лет|г\.?|года)", s)
    if match:
        return float(match.group(1)) * 12
    match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(недел(?:я|и|ь)|нед\.?)", s)
    if match:
        return round(float(match.group(1)) / 4.345, 3)
    match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(дней|день|дня)", s)
    if match:
        return round(float(match.group(1)) / 30.4375, 3)
    match = re.fullmatch(r"(\d+)\s*(?:года|год|лет)\s+(\d+)\s*(?:месяцев|месяца|месяц)", s)
    if match:
        return int(match.group(1)) * 12 + int(match.group(2))
    return None


def valid_page(value):
    url = text(value, 2000)
    result = urlparse(url)
    if result.scheme not in ("http", "https") or not result.netloc:
        raise ValueError("Укажите ссылку на источник (http:// или https://).")
    return url


def validate(row, kind):
    required = CATALOG_FIELDS if kind == "catalog" else HISTORY_FIELDS
    missing = [key for key in required if key not in row]
    if missing:
        raise ValueError("Отсутствуют поля: " + ", ".join(missing))
    normalized = {
        "external_id": text(row["id"], 250),
        "school": text(row["school"], 250),
        "title": text(row["course"], 500),
        "page": valid_page(row["page"]),
        "day": iso_day(row["checked"] if kind == "catalog" else row["date"]),
        "total": numeric(row.get("course_total_rub")),
        "payment": numeric(row.get("payment_rub")),
        "payment_per": text(row.get("payment_per"), 80),
        "old_price": numeric(row.get("old_price_rub")),
    }
    if not all(normalized[key] for key in ("external_id", "school", "title")):
        raise ValueError("ID, школа и название обязательны.")
    if kind == "catalog":
        normalized.update(
            category=text(row.get("direction"), 250) or "Прочее",
            duration=text(row.get("duration"), 250),
            duration_months=duration_months(row.get("duration")),
            document=text(row.get("document"), 250),
            guarantee=text(row.get("guarantee"), 250),
            installment_months=numeric(row.get("installment_months")),
            hour_price=numeric(row.get("hour_price_rub")),
        )
    return normalized


def parse_csv(content, kind):
    """Ошибки собираются построчно, поэтому одна неверная цена не теряет весь файл."""
    if kind not in ("catalog", "history"):
        raise ValueError("Выберите формат каталога либо истории.")
    if not content.strip():
        raise ValueError("Файл пуст.")
    reader = csv.DictReader(io.StringIO(content.lstrip("\ufeff")))
    required = CATALOG_FIELDS if kind == "catalog" else HISTORY_FIELDS
    if not reader.fieldnames or not set(required).issubset(reader.fieldnames):
        raise ValueError("Неверные заголовки. Обязательные: " + ", ".join(required))
    if len(reader.fieldnames) != len(set(reader.fieldnames)):
        raise ValueError("В CSV повторяются названия столбцов.")
    valid, errors = [], []
    line = reader.line_num + 1
    for row in reader:
        try:
            if None in row or any(row[key] is None for key in required):
                raise ValueError("Количество полей строки не соответствует заголовку.")
            valid.append(validate(row, kind))
        except (ValueError, TypeError) as exc:
            errors.append({"line": line, "error": str(exc)})
        line = reader.line_num + 1
    return valid, errors


def upsert_catalog(conn, row, src):
    school = lookup(conn, "schools", row["school"])
    category = lookup(conn, "categories", row["category"])
    conn.execute("""INSERT INTO courses(external_id,title,school_id,category_id,source_id,page,
                 duration,duration_months,document,guarantee,installment_months,hour_price,checked,active)
                 VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,1)
                 ON CONFLICT(external_id) DO UPDATE SET title=excluded.title,
                 school_id=excluded.school_id,category_id=excluded.category_id,
                 source_id=excluded.source_id,page=excluded.page,duration=excluded.duration,
                 duration_months=excluded.duration_months,document=excluded.document,
                 guarantee=excluded.guarantee,installment_months=excluded.installment_months,
                 hour_price=excluded.hour_price,checked=excluded.checked,active=1
                 WHERE excluded.checked >= courses.checked""",
                 (row["external_id"], row["title"], school, category, src, row["page"],
                  row["duration"], row["duration_months"], row["document"], row["guarantee"],
                  row["installment_months"], row["hour_price"], row["day"]))
    course_id = conn.execute("SELECT id FROM courses WHERE external_id=?",
                             (row["external_id"],)).fetchone()[0]
    upsert_price(conn, course_id, row, src)
    return course_id


def upsert_price(conn, course_id, row, src):
    conn.execute("""INSERT INTO price_observations(course_id,observed_on,total,payment,
                 payment_per,old_price,source_id) VALUES (?,?,?,?,?,?,?)
                 ON CONFLICT(course_id,observed_on) DO UPDATE SET
                 total=excluded.total,payment=excluded.payment,payment_per=excluded.payment_per,
                 old_price=COALESCE(excluded.old_price,price_observations.old_price),source_id=excluded.source_id""",
                 (course_id, row["day"], row["total"], row["payment"], row["payment_per"],
                  row["old_price"], src))


def apply_rows(db, rows, errors, kind, file_name, user_id=None, source_url=SOURCE_URL,
               source_name="Kurs-Radar", license_name="CC BY 4.0"):
    accepted = 0
    rejected = list(errors)
    with db.connect() as conn:
        src = source_id(conn, source_name, source_url, license_name)
        for index, row in enumerate(rows, 1):
            if kind == "catalog":
                upsert_catalog(conn, row, src)
            else:
                course = conn.execute("SELECT id FROM courses WHERE external_id=?",
                                      (row["external_id"],)).fetchone()
                if not course:
                    # Исторические позиции, которых уже нет в каталоге, остаются в БД,
                    # но не используются в обучении по текущим характеристикам.
                    school = lookup(conn, "schools", row["school"])
                    category = lookup(conn, "categories", "Исторические позиции")
                    cursor = conn.execute("""INSERT INTO courses(external_id,title,school_id,
                        category_id,source_id,page,checked,active) VALUES (?,?,?,?,?,?,?,0)""",
                        (row["external_id"], row["title"], school, category, src,
                         row["page"], row["day"]))
                    course_id = cursor.lastrowid
                else:
                    course_id = course[0]
                upsert_price(conn, course_id, row, src)
            accepted += 1
        conn.execute("""INSERT INTO import_batches(file_name,kind,started_at,user_id,accepted,rejected,notes)
                     VALUES (?,?,?,?,?,?,?)""",
                     (Path(file_name).name, kind, now(), user_id, accepted, len(rejected),
                      "\n".join(f"{e['line']}: {e['error']}" for e in rejected[:50])))
    return {"accepted": accepted, "rejected": len(rejected), "errors": rejected[:100]}


def load_seed(db, raw_dir):
    for name, kind in (("courses.csv", "catalog"), ("prices_daily.csv", "history")):
        content = (Path(raw_dir) / name).read_text(encoding="utf-8-sig")
        rows, errors = parse_csv(content, kind)
        result = apply_rows(db, rows, errors, kind, name)
        print(name, result["accepted"], "принято;", result["rejected"], "ошибок")
        if result["rejected"]:
            print(result["errors"][:5])

