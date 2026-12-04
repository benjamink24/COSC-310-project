"""HTTP tests for /deliveries. Seeds its own temp data files (see data_files below)."""
import json

import pytest
from fastapi.testclient import TestClient

from app.api.routes import customer_endpoints, delivery_endpoints
from app.main import app
from app.services.customer_service import customerService

client = TestClient(app)

PASSWORD = "Password1"
# customers are stored with hashed passwords; hash once per file because it is slow on purpose
HASHED_PASSWORD = customerService._hash_password(PASSWORD)


def _customer(cId, firstName):
    return {
        "cId": cId,
        "firstName": firstName,
        "lastName": "Doe",
        "Address": "804 Acadamey Way, Kelowna, BC",
        "emailAddress": f"{firstName.lower()}@example.com",
        "paymentMethod": "credit",
        "phoneNumber": "250 555 4567",
        "orderHistory": [],
        "active": True,
        "username": firstName,
        "password": HASHED_PASSWORD,
    }


CUSTOMER_SEED = [
    _customer(1, "Jane"),
    _customer(3, "Sam"),
]

USERNAME = {c["cId"]: c["username"] for c in CUSTOMER_SEED}
_tokens = {}


def login(cId):
    """Log in through the real /customer/login endpoint and return the Authorization
    header. The token is reused for the rest of the file, because hashing makes
    every login take a moment."""
    if cId not in _tokens:
        response = client.post("/customer/login", json={"username": USERNAME[cId], "password": PASSWORD})
        assert response.status_code == 200, response.text
        _tokens[cId] = response.json()["accessToken"]
    return {"Authorization": f"Bearer {_tokens[cId]}"}


DELIVERIES_SEED = [
    {
        "deliveryId": 101,
        "orderId": 501,
        "restaurantId": 1,
        "cId": 1,
        "driverName": "Jordan Rivera",
        "status": "out_for_delivery",
        "createdAt": "2026-12-02T17:00:00Z",
        "updatedAt": "2026-12-02T17:15:00Z",
        "completedAt": None,
    },
    {
        "deliveryId": 102,
        "orderId": 502,
        "restaurantId": 1,
        "cId": 1,
        "driverName": None,
        "status": "pending",
        "createdAt": "2026-12-02T17:10:00Z",
        "updatedAt": "2026-12-02T17:10:00Z",
        "completedAt": None,
    },
    {
        "deliveryId": 103,
        "orderId": 503,
        "restaurantId": 2,
        "cId": 3,
        "driverName": "Taylor Chen",
        "status": "assigned",
        "createdAt": "2026-12-02T17:05:00Z",
        "updatedAt": "2026-12-02T17:20:00Z",
        "completedAt": None,
    },
]


@pytest.fixture(autouse=True)
def data_files(tmp_path, monkeypatch):
    """Give every test fresh temp copies of the JSON files and point every
    repository at them."""
    files = {
        name: tmp_path / f"{name}.json"
        for name in ("customers", "deliveries")
    }
    files["customers"].write_text(json.dumps(CUSTOMER_SEED))
    files["deliveries"].write_text(json.dumps(DELIVERIES_SEED))

    targets = [
        (customer_endpoints.customer.repo, "customers"),
        (delivery_endpoints.delivery.repo, "deliveries"),
    ]
    for repo, name in targets:
        monkeypatch.setattr(repo, "file_path", files[name])
    return files


# ---------- GET /deliveries/{delivery_id}/driver ----------
def test_get_driver_when_assigned():
    response = client.get("/deliveries/101/driver", headers=login(1))
    assert response.status_code == 200
    assert response.json() == {
        "deliveryId": 101,
        "orderId": 501,
        "isAssigned": True,
        "driverName": "Jordan Rivera",
        "status": "out_for_delivery",
    }


def test_get_driver_when_unassigned():
    response = client.get("/deliveries/102/driver", headers=login(1))
    assert response.status_code == 200
    assert response.json() == {
        "deliveryId": 102,
        "orderId": 502,
        "isAssigned": False,
        "driverName": None,
        "status": "pending",
    }


def test_get_driver_missing_delivery_returns_404():
    response = client.get("/deliveries/999/driver", headers=login(1))
    assert response.status_code == 404


def test_get_driver_invalid_id_returns_422():
    response = client.get("/deliveries/not-an-int/driver", headers=login(1))
    assert response.status_code == 422


# ---------- authentication & authorization ----------
def test_get_driver_requires_login():
    assert client.get("/deliveries/101/driver").status_code == 401


def test_get_driver_rejects_unknown_token():
    response = client.get("/deliveries/101/driver", headers={"Authorization": "Bearer not-a-real-token"})
    assert response.status_code == 401


def test_get_driver_for_another_customer_returns_403():
    response = client.get("/deliveries/103/driver", headers=login(1))
    assert response.status_code == 403

# ---------- GET /deliveries/{delivery_id}/status ----------
def test_get_delivery_status_active():
    response = client.get("/deliveries/101/status", headers=login(1))
    assert response.status_code == 200
    body = response.json()
    assert body["deliveryId"] == 101
    assert body["orderId"] == 501
    assert body["status"] == "out_for_delivery"
    assert body["category"] == "active"


def test_get_delivery_status_delivered_and_cancelled(data_files):
    records = json.loads(data_files["deliveries"].read_text())
    records[0]["status"] = "delivered"
    records[0]["completedAt"] = "2026-12-03T18:30:00Z"
    records[1]["status"] = "cancelled"
    data_files["deliveries"].write_text(json.dumps(records))

    delivered_res = client.get("/deliveries/101/status", headers=login(1))
    assert delivered_res.status_code == 200
    assert delivered_res.json()["category"] == "delivered"
    assert delivered_res.json()["completedAt"] == "2026-12-03T18:30:00Z"

    cancelled_res = client.get("/deliveries/102/status", headers=login(1))
    assert cancelled_res.status_code == 200
    assert cancelled_res.json()["category"] == "cancelled"


def test_get_delivery_status_for_another_customer_returns_403():
    response = client.get("/deliveries/103/status", headers=login(1))
    assert response.status_code == 403


def test_get_delivery_status_missing_returns_404():
    response = client.get("/deliveries/999/status", headers=login(1))
    assert response.status_code == 404


def test_get_delivery_status_requires_login():
    assert client.get("/deliveries/101/status").status_code == 401