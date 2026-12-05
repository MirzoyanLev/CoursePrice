"""Сохраненные подборки курсов разделены по учетным записям."""
def test_comparison_list_is_personal(server, viewer, analyst):
    response = server.post('/comparisons',headers=viewer,json={'title':'Личная подборка','ids':[1,2]})
    assert response.status_code == 200
    assert any(row['title']=='Личная подборка' for row in server.get('/comparisons',headers=viewer).json)
    assert not any(row['title']=='Личная подборка' for row in server.get('/comparisons',headers=analyst).json)
