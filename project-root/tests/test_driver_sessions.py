import json

import pytest
from fastapi.testclient import TestClient

from app.api.routes import driver_endpoints
from app.bloom import UsernameBloomFilter
from app.main import app

client = TestClient(app)


@pytest.fixture
def temporary_account_files(tmp_path, monkeypatch):
    driver_file = tmp_path / "drivers.json"
    driver_file.write_text("[]", encoding="utf-8")
    monkeypatch.setattr(driver_endpoints.driver.repo, "file_path", driver_file)
    monkeypatch.setattr(
        driver_endpoints.driver,
        "bloom_filter",
        UsernameBloomFilter(1000, 0.01),
    )
    driver_endpoints.driver._sessions.clear()
    return driver_file


def register_driver(username: str):
    payload = {
        "firstName": "Alex",
        "lastName": "Rivera",
        "Address": "804 Academy Way, Kelowna, BC",
        "emailAddress": f"{username}@example.com",
        "phoneNumber": "250 555 4567",
        "username": username,
        "password": "alexDriver1",
    }
    response = client.post("/driver/sign-up", json=payload)
    assert response.status_code == 201
    login = client.post(
        "/driver/login",
        json={"username": username, "password": payload["password"]},
    )
    assert login.status_code == 200
    return payload, login.json()


def test_invalid_driver_password_is_rejected(temporary_account_files):
    payload, _ = register_driver("johnySilverhand")

    response = client.post(
        "/driver/login",
        json={"username": payload["username"], "password": "wrong-password"},
    )

    assert response.status_code == 401


def test_driver_profile_requires_valid_session_and_hides_password(temporary_account_files):
    _, session = register_driver("profile_driver")

    assert client.get("/driver/me").status_code == 401
    response = client.get(
        "/driver/me",
        headers={"Authorization": f"Bearer {session['accessToken']}"},
    )

    assert response.status_code == 200
    profile = response.json()
    assert profile["dId"] == session["dId"]
    assert "password" not in profile
    assert "passwordHash" not in profile


def test_driver_no_credentials_rejected(temporary_account_files):
    driver_1_updated = {
        "firstName": "Alex",
        "lastName": "Rivera",
        "Address": "804 Academy Way, Kelowna, BC",
        "emailAddress": "hey@example.com",
        "phoneNumber": "250 555 4567",
        "username": "first_driver_updated",
        "password": "alexDriver1",
        "active": True,
    }
    response = client.put(
        "/driver/me",
        json=driver_1_updated,
    )
    assert response.status_code == 401


def test_logout_revokes_driver_session(temporary_account_files):
    _, session = register_driver("logout_driver")
    headers = {"Authorization": f"Bearer {session['accessToken']}"}

    response = client.post("/driver/logout", headers=headers)
    assert response.status_code == 204
    assert client.get("/driver/me", headers=headers).status_code == 401


def test_driver_password_hash_is_persisted(temporary_account_files):
    driver_file = temporary_account_files
    payload = {
        "firstName": "Alex",
        "lastName": "Rivera",
        "Address": "804 Academy Way, Kelowna, BC",
        "emailAddress": "hey@example.com",
        "phoneNumber": "250 555 4567",
        "username": "first_driver",
        "password": "passwordHash1",
    }

    response = client.post("/driver/sign-up", json=payload)

    assert response.status_code == 201
    stored_driver = json.loads(driver_file.read_text(encoding="utf-8"))[0]
    assert stored_driver["password"].startswith("pbkdf2_sha256$")
    assert stored_driver["password"] != payload["password"]


def test_expired_driver_session_is_rejected(temporary_account_files):
    _, session = register_driver("expired_driver")
    token = session["accessToken"]
    token_key = driver_endpoints.driver._token_key(token)
    driver_endpoints.driver._sessions[token_key]["expiresAt"] = 0

    response = client.get(
        "/driver/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


def test_deactivation_requires_authenticated_driver(temporary_account_files):
    response = client.post("/driver/deactivate")

    assert response.status_code == 401


def test_deactivation(temporary_account_files):
    driver_file = temporary_account_files
    _, session = register_driver("deactivate_driver")

    response = client.post(
        "/driver/deactivate",
        headers={"Authorization": f"Bearer {session['accessToken']}"},
    )

    assert response.status_code == 204
    drivers = json.loads(driver_file.read_text(encoding="utf-8"))
    driver_record = next(item for item in drivers if item["dId"] == session["dId"])

    assert driver_record["active"] is False