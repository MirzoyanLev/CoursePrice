"""Оценка стоимости по характеристикам и краткосрочный прогноз по истории."""
from datetime import date, timedelta
import hashlib
import json
import threading
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import KFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .db import now

FEATURES = ["school", "category", "duration_months", "document_type", "guarantee_type"]
MODEL_NAMES = ("Медиана", "Линейная регрессия", "Случайный лес", "Градиентный бустинг")
TRAIN_LOCK = threading.Lock()


def document_type(value):
    s = str(value or "").lower()
    if "бакалавр" in s:
        return "Бакалавриат"
    if "магистр" in s:
        return "Магистратура"
    if "спо" in s:
        return "СПО"
    if "переподготов" in s:
        return "Переподготовка"
    if "квалификац" in s:
        return "Повышение квалификации"
    if "сертификат" in s:
        return "Сертификат"
    if "диплом" in s:
        return "Другой диплом"
    return "Не указан"


def guarantee_type(value):
    s = str(value or "").strip().lower()
    if s.startswith("нет"):
        return "Нет"
    if s and s != "nan":
        return "Заявлена"
    return "Не указана"


def training_frame(db):
    rows = db.rows("""SELECT id,external_id,title,school,category,duration_months,document,
                          guarantee,total FROM course_view WHERE active=1 AND total>0 ORDER BY id""")
    frame = pd.DataFrame(rows)
    if len(frame) < 30:
        raise ValueError("Для обучения нужны минимум 30 разных курсов с полной ценой.")
    frame["document_type"] = frame["document"].map(document_type)
    frame["guarantee_type"] = frame["guarantee"].map(guarantee_type)
    frame["duration_months"] = pd.to_numeric(frame["duration_months"], errors="coerce")
    return frame


def processor():
    # Рассрочка, скидка и цена за час исключены: они вычисляются с участием
    # целевой стоимости и дали бы утечку ответа в признаки.
    numeric = Pipeline([("fill", SimpleImputer(strategy="median", add_indicator=True)),
                        ("scale", StandardScaler())])
    categorical = Pipeline([("fill", SimpleImputer(strategy="most_frequent")),
                            ("encode", OneHotEncoder(handle_unknown="ignore",
                                                     sparse_output=False))])
    return ColumnTransformer([
        ("duration", numeric, ["duration_months"]),
        ("catalogue", categorical, ["school", "category", "document_type", "guarantee_type"]),
    ])


def model_factory(seed):
    raw = [
        DummyRegressor(strategy="median"),
        Ridge(alpha=4.0),
        RandomForestRegressor(n_estimators=140, min_samples_leaf=3,
                              max_features=0.8, random_state=seed, n_jobs=1),
        GradientBoostingRegressor(n_estimators=180, learning_rate=0.045,
                                  max_depth=3, min_samples_leaf=4, random_state=seed),
    ]
    for name, estimator in zip(MODEL_NAMES, raw):
        pipeline = Pipeline([("prepare", processor()), ("regressor", estimator)])
        # Логарифм смягчает влияние длинных и особенно дорогих программ.
        yield name, TransformedTargetRegressor(regressor=pipeline, func=np.log1p,
                                               inverse_func=np.expm1, check_inverse=False)


def metrics(y, predicted):
    return {
        "mae": float(mean_absolute_error(y, predicted)),
        "rmse": float(np.sqrt(mean_squared_error(y, predicted))),
        "r2": float(r2_score(y, predicted)),
    }


def train_models(db, directory, user_id=None, seed=42):
    if not TRAIN_LOCK.acquire(blocking=False):
        raise ValueError("Обучение уже выполняется.")
    try:
        return _train_models(db, directory, user_id, seed)
    finally:
        TRAIN_LOCK.release()


