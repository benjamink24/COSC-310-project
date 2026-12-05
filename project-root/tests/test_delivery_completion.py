import json

import pytest
from fastapi.testclient import TestClient

from app.api.routes import customer_endpoints, delivery_endpoints, driver_endpoints
from app.main import app
from app.services.customer_service import customerService
from app.services.driver_service import driverService

client = TestClient(app)
PASSWORD = "Password1"
# hashing is slow on purpose, so hash once per file
DRIVER_HASH = driverService._hash_password(PASSWORD)
CUSTOMER_HASH = customerService._hash_password(PASSWORD)

def _driver(dId, firstName, lastName, username):
    return {
        "dId": dId, "firstName": firstName, "lastName": lastName, "Address": "10 Example Street",
        "emailAddress": f"{username}@example.com", "phoneNumber": "250 555 0100",
        "username": username, "password": DRIVER_HASH, "deliveryHistory": [], "active": True,
    }

def _order(orderId, status):
    return {
        "orderId": orderId, "cId": 1, "restaurantId": 1,
        "items": [{"Name": "Grilled Salmon", "Price": 32.0, "quantity": 1}],
        "total": 32.0, "paymentMethod": "credit", "status": status, "active": True,
        "timestamp": "2026-12-03T12:00:00",
    }

DRIVER_IDS = {"Jordan Rivera": 1, "Sam Lee": 2}   # drivers are identified by dId, the name is display only

def _delivery(deliveryId, orderId, status, driverName, **overrides):
    return {
        "deliveryId": deliveryId, "orderId": orderId, "restaurantId": 1, "cId": 1,
        "dId": DRIVER_IDS.get(driverName), "driverName": driverName, "status": status, "createdAt": "2026-12-03T17:00:00Z",
        "updatedAt": "2026-12-03T17:00:00Z", "completedAt": None, **overrides,
    }


DRIVER_SEED = [_driver(1, "Jordan", "Rivera", "jrivera"), _driver(2, "Sam", "Lee", "slee")]
CUSTOMER_SEED = {
    "cId": 1, "firstName": "Jane", "lastName": "Doe", "Address": "804 Acadamey Way, Kelowna, BC",
    "emailAddress": "jane@example.com", "paymentMethod": "credit", "phoneNumber": "250 555 4567",
    "active": True, "username": "Jane", "password": CUSTOMER_HASH, "orderHistory": [],
}
ORDER_SEED = [_order(8, "ready for delivery"), _order(9, "out for delivery"), _order(10, "out for delivery")]
RESTAURANT_SEED = [{
    "id": 1,
    "Name": "Waterfront Wines",
    "active": True,
    "menu": [{"Name": "Grilled Salmon", "Price": 32.0, "Availability": True, "sales": 0}],
    "report": {
        "revenue": 0,
        "highest_sales": None,
        "status": {
            "placed": 0,
            "preparing": 0,
            "ready for delivery": 0,
            "out for delivery": 0,
            "completed": 0,
            "canceled": 0,
        },
    },
}]
DELIVERY_SEED = [
    _delivery(1, 9, "out_for_delivery", "Jordan Rivera"),   # dispatched, assigned to jrivera
    _delivery(2, 8, "pending", "Jordan Rivera"),            # assigned but not dispatched yet
    _delivery(3, 10, "out_for_delivery", "Sam Lee"),        # belongs to another driver
    _delivery(4, 11, "delivered", "Jordan Rivera", completedAt="2026-12-03T17:45:00Z"),
    _delivery(5, 12, "pending", None),                      # no driver assigned
]

