"""Подсчет логических строк и сводка фактических результатов для проверки."""
import io
import json
import sys
import tokenize
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from courseprice.config import DEMO_DB,RAW_DIR
from courseprice.db import Database
from courseprice.ml import model_info
from courseprice.reports import export_table


def logical_lines(path):
    tokens=tokenize.generate_tokens(io.StringIO(path.read_text(encoding="utf-8")).readline)
    count=0
    pending=[]
    ignored={tokenize.COMMENT,tokenize.NL,tokenize.INDENT,tokenize.DEDENT,tokenize.ENDMARKER}
    for token in tokens:
        if token.type in ignored:
            continue
        if token.type==tokenize.NEWLINE:
            if pending and not (len(pending)==1 and pending[0].type==tokenize.STRING):
                count+=1
            pending=[]
        else:
            pending.append(token)
    return count


def main():
    paths=sorted((ROOT/"courseprice").rglob("*.py"))+[ROOT/"main.py"]
    lines={str(p.relative_to(ROOT)):logical_lines(p) for p in paths}
    db=Database(DEMO_DB)
    counts={
        "active_courses": db.row("SELECT COUNT(*) AS n FROM courses WHERE active=1")["n"],
        "all_courses": db.row("SELECT COUNT(*) AS n FROM courses")["n"],
        "full_prices": db.row("SELECT COUNT(*) AS n FROM course_view WHERE active=1 AND total>0")["n"],
        "schools":db.row("SELECT COUNT(DISTINCT school_id) AS n FROM courses WHERE active=1")["n"],
        "categories":db.row("SELECT COUNT(DISTINCT category_id) AS n FROM courses WHERE active=1")["n"],
        "observations":db.row("SELECT COUNT(*) AS n FROM price_observations")["n"],
        "date_range":db.row("SELECT MIN(observed_on) AS first,MAX(observed_on) AS last FROM price_observations"),
        "tables":db.rows("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"),
    }
    data=model_info(db)
    scores=[{k:v for k,v in x.items() if k!="details"} for x in data["scores"]]
    audit={"logical_lines_total":sum(lines.values()),"logical_lines_by_file":lines,
           "database":counts,"model_run":data["run"],"scores":scores}
    (ROOT/"docs"/"project_audit.json").write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding="utf-8")
    samples=ROOT/"docs"/"examples"
    samples.mkdir(exist_ok=True)
    export_table(samples/"Model_metrics.docx","Результаты оценки регрессии",
                 ["Модель","MAE CV, ₽","MAE, ₽","RMSE, ₽","R²"],
                 [[x["name"],x["cv_mae"],x["mae"],x["rmse"],x["r2"]] for x in scores],
                 "Тестовая часть — 20% уникальных курсов с полной стоимостью.")
    rows=db.rows("SELECT title,school,total,duration,observed_on,page FROM course_view WHERE active=1 AND category=?",
                 ("Python-разработка",))
    export_table(samples/"Python_courses.xlsx","Каталог курсов Python",
                 ["Курс","Школа","Цена, ₽","Срок","Дата","Источник"],
                 [[r[k] for k in ("title","school","total","duration","observed_on","page")] for r in rows],
                 "Реальные предложения, исходный выпуск Kurs-Radar.")
    print(json.dumps(audit,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