def _train_models(db, directory, user_id, seed):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    frame = training_frame(db)
    fingerprint = hashlib.sha256(frame.to_csv(index=False).encode("utf-8")).hexdigest()
    x = frame[FEATURES]
    y = frame["total"].astype(float)
    dev, test = train_test_split(np.arange(len(frame)), test_size=0.20,
                                 random_state=seed)
    # Общая отложенная выборка используется только для оценки. Выбор лучшей
    # модели производится по пяти блокам кросс-валидации на обучающей части.
    folds = KFold(n_splits=5, shuffle=True, random_state=seed)
    items = []
    for index, (name, model) in enumerate(model_factory(seed), 1):
        scores = cross_val_score(model, x.iloc[dev], y.iloc[dev], cv=folds,
                                 scoring="neg_mean_absolute_error", n_jobs=1)
        model.fit(x.iloc[dev], y.iloc[dev])
        predicted = np.maximum(0, model.predict(x.iloc[test]))
        error = np.abs(y.iloc[test].to_numpy() - predicted)
        details = {
            "actual": y.iloc[test].tolist(),
            "predicted": predicted.tolist(),
            "titles": frame.iloc[test]["title"].tolist(),
            "course_ids": frame.iloc[test]["id"].tolist(),
            "residual_p90": float(np.quantile(error, 0.9)),
            "cv_folds": (-scores).tolist(),
            "duration_missing": int(frame["duration_months"].isna().sum()),
        }
        items.append({"name": name, "model": model, "index": index,
                      "cv_mae": float(-scores.mean()), "details": details,
                      **metrics(y.iloc[test], predicted)})
    best = min(items, key=lambda x: x["cv_mae"])["name"]
    with db.connect() as conn:
        cursor = conn.execute("""INSERT INTO model_runs(created_at,user_id,sample_count,
            train_count,test_count,seed,best_name,dataset_hash) VALUES (?,?,?,?,?,?,?,?)""",
            (now(), user_id, len(frame), len(dev), len(test), seed, best, fingerprint))
        run_id = cursor.lastrowid
        for item in items:
            artifact = f"model_{run_id}_{item['index']}.joblib"
            joblib.dump({"model": item["model"], "features": FEATURES,
                         "radius": item["details"]["residual_p90"],
                         "dataset_hash": fingerprint}, directory / artifact, compress=3)
            conn.execute("""INSERT INTO model_scores(run_id,name,cv_mae,mae,rmse,r2,artifact,details)
                         VALUES (?,?,?,?,?,?,?,?)""",
                         (run_id, item["name"], item["cv_mae"], item["mae"], item["rmse"],
                          item["r2"], artifact, json.dumps(item["details"], ensure_ascii=False)))
    db.audit(user_id, "Модели", f"Обучен набор {run_id}; выборка {len(frame)}; лучшая {best}")
    return model_info(db, run_id)


def model_info(db, run_id=None):
    if run_id is None:
        run = db.row("SELECT * FROM model_runs ORDER BY id DESC LIMIT 1")
    else:
        run = db.row("SELECT * FROM model_runs WHERE id=?", (run_id,))
    if not run:
        return {"run": None, "scores": []}
    scores = db.rows("""SELECT name,cv_mae,mae,rmse,r2,artifact,details FROM model_scores
                        WHERE run_id=? ORDER BY cv_mae""", (run["id"],))
    for score in scores:
        score["details"] = json.loads(score["details"])
    return {"run": run, "scores": scores}


def predict(db, directory, user_id, values, model_name=None, run_id=None):
    info = model_info(db, run_id)
    if not info["run"]:
        raise ValueError("Сначала обучите модели.")
    run = info["run"]
    name = model_name or run["best_name"]
    score = next((x for x in info["scores"] if x["name"] == name), None)
    if not score:
        raise ValueError("Модель не найдена.")
    features = {key: values.get(key) for key in FEATURES}
    if not features["school"] or not features["category"]:
        raise ValueError("Выберите школу и направление.")
    if features["duration_months"] is not None:
        features["duration_months"] = float(features["duration_months"])
        if not 0 < features["duration_months"] <= 120:
            raise ValueError("Продолжительность должна быть от 0 до 120 месяцев.")
    else:
        features["duration_months"] = np.nan
    features["document_type"] = features["document_type"] or "Не указан"
    features["guarantee_type"] = features["guarantee_type"] or "Не указана"
    # joblib загружается исключительно из каталога, созданного и управляемого программой.
    artifact = Path(directory) / Path(score["artifact"]).name
    if not artifact.is_file():
        raise ValueError("Файл модели отсутствует. Повторите обучение.")
    bundle = joblib.load(artifact)
    if bundle.get("dataset_hash") != run["dataset_hash"] or bundle.get("features") != FEATURES:
        raise ValueError("Файл модели не соответствует выбранному набору обучения.")
    estimate = max(0.0, float(bundle["model"].predict(pd.DataFrame([features]))[0]))
    radius = bundle["radius"]
    lower, upper = max(0.0, estimate-radius), estimate+radius
    serial = {key: (None if pd.isna(value) else value) for key, value in features.items()}
    prediction_id = db.execute("""INSERT INTO predictions(user_id,run_id,model_name,created_at,
        features,estimate,lower_bound,upper_bound) VALUES (?,?,?,?,?,?,?,?)""",
        (user_id, run["id"], name, now(), json.dumps(serial, ensure_ascii=False),
         estimate, lower, upper))
    peer_rows = db.rows("""SELECT title,school,total,duration_months FROM course_view
        WHERE active=1 AND category=? AND total>0 ORDER BY ABS(total-?) LIMIT 6""",
        (features["category"], estimate))
    known = db.row("SELECT COUNT(*) AS n FROM course_view WHERE active=1 AND school=? AND category=?",
                   (features["school"],features["category"]))["n"] > 0
    return {"id": prediction_id, "estimate": estimate, "lower": lower, "upper": upper,
            "model": name, "run_id": run["id"], "test_mae": score["mae"], "peers": peer_rows,
            "known_combination": known}