def login(path, username):
    response = client.post(path, json={"username": username, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['accessToken']}"}

@pytest.fixture(autouse=True)
def data_files(tmp_path, monkeypatch):
    files = {n: tmp_path / f"{n}.json" for n in ("drivers", "customers", "orders", "deliveries", "restaurants")}
    files["drivers"].write_text(json.dumps(DRIVER_SEED))
    files["customers"].write_text(json.dumps([CUSTOMER_SEED]))
    files["orders"].write_text(json.dumps({"orders": ORDER_SEED}))
    files["deliveries"].write_text(json.dumps(DELIVERY_SEED))
    files["restaurants"].write_text(json.dumps(RESTAURANT_SEED))
    service = delivery_endpoints.delivery
    for repo, name in [
        (driver_endpoints.driver.repo, "drivers"),          # driver login
        (customer_endpoints.customer.repo, "customers"),    # customer login
        (service.driver_repo, "drivers"),                   # name lookup for assignment check
        (service.customer_repo, "customers"),               # order history
        (service.order_repo, "orders"),
        (service.res_repo, "restaurants"),
        (service.repo, "deliveries"),
    ]:
        monkeypatch.setattr(repo, "file_path", files[name])
    return files

# these depend on data_files so the temp files are in place before logging in
@pytest.fixture
def driver_headers(data_files):
    return login("/driver/login", "jrivera")

@pytest.fixture
def customer_headers(data_files):
    return login("/customer/login", "Jane")

def load(data_files, name):
    return json.loads(data_files[name].read_text())

def complete(delivery_id, headers):
    return client.post(f"/deliveries/{delivery_id}/complete", headers=headers)

def test_assigned_driver_completes_dispatched_delivery(data_files, driver_headers):
    response = complete(1, driver_headers)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "delivered"
    assert body["completedAt"] is not None and body["completedAt"] == body["updatedAt"]
    # the delivery is kept, and no other delivery changed
    deliveries = load(data_files, "deliveries")
    assert deliveries[0] == body and deliveries[1:] == DELIVERY_SEED[1:]
    # the order is marked completed and moved into the customer's history
    assert [o["orderId"] for o in load(data_files, "orders")["orders"]] == [8, 10]
    history = load(data_files, "customers")[0]["orderHistory"]
    assert [(o["orderId"], o["status"], o["active"]) for o in history] == [(9, "completed", False)]

def test_completed_delivery_cannot_be_completed_again(data_files, driver_headers):
    assert complete(1, driver_headers).status_code == 200

    response = complete(1, driver_headers)

    assert response.status_code == 409
    assert "already completed" in response.json()["detail"]
    assert len(load(data_files, "customers")[0]["orderHistory"]) == 1

@pytest.mark.parametrize("delivery_id, detail", [
    (2, "dispatched"),           # still pending
    (4, "already completed"),    # finished earlier
])
def test_delivery_that_is_not_dispatched_is_rejected(data_files, driver_headers, delivery_id, detail):
    response = complete(delivery_id, driver_headers)

    assert response.status_code == 409
    assert detail in response.json()["detail"]
    assert load(data_files, "deliveries") == DELIVERY_SEED
    assert load(data_files, "orders")["orders"] == ORDER_SEED

@pytest.mark.parametrize("delivery_id, status", [(3, 403), (5, 403), (999, 404)])
def test_other_drivers_unassigned_or_unknown_delivery_is_refused(data_files, driver_headers, delivery_id, status):
    response = complete(delivery_id, driver_headers)

    assert response.status_code == status
    assert load(data_files, "deliveries") == DELIVERY_SEED
    assert load(data_files, "orders")["orders"] == ORDER_SEED

@pytest.mark.parametrize("headers", [None, {"Authorization": "Bearer not-a-real-token"}, "customer"])
def test_completing_a_delivery_requires_a_driver_login(data_files, customer_headers, headers):
    response = complete(1, customer_headers if headers == "customer" else headers)

    assert response.status_code == 401
    assert load(data_files, "deliveries") == DELIVERY_SEED

def test_delivery_is_rolled_back_if_the_order_cannot_be_updated(data_files, driver_headers, monkeypatch):
    def fail(order):
        raise RuntimeError("could not write orders file")

    monkeypatch.setattr(delivery_endpoints.delivery.order_repo, "delete", fail)

    with pytest.raises(RuntimeError):
        complete(1, driver_headers)

    assert load(data_files, "deliveries") == DELIVERY_SEED