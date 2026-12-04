"""Проверка входных данных, структуры БД, расчетов и создаваемых документов."""
import hashlib
import json
import math
import secrets
import sqlite3
from pathlib import Path

import numpy as np
import pytest
from docx import Document
from openpyxl import load_workbook

from courseprice.config import RAW_DIR, DEMO_DB, initialize_workspace,read_initial_credentials
from courseprice.db import Database,password_digest
from courseprice.ingest import duration_months,numeric,parse_csv
from courseprice.ml import metrics,training_frame,model_info,document_type
from courseprice.reports import export_table


@pytest.mark.parametrize("text,expected",[
    ("4 года 6 месяцев",54),("7 месяцев",7),("2,5 месяца",2.5),
    ("1 неделя",0.230),("32 урока",None),("",None)
])
def test_duration(text,expected):
    value=duration_months(text)
    assert value == expected if expected is None else abs(value-expected)<0.001


@pytest.mark.parametrize("text",["-3","nan","inf","не число"])
def test_invalid_price(text):
    with pytest.raises(ValueError):
        numeric(text)


def test_missing_price():
    assert numeric("") is None
    assert numeric("0")==0
    assert numeric("120 000,5")==120000.5


def test_password_storage():
    random_value=secrets.token_urlsafe(18)
    digest,salt=password_digest(random_value)
    assert password_digest(random_value,salt)[0]==digest
    assert password_digest(random_value+"x",salt)[0]!=digest
    assert random_value not in digest


def test_no_credentials_in_seed():
    with sqlite3.connect(DEMO_DB) as conn:
        assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]==0
        assert conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]==0


def test_workspace_credentials(tmp_path):
    a,b=tmp_path/"a",tmp_path/"b"
    first,_=initialize_workspace(a)
    initialize_workspace(b)
    original=read_initial_credentials(a)
    independent=read_initial_credentials(b)
    assert set(original)=={"admin","analyst","viewer"}
    assert len(set(original.values()))==3
    assert all(original[role]!=independent[role] for role in original)
    initialize_workspace(a)
    assert read_initial_credentials(a)==original
    assert Database(first).row("SELECT COUNT(*) AS n FROM users")["n"]==3


def test_source_checksums():
    manifest=json.loads((RAW_DIR/"manifest.json").read_text(encoding="utf-8"))
    assert manifest["license"]=="CC BY 4.0"
    for row in manifest["files"]:
        assert hashlib.sha256((RAW_DIR/row["file"]).read_bytes()).hexdigest()==row["sha256"]


def test_source_integrity(environment):
    db=Database(environment[0])
    assert db.row("SELECT COUNT(*) AS n FROM courses WHERE active=1")["n"]==887
    assert db.row("SELECT COUNT(*) AS n FROM price_observations")["n"]>=18119
    assert db.row("SELECT COUNT(*) AS n FROM sqlite_master WHERE type='table'")["n"]>=10
    with db.connect() as conn:
        assert conn.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        assert not conn.execute("PRAGMA foreign_key_check").fetchall()
    assert db.row("SELECT COUNT(*) AS n FROM price_observations WHERE total IS NULL")["n"]>0


def test_bad_row_and_good_row():
    text="id,school,course,direction,course_total_rub,checked,page\na,S,Test,C,10000,2026-12-03,https://example.com/a\nb,S,Test,C,-1,2026-12-03,https://example.com/b"
    rows,errors=parse_csv(text,"catalog")
    assert len(rows)==len(errors)==1
    assert errors[0]["line"]==3


def test_training_reproducibility(environment):
    db=Database(environment[0])
    frame=training_frame(db)
    assert len(frame)>=800
    assert frame.id.is_unique
    assert "total" not in ["school","category","duration_months","document_type","guarantee_type"]
    info=model_info(db)
    assert len(info["scores"])==4
    assert info["run"]["best_name"]==min(info["scores"],key=lambda x:x["cv_mae"])["name"]
    for item in info["scores"]:
        recalc=metrics(item["details"]["actual"],item["details"]["predicted"])
        assert math.isclose(recalc["mae"],item["mae"],rel_tol=1e-8)
        assert math.isclose(recalc["rmse"],item["rmse"],rel_tol=1e-8)
        assert (environment[1]/item["artifact"]).is_file()
    assert min(x["mae"] for x in info["scores"] if x["name"]!="Медиана")<next(x["mae"] for x in info["scores"] if x["name"]=="Медиана")


def test_export_formats(tmp_path):
    headers=["Курс","Цена, ₽","Источник"]
    records=[["Python",10000,"https://kurs-radar.pro/"],["Тест",None,"=1+1"]]
    for suffix in ["xlsx","docx","csv"]:
        path=tmp_path/f"report.{suffix}"
        export_table(path,"Тестовый отчет",headers,records,"Контроль")
        assert path.stat().st_size>30
    book=load_workbook(tmp_path/"report.xlsx")
    assert book["Данные"]["B2"].value==10000
    assert book["Данные"]["C3"].data_type!="f"
    assert Document(tmp_path/"report.docx").tables[0].cell(1,0).text=="Python"
    assert "Курс" in (tmp_path/"report.csv").read_text(encoding="utf-8-sig")

