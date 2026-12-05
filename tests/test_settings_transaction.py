"""Недопустимая настройка отменяет пакет изменений целиком."""
def test_invalid_setting_rolls_back_valid_setting(server, viewer):
    previous = server.get('/settings', headers=viewer).json
    response = server.put('/settings',headers=viewer,json={'theme':'dark','unknown':'invalid'})
    assert response.status_code == 400
    assert server.get('/settings',headers=viewer).json == previous
