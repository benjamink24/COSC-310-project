import json

import pytest
from fastapi.testclient import TestClient

from app.api.routes import driver_endpoints
from app.bloom import UsernameBloomFilter
from app.main import app
from app.services.driver_service import driverService

client = TestClient(app)


def build_seed() -> list[dict]:
    return [
        {
            "firstName": "Alex",
            "lastName": "Rivera",
            "Address": "804 Academy Way, Kelowna, BC",
            "emailAddress": "alexrivera@gmail.com",
            "phoneNumber": "250 555 4567",
            "deliveryHistory": [],
            "active": True,
            "dId": 1,
            "username": "ARivera",
            # driver passwords are stored as pbkdf2 hashes, not plain text
            "password": driverService._hash_password("alexDriver1"),
        }
    ]


def login(username: str = "ARivera", password: str = "alexDriver1") -> dict[str, str]:
    """Log in through the real /driver/login endpoint and return the Authorization header."""
    response = client.post(
        "/driver/login",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['accessToken']}"}


@pytest.fixture(autouse=True)
def temp_data(tmp_path, monkeypatch):
    """Point the app at a fresh temp file and clean service state for every test."""
    seed = build_seed()
    data_file = tmp_path / "data.json"
    data_file.write_text(json.dumps(seed), encoding="utf-8")
    monkeypatch.setattr(driver_endpoints.driver.repo, "file_path", data_file)
    monkeypatch.setattr(
        driver_endpoints.driver,
        "bloom_filter",
        UsernameBloomFilter(1000, 0.01),
    )
    for item in seed:
        driver_endpoints.driver.bloom_filter.add(item["username"])
    driver_endpoints.driver._sessions.clear()
    return data_file


def test_get_valid_driver():
    response = client.get("/driver/me", headers=login())
    assert response.status_code == 200
    assert response.json() == {
        "firstName": "Alex",
        "lastName": "Rivera",
        "Address": "804 Academy Way, Kelowna, BC",
        "emailAddress": "alexrivera@gmail.com",
        "phoneNumber": "250 555 4567",
        "deliveryHistory": [],
        "active": True,
        "dId": 1,
    }


def test_get_invalid_driver(temp_data):
    headers = login()
    temp_data.write_text("[]", encoding="utf-8")  # the account no longer exists
    response = client.get("/driver/me", headers=headers)
    assert response.status_code == 404
    assert response.json()["detail"] == "driver not found"


def test_driver_login_uses_driver_credentials():
    response = client.post(
        "/driver/login",
        json={"username": "ARivera", "password": "alexDriver1"},
    )
    assert response.status_code == 200
    assert response.json()["accessToken"]


def test_driver_login_rejects_invalid_password():
    response = client.post(
        "/driver/login",
        json={"username": "ARivera", "password": "wrong"},
    )
    assert response.status_code == 401


def test_create_and_update_driver():
    new_driver = {
        "firstName": "Alex",
        "lastName": "Rivera",
        "Address": "804 Academy Way, Kelowna, BC",
        "emailAddress": "alexrivera@gmail.com",
        "phoneNumber": "250 555 4567",
        "username": "ARivera1",
        "password": "alexDriver1",
    }
    response = client.post("/driver/sign-up", json=new_driver)
    assert response.status_code == 201
    assert response.json()["firstName"] == "Alex"

    update_data = {
        "firstName": "Jordan",
        "lastName": "Rivera",
        "Address": "804 Academy Way, Kelowna, BC",
        "emailAddress": "alexrivera@gmail.com",
        "phoneNumber": "250 555 4567",
        "username": "ARivera1Renamed",
        "password": "alexDriver1",
        "active": True,
    }
    response = client.put(
        "/driver/me",
        json=update_data,
        headers=login("ARivera1", "alexDriver1"),
    )
    assert response.status_code == 201
    assert response.json()["firstName"] == "Jordan"


def test_driver_me_requires_login():
    assert client.get("/driver/me").status_code == 401


def test_driver_me_rejects_unknown_token():
    response = client.get(
        "/driver/me",
        headers={"Authorization": "Bearer not-a-real-token"},
    )
    assert response.status_code == 401


def test_update_driver_requires_login():
    assert client.put("/driver/me", json={}).status_code == 401


def test_login_token_works_on_protected_routes():
    login_response = client.post(
        "/driver/login",
        json={"username": "ARivera", "password": "alexDriver1"},
    )
    assert login_response.status_code == 200
    body = login_response.json()
    assert body["dId"] == 1
    assert body["tokenType"] == "bearer"

    headers = {"Authorization": f"Bearer {body['accessToken']}"}
    me = client.get("/driver/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["dId"] == 1


def test_logout_invalidates_the_token():
    token = client.post(
        "/driver/login",
        json={"username": "ARivera", "password": "alexDriver1"},
    ).json()["accessToken"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.post("/driver/logout", headers=headers).status_code == 204
    assert client.get("/driver/me", headers=headers).status_code == 401