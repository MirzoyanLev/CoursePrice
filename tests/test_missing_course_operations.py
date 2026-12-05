"""Операции с отсутствующими курсами не должны возвращать успех."""
def test_archive_unknown_course(server, analyst):
    response = server.delete('/courses/999999999', headers=analyst)
    assert response.status_code == 404


def test_comparison_rejects_nonexistent_course(server, viewer):
    response = server.post('/comparisons', headers=viewer, json={'title':'Проверка', 'ids':[1,999999999]})
    assert response.status_code == 400