def _history_values(db, course_id):
    rows = db.rows("""SELECT observed_on,total FROM price_observations
                     WHERE course_id=? AND total>0 ORDER BY observed_on""", (course_id,))
    if len(rows) < 7:
        raise ValueError("Нужно минимум 7 наблюдений с полной стоимостью.")
    dates = [date.fromisoformat(x["observed_on"]) for x in rows]
    days = np.array([(x-dates[0]).days for x in dates], dtype=float)
    values = np.array([x["total"] for x in rows], dtype=float)
    return dates, days, values


def _extrapolate(method, days, values, targets):
    if method == "Последняя цена":
        return np.full(len(targets), values[-1])
    if method == "Медиана 7 наблюдений":
        return np.full(len(targets), np.median(values[-7:]))
    slope, intercept = np.polyfit(days[-14:], values[-14:], 1)
    # Ограничиваем наклон моделью на коротком горизонте наблюдений.
    return np.maximum(0.0, slope * np.asarray(targets) + intercept)


def temporal_forecast(db, user_id, course_id, horizon):
    if isinstance(horizon, bool):
        raise ValueError("Горизонт должен быть целым числом дней.")
    value = float(horizon)
    if not np.isfinite(value) or not value.is_integer():
        raise ValueError("Горизонт должен быть целым числом дней.")
    horizon = int(value)
    if not 1 <= horizon <= 14:
        raise ValueError("Допустимый горизонт: 1–14 дней.")
    dates, days, values = _history_values(db, course_id)
    methods = ["Последняя цена", "Медиана 7 наблюдений", "Линейный тренд"]
    evaluations = {}
    windows = [(i, np.where((days-days[i-1]>0)&(days-days[i-1]<=horizon))[0])
               for i in range(5, len(days))]
    windows = [(i, indexes) for i, indexes in windows if len(indexes)]
    # Пошаговая проверка без доступа к будущему: в каждом срезе используются
    # только наблюдения до контрольной даты.
    for method in methods:
        errors = []
        for i, indexes in windows:
            forecast = _extrapolate(method, days[:i], values[:i], days[indexes])
            errors.extend(np.abs(values[indexes]-forecast))
        if not errors:
            raise ValueError("Недостаточно наблюдений в заданном горизонте для проверки.")
        evaluations[method] = {"mae": float(np.mean(errors)), "n":len(errors),
                               "radius": float(np.quantile(errors, 0.9))}
    best = min(methods, key=lambda name: evaluations[name]["mae"])
    targets = days[-1] + np.arange(1, horizon + 1)
    estimates = _extrapolate(best, days, values, targets)
    radius = evaluations[best]["radius"]
    result = {
        "method": best, "history_count": len(values),
        "unique_prices": len(set(values.tolist())),
        "last_date": dates[-1].isoformat(), "last_price": float(values[-1]),
        "validation_points": len(windows), "backtest": evaluations,
        "points": [{"date": (dates[-1]+timedelta(days=i)).isoformat(),
                    "estimate": float(p), "lower": float(max(0, p-radius)),
                    "upper": float(p+radius)} for i, p in enumerate(estimates, 1)],
    }
    db.execute("""INSERT INTO time_forecasts(user_id,course_id,created_at,horizon,method,result)
        VALUES (?,?,?,?,?,?)""", (user_id, course_id, now(), horizon, best,
                                  json.dumps(result, ensure_ascii=False)))
    return result

