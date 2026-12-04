import json

import pytest
from fastapi.testclient import TestClient

from app.api.routes import driver_endpoints
from app.bloom import UsernameBloomFilter
from app.main import app

client = TestClient(app)

SEED = [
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
        "password": "alexDriver1",
    }
]


@pytest.fixture(autouse=True)
def temp_data(tmp_path, monkeypatch):
    """Point the app at a fresh temp file for every test. drivers.json is never touched."""
    data_file = tmp_path / "data.json"
    data_file.write_text(json.dumps(SEED), encoding="utf-8")
    monkeypatch.setattr(driver_endpoints.driver.repo, "file_path", data_file)
    monkeypatch.setattr(
        driver_endpoints.driver,
        "bloom_filter",
        UsernameBloomFilter(1000, 0.01),
    )
    for item in SEED:
        driver_endpoints.driver.bloom_filter.add(item["username"])
    driver_endpoints.driver._sessions.clear()
    return data_file


def test_validate_email():
    new_driver = {
        "firstName": "Alex",
        "lastName": "Rivera",
        "Address": "804 Academy Way, Kelowna, BC",
        "emailAddress": "hi",
        "phoneNumber": "250 555 4567",
        "username": "ADriver3",
        "password": "alexDriver1",
    }
    response = client.post("/driver/sign-up", json=new_driver)
    assert response.status_code == 422

    new_driver = {
        "firstName": "Alex",
        "lastName": "Rivera",
        "Address": "804 Academy Way, Kelowna, BC",
        "emailAddress": "alexrivera@gmail.com",
        "phoneNumber": "250 555 4567",
        "username": "ADriver4",
        "password": "alexDriver1",
    }
    response = client.post("/driver/sign-up", json=new_driver)
    assert response.status_code == 201


def test_validate_password():
    new_driver = {
        "firstName": "Alex",
        "lastName": "Rivera",
        "Address": "804 Academy Way, Kelowna, BC",
        "emailAddress": "alexrivera@gmail.com",
        "phoneNumber": "250 555 4567",
        "username": "ADriver5",
        "password": "alexd",
    }
    response = client.post("/driver/sign-up", json=new_driver)
    assert response.status_code == 422

    new_driver = {
        "firstName": "Alex",
        "lastName": "Rivera",
        "Address": "804 Academy Way, Kelowna, BC",
        "emailAddress": "alexrivera@gmail.com",
        "phoneNumber": "250 555 4567",
        "username": "ADriver6",
        "password": "DDDD",
    }
    response = client.post("/driver/sign-up", json=new_driver)
    assert response.status_code == 422

    new_driver = {
        "firstName": "Alex",
        "lastName": "Rivera",
        "Address": "804 Academy Way, Kelowna, BC",
        "emailAddress": "alexrivera@gmail.com",
        "phoneNumber": "250 555 4567",
        "username": "ADriver7",
        "password": "alexDriver1",
    }
    response = client.post("/driver/sign-up", json=new_driver)
    assert response.status_code == 201


def test_validate_username():
    new_driver = {
        "firstName": "Alex",
        "lastName": "Rivera",
        "Address": "804 Academy Way, Kelowna, BC",
        "emailAddress": "alexrivera@gmail.com",
        "phoneNumber": "250 555 4567",
        "username": "ADriver8",
        "password": "alexDriver1",
    }
    response = client.post("/driver/sign-up", json=new_driver)
    assert response.status_code == 201

    new_driver = {
        "firstName": "Alex",
        "lastName": "Rivera",
        "Address": "804 Academy Way, Kelowna, BC",
        "emailAddress": "alexrivera@gmail.com",
        "phoneNumber": "250 555 4567",
        "username": "ADriver8",
        "password": "alexDriver1",
    }
    response = client.post("/driver/sign-up", json=new_driver)
    assert response.status_code == 422