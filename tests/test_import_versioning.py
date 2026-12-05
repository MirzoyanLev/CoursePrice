"""Сохранение актуальной карточки при загрузке более раннего каталога."""
from courseprice.db import Database
from courseprice.ingest import apply_rows, parse_csv


def test_older_catalog_updates_history_not_latest_card(environment):
    db = Database(environment[0])
    header = 'id,school,course,direction,course_total_rub,checked,page\n'
    latest = header + 'version-test,S,Новый заголовок,D,20000,2026-12-03,https://example.org/a'
    earlier = header + 'version-test,S,Старый заголовок,D,15000,2026-11-03,https://example.org/a'
    for content in [latest, earlier, earlier]:
        rows, errors = parse_csv(content,'catalog')
        assert not errors
        apply_rows(db, rows, errors, 'catalog', 'fixture.csv')
    course = db.row('SELECT id,title,total FROM course_view WHERE external_id=?', ('version-test',))
    assert course['title'] == 'Новый заголовок' and course['total'] == 20000
    history = db.rows('SELECT total FROM price_observations WHERE course_id=? ORDER BY observed_on',(course['id'],))
    assert [row['total'] for row in history] == [15000,20000]
