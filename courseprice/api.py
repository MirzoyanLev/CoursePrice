"""Типизированный по смыслу интерфейс HTTP-клиента для оконных форм."""
import requests


class ClientError(Exception):
    pass


class Client:
    def __init__(self, base_url):
        self.base_url = base_url.rstrip("/")
        self.token = ""
        self.user = {}

    def request(self, method, path, *, params=None, payload=None, timeout=30):
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        try:
            # Не передаем запросы локального приложения через прокси ОС.
            with requests.Session() as session:
                session.trust_env = False
                result = session.request(method, self.base_url+path, headers=headers,
                                         params=params, json=payload, timeout=timeout)
            try:
                data = result.json()
            except ValueError:
                raise ClientError(f"Сервер вернул ответ {result.status_code}.") from None
            if not result.ok:
                message = data.get("error") if isinstance(data, dict) else None
                raise ClientError(message or f"Ошибка {result.status_code}")
            return data
        except requests.RequestException as exc:
            raise ClientError(f"Не удалось связаться с локальным сервером: {exc}") from exc

    def get(self, path, **params):
        return self.request("GET", path, params=params)

    def post(self, path, data, timeout=30):
        return self.request("POST", path, payload=data, timeout=timeout)

    def put(self, path, data):
        return self.request("PUT", path, payload=data)

    def delete(self, path):
        return self.request("DELETE", path)

    def login(self, username, password):
        result = self.post("/login", {"login": username, "password": password})
        self.token, self.user = result["token"], result["user"]
        return self.user

    def logout(self):
        try:
            self.post("/logout", {})
        finally:
            self.token, self.user = "", {}

    @property
    def can_edit(self):
        return self.user.get("role") in ("admin", "analyst")

