import pytest
from fastapi.testclient import TestClient

from user_backend.__main__ import app

client = TestClient(app)

USER_URL = "/api/v1/users/"


@pytest.fixture
def temp_user():
    """Временный пользователь: создаётся перед тестом,
    удаляется после теста.
    """
    data = {
        "name": "Temp User",
        "age": 25,
        "male": True
    }

    response = client.post(USER_URL, json=data)
    assert response.status_code == 201

    user_id = response.json()

    yield {"id": user_id, **data}

    client.delete(
        "/api/v1/users",
        params={"user_id": user_id}
    )


def test_get_existed_user(temp_user):
    """Получение существующего пользователя."""
    response = client.get(
        f"/api/v1/users/{temp_user['id']}"
    )

    assert response.status_code == 200
    assert response.json() == temp_user


def test_get_unexisted_user():
    """Получение несуществующего пользователя."""
    response = client.get("/api/v1/users/999999")

    assert response.status_code == 404
    assert response.json() == {
        "detail": "User not found"
    }


def test_get_all_users(temp_user):
    """Получение списка всех пользователей."""
    response = client.get(USER_URL)

    assert response.status_code == 200
    assert isinstance(response.json(), list)

    assert temp_user in response.json()


def test_create_user():
    """Создание нового пользователя."""
    new_user = {
        "name": "Ivan Ivanov",
        "age": 30,
        "male": True
    }

    user_id = None

    try:
        response = client.post(USER_URL, json=new_user)

        assert response.status_code == 201

        user_id = response.json()
        assert isinstance(user_id, int)

        # Проверяем, что пользователь действительно создан
        response = client.get(
            f"/api/v1/users/{user_id}"
        )

        assert response.status_code == 200
        assert response.json() == {
            "id": user_id,
            **new_user
        }

    finally:
        if user_id is not None:
            client.delete(
                "/api/v1/users",
                params={"user_id": user_id}
            )


def test_create_user_without_male():
    """Создание пользователя без указания male.
    По умолчанию male=True.
    """
    new_user = {
        "name": "Petr Petrov",
        "age": 28
    }

    user_id = None

    try:
        response = client.post(USER_URL, json=new_user)

        assert response.status_code == 201
        user_id = response.json()

        response = client.get(
            f"/api/v1/users/{user_id}"
        )

        assert response.status_code == 200
        assert response.json() == {
            "id": user_id,
            "name": "Petr Petrov",
            "age": 28,
            "male": True
        }

    finally:
        if user_id is not None:
            client.delete(
                "/api/v1/users",
                params={"user_id": user_id}
            )


def test_update_user_name(temp_user):
    """Изменение имени пользователя."""
    payload = {
        "name": "New Name"
    }

    response = client.put(
        f"/api/v1/users/{temp_user['id']}",
        json=payload
    )

    assert response.status_code == 204

    response = client.get(
        f"/api/v1/users/{temp_user['id']}"
    )

    assert response.status_code == 200
    assert response.json()["name"] == "New Name"


def test_update_user_age(temp_user):
    """Изменение возраста пользователя."""
    payload = {
        "age": 35
    }

    response = client.put(
        f"/api/v1/users/{temp_user['id']}",
        json=payload
    )

    assert response.status_code == 204

    response = client.get(
        f"/api/v1/users/{temp_user['id']}"
    )

    assert response.json()["age"] == 35


def test_update_user_male(temp_user):
    """Изменение пола пользователя."""
    payload = {
        "male": False
    }

    response = client.put(
        f"/api/v1/users/{temp_user['id']}",
        json=payload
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
        json={"name": "New Name"}
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "User not found"
    }


def test_delete_user(temp_user):
    """Удаление пользователя."""
    response = client.delete(
        "/api/v1/users",
        params={"user_id": temp_user["id"]}
    )

    assert response.status_code == 204

    # После удаления пользователь не находится
    response = client.get(
        f"/api/v1/users/{temp_user['id']}"
    )

    assert response.status_code == 404


def test_delete_unexisted_user():
    """Удаление несуществующего пользователя."""
    response = client.delete(
        "/api/v1/users",
        params={"user_id": 999999}
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "User not found"
    }
