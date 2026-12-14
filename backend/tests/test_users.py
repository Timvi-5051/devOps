import os

# Настройки-заглушки для импорта приложения.
# Реального подключения к PostgreSQL не будет.
os.environ.setdefault("DB_ADDR", "localhost")
os.environ.setdefault("DB_USER", "test")
os.environ.setdefault("DB_PASSWORD", "test")
os.environ.setdefault("DB_PORT", "5432")
os.environ.setdefault("DB_NAME", "test")

import pytest
from fastapi.testclient import TestClient

from user_backend.__main__ import app
import user_backend.routers.user as user_router
from user_backend.models.user import User


client = TestClient(app)

USER_URL = "/api/v1/users/"


# Моковые пользователи
users = [
    {
        "id": 1,
        "name": "Ivan Ivanov",
        "age": 30,
        "male": True,
    },
    {
        "id": 2,
        "name": "Petr Petrov",
        "age": 28,
        "male": True,
    },
]


# ---------- Мок базы данных ----------

class FakeResult:
    def __init__(self, result):
        self.result = result

    def first(self):
        return self.result[0] if self.result else None

    def all(self):
        return self.result


class FakeSession:
    def __init__(self, storage, counter):
        self.storage = storage
        self.counter = counter
        self.pending = []

    def scalars(self, query):
        where = query.whereclause

        if where is None:
            return FakeResult(self.storage)

        user_id = where.right.value

        result = [
            user for user in self.storage
            if user.id == user_id
        ]

        return FakeResult(result)

    def add(self, user):
        self.pending.append(user)

    def flush(self):
        for user in self.pending:
            if user.id is None:
                user.id = self.counter["id"]
                self.counter["id"] += 1
                self.storage.append(user)

        self.pending.clear()

    def commit(self):
        pass

    def delete(self, user):
        if user in self.storage:
            self.storage.remove(user)


class FakeDatabase:
    def __init__(self, storage, counter):
        self.session = FakeSession(storage, counter)

    def __enter__(self):
        return self.session

    def __exit__(self, exc_type, exc_val, exc_tb):
        return False


@pytest.fixture(autouse=True)
def mock_database(monkeypatch):
    """Подменяет БД мок-хранилищем перед каждым тестом."""

    storage = [
        User(**user_data)
        for user_data in users
    ]

    counter = {"id": 3}

    monkeypatch.setattr(
        user_router,
        "Database",
        lambda: FakeDatabase(storage, counter)
    )


@pytest.fixture
def temp_user():
    """Временный пользователь: создаётся перед тестом."""

    data = {
        "name": "Temp User",
        "age": 25,
        "male": True,
    }

    response = client.post(USER_URL, json=data)

    assert response.status_code == 201

    user_id = response.json()

    yield {
        "id": user_id,
        **data,
    }

    client.delete(
        "/api/v1/users",
        params={"user_id": user_id},
    )


# ---------- GET ----------

def test_get_existed_user():
    """Получение существующего пользователя."""

    response = client.get(
        "/api/v1/users/1"
    )

    assert response.status_code == 200
    assert response.json() == users[0]


def test_get_unexisted_user():
    """Получение несуществующего пользователя."""

    response = client.get(
        "/api/v1/users/999999"
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "User not found"
    }


def test_get_all_users():
    """Получение списка всех пользователей."""

    response = client.get(USER_URL)

    assert response.status_code == 200
    assert response.json() == users


def test_get_created_user(temp_user):
    """Получение временно созданного пользователя."""

    response = client.get(
        f"/api/v1/users/{temp_user['id']}"
    )

    assert response.status_code == 200
    assert response.json() == temp_user


# ---------- POST ----------

def test_create_user():
    """Создание нового пользователя."""

    new_user = {
        "name": "Sidor Sidorov",
        "age": 35,
        "male": True,
    }

    response = client.post(
        USER_URL,
        json=new_user,
    )

    assert response.status_code == 201

    user_id = response.json()
    assert isinstance(user_id, int)

    response = client.get(
        f"/api/v1/users/{user_id}"
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": user_id,
        **new_user,
    }


def test_create_user_without_male():
    """Создание пользователя без указания male."""

    new_user = {
        "name": "Alex Smith",
        "age": 22,
    }

    response = client.post(
        USER_URL,
        json=new_user,
    )

    assert response.status_code == 201

    user_id = response.json()

    response = client.get(
        f"/api/v1/users/{user_id}"
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": user_id,
        "name": "Alex Smith",
        "age": 22,
        "male": True,
    }


# ---------- PUT ----------

def test_update_user_name(temp_user):
    """Изменение имени пользователя."""

    response = client.put(
        f"/api/v1/users/{temp_user['id']}",
        json={"name": "New Name"},
    )

    assert response.status_code == 204

    response = client.get(
        f"/api/v1/users/{temp_user['id']}"
    )

    assert response.json()["name"] == "New Name"


def test_update_user_age(temp_user):
    """Изменение возраста пользователя."""

    response = client.put(
        f"/api/v1/users/{temp_user['id']}",
        json={"age": 40},
    )

    assert response.status_code == 204

    response = client.get(
        f"/api/v1/users/{temp_user['id']}"
    )

    assert response.json()["age"] == 40


def test_update_user_male(temp_user):
    """Изменение пола пользователя."""

    response = client.put(
        f"/api/v1/users/{temp_user['id']}",
        json={"male": False},
    )

    assert response.status_code == 204

    response = client.get(
        f"/api/v1/users/{temp_user['id']}"
    )

    assert response.json()["male"] is False


def test_update_unexisted_user():
    """Изменение несуществующего пользователя."""

    response = client.put(
        "/api/v1/users/999999",
        json={"name": "New Name"},
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "User not found"
    }


# ---------- DELETE ----------

def test_delete_user(temp_user):
    """Удаление пользователя."""

    response = client.delete(
        "/api/v1/users",
        params={"user_id": temp_user["id"]},
    )

    assert response.status_code == 204

    response = client.get(
        f"/api/v1/users/{temp_user['id']}"
    )

    assert response.status_code == 404


def test_delete_unexisted_user():
    """Удаление несуществующего пользователя."""

    response = client.delete(
        "/api/v1/users",
        params={"user_id": 999999},
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "User not found"
    }
