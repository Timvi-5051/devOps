import importlib
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


# Добавляем backend/src в PYTHONPATH
PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_PATH = PROJECT_ROOT / "src"

sys.path.insert(0, str(SRC_PATH))

# Переменные окружения нужны до импорта приложения
os.environ.setdefault("DB_ADDR", "localhost")
os.environ.setdefault("DB_USER", "test")
os.environ.setdefault("DB_PASSWORD", "test")
os.environ.setdefault("DB_NAME", "test")


from user_backend.models.user import User
from user_backend.__main__ import app


# Импортируем именно модуль роутера, а не объект APIRouter
user_module = importlib.import_module("user_backend.routers.user")


class FakeResult:
    def __init__(self, users):
        self.users = users

    def first(self):
        return self.users[0] if self.users else None

    def all(self):
        return self.users


class FakeSession:
    def __init__(self, storage):
        self.storage = storage
        self.next_id = max(
            (user.id for user in storage),
            default=0,
        ) + 1

    def scalars(self, query):
        users = list(self.storage)

        whereclause = getattr(query, "whereclause", None)

        if whereclause is not None:
            field = whereclause.left.key
            value = whereclause.right.value

            users = [
                user
                for user in users
                if getattr(user, field) == value
            ]

        return FakeResult(users)

    def add(self, user):
        if user.id is None:
            user.id = self.next_id
            self.next_id += 1

        self.storage.append(user)

    def flush(self):
        pass

    def refresh(self, user):
        pass

    def commit(self):
        pass

    def rollback(self):
        pass

    def delete(self, user):
        if user in self.storage:
            self.storage.remove(user)

    def close(self):
        pass


class FakeDatabase:
    def __init__(self, storage):
        self.session = FakeSession(storage)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.session.close()
        return False

    def __getattr__(self, name):
        return getattr(self.session, name)


@pytest.fixture
def api(monkeypatch):
    storage = [
        User(
            id=1,
            name="Alice",
            age=25,
            male=False,
        ),
        User(
            id=2,
            name="Bob",
            age=30,
            male=True,
        ),
    ]

    monkeypatch.setattr(
        user_module,
        "Database",
        lambda: FakeDatabase(storage),
    )

    with TestClient(app) as client:
        yield client, storage


def test_get_user(api):
    client, _ = api

    response = client.get("/api/v1/users/1")

    assert response.status_code == 200
    assert response.json() == {
        "id": 1,
        "name": "Alice",
        "age": 25,
        "male": False,
    }


def test_get_nonexistent_user(api):
    client, _ = api

    response = client.get("/api/v1/users/999")

    assert response.status_code == 404
    assert response.json() == {
        "detail": "User not found"
    }


def test_get_users(api):
    client, _ = api

    response = client.get("/api/v1/users/")

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_create_user(api):
    client, storage = api

    response = client.post(
        "/api/v1/users/",
        json={
            "name": "Charlie",
            "age": 22,
            "male": True,
        },
    )

    assert response.status_code == 201
    assert isinstance(response.json(), int)

    created_user = next(
        user for user in storage
        if user.name == "Charlie"
    )

    assert created_user.age == 22
    assert created_user.male is True


def test_create_user_without_male(api):
    client, storage = api

    response = client.post(
        "/api/v1/users/",
        json={
            "name": "Diana",
            "age": 21,
        },
    )

    assert response.status_code == 201

    created_user = next(
        user for user in storage
        if user.name == "Diana"
    )

    assert created_user.male is True


def test_create_user_invalid_data(api):
    client, _ = api

    response = client.post(
        "/api/v1/users/",
        json={
            "name": "Charlie",
            "age": "not-a-number",
        },
    )

    assert response.status_code == 422


def test_update_user_name(api):
    client, storage = api

    response = client.put(
        "/api/v1/users/1",
        json={"name": "Updated Alice"},
    )

    assert response.status_code == 204

    user = next(user for user in storage if user.id == 1)
    assert user.name == "Updated Alice"


def test_update_user_age(api):
    client, storage = api

    response = client.put(
        "/api/v1/users/1",
        json={"age": 35},
    )

    assert response.status_code == 204

    user = next(user for user in storage if user.id == 1)
    assert user.age == 35


def test_update_user_male(api):
    client, storage = api

    response = client.put(
        "/api/v1/users/1",
        json={"male": True},
    )

    assert response.status_code == 204

    user = next(user for user in storage if user.id == 1)
    assert user.male is True


def test_update_nonexistent_user(api):
    client, _ = api

    response = client.put(
        "/api/v1/users/999",
        json={"name": "Nobody"},
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "User not found"
    }


def test_delete_user(api):
    client, storage = api

    response = client.delete(
        "/api/v1/users/",
        params={"user_id": 1},
    )

    assert response.status_code == 204
    assert all(user.id != 1 for user in storage)


def test_delete_nonexistent_user(api):
    client, _ = api

    response = client.delete(
        "/api/v1/users/",
        params={"user_id": 999},
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "User not found"
    }