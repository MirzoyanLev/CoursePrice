"""Сохраненный прогноз должен содержать ту же последовательность дат и оценок."""
from datetime import date, timedelta
import json

from courseprice.db import Database
from courseprice.ml import temporal_forecast


def test_forecast_points_and_saved_result_match(environment):
    db = Database(environment[0])
    uid = db.row('SELECT id FROM users WHERE login=?', ('admin',))['id']
    cid = db.row('SELECT course_id FROM price_observations WHERE total>0 GROUP BY course_id HAVING COUNT(*)>=10 LIMIT 1')['course_id']
    result = temporal_forecast(db, uid, cid, 3)
    first = date.fromisoformat(result['last_date'])
    assert [point['date'] for point in result['points']] == [(first+timedelta(days=i)).isoformat() for i in range(1,4)]
    assert all(0 <= p['lower'] <= p['estimate'] <= p['upper'] for p in result['points'])
    stored = db.row('SELECT result FROM time_forecasts WHERE user_id=? ORDER BY id DESC LIMIT 1', (uid,))
    assert json.loads(stored['result']) == result
