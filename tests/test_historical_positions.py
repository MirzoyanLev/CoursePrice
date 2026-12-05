"""Исторический курс не должен случайно попасть в активный каталог."""
from courseprice.db import Database
from courseprice.ingest import apply_rows, parse_csv


def test_unknown_history_course_is_inactive(environment):
    db = Database(environment[0])
    content = 'date,id,school,course,course_total_rub,page\n2026-11-01,history-only-test,S,C,10000,https://example.org/c'
    rows, errors = parse_csv(content, 'history')
    assert not errors
    apply_rows(db, rows, errors, 'history', 'history.csv')
    card = db.row('SELECT active,category,total FROM course_view WHERE external_id=?', ('history-only-test',))
    assert card == {'active':0, 'category':'Исторические позиции', 'total':10000}
