"""Отчет принадлежит учетной записи, создавшей его."""
def test_report_log_is_personal(server, viewer, admin):
    server.post('/report-log',headers=viewer,json={'file_name':'viewer-only-report.xlsx','type':'Тест'})
    own = server.get('/report-log',headers=viewer).json
    other = server.get('/report-log',headers=admin).json
    assert any(row['file_name']=='viewer-only-report.xlsx' for row in own)
    assert not any(row['file_name']=='viewer-only-report.xlsx' for row in other)
