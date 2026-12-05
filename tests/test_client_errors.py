"""Клиент показывает понятное сообщение при нестандартном ответе."""
from unittest.mock import Mock, patch
import pytest
from courseprice.api import Client, ClientError


@pytest.mark.parametrize('payload', [[], None, 'error', {}])
def test_non_object_error_response(payload):
    response = Mock(ok=False, status_code=503)
    response.json.return_value = payload
    with patch('courseprice.api.requests.Session') as factory:
        factory.return_value.__enter__.return_value.request.return_value = response
        with pytest.raises(ClientError, match='503'):
            Client('http://127.0.0.1:8000').get('/health')
