import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.api.routes import customer_endpoints, delivery_endpoints, restaurant_owner_endpoints
from app.main import app
from app.repositories.customer_repo import customerRepo
from app.repositories.delivery_repo import deliveryRepo
from app.repositories.order_repo import orderRepo
from app.services.customer_service import customerService
from app.services.delivery_service import ActiveDeliveryExistsError, deliveryService
from app.services.restaurant_owner_service import restaurantOwnerService

client = TestClient(app)
PASSWORD, READY = "Password1", "ready for delivery"

def _order(orderId, status, restaurantId=1, **kw):
    return {"orderId": orderId, "cId": 1, "restaurantId": restaurantId, "status": status,
            "items": [{"Name": "Grilled Salmon", "Price": 32.0, "quantity": 1}], "total": 32.0,
            "paymentMethod": "credit", "active": True, "timestamp": "2026-12-02T12:00:00", **kw}

def _delivery(deliveryId, orderId, status, **kw):
    return {"deliveryId": deliveryId, "orderId": orderId, "restaurantId": 1, "cId": 1,
            "driverName": None, "status": status, "createdAt": "2026-12-02T17:00:00Z",
            "updatedAt": "2026-12-02T17:00:00Z", "completedAt": None, **kw}

OWNER_SEED = [{"ownerId": 1, "firstName": "Test", "lastName": "Owner", "emailAddress": "o@example.com",
               "phoneNumber": "250-555-0100", "username": "owner_one", "restaurantId": 1,
               "Address": "10 Example Street", "active": True,
               "passwordHash": restaurantOwnerService._hash_password(PASSWORD)}]
CUSTOMER_SEED = {"cId": 1, "firstName": "Jane", "lastName": "Doe", "Address": "804 Acadamey Way, Kelowna, BC",
                 "emailAddress": "jane@example.com", "paymentMethod": "credit", "phoneNumber": "250 555 4567",
                 "active": True, "username": "Jane", "password": customerService._hash_password(PASSWORD)}
ORDER_SEED = [_order(1, READY), _order(2, "placed"), _order(4, READY, restaurantId=2),
              _order(6, READY), _order(8, READY), _order(10, "out for delivery")]
HISTORY_SEED = [_order(20, "canceled", active=False), _order(21, "completed", active=False),
                _order(22, "canceled", restaurantId=2, active=False)]
DELIVERY_SEED = [_delivery(1, 6, "delivered", completedAt="2026-12-02T17:45:00Z"),
                 _delivery(2, 8, "pending")]

_token = {}

@pytest.fixture
def owner_headers(data_files):
    if not _token:
        response = client.post("/restaurant-owners/login", json={"username": "owner_one", "password": PASSWORD})
        assert response.status_code == 200, response.text
        _token["value"] = response.json()["accessToken"]
    return {"Authorization": f"Bearer {_token['value']}"}

@pytest.fixture(autouse=True)
def data_files(tmp_path, monkeypatch):
    files = {n: tmp_path / f"{n}.json" for n in ("owners", "customers", "orders", "deliveries")}
    files["owners"].write_text(json.dumps(OWNER_SEED))
    files["customers"].write_text(json.dumps([{**CUSTOMER_SEED, "orderHistory": HISTORY_SEED}]))
    files["orders"].write_text(json.dumps({"orders": ORDER_SEED}))
    files["deliveries"].write_text(json.dumps(DELIVERY_SEED))
    service = delivery_endpoints.delivery
    for repo, name in [(restaurant_owner_endpoints.owner.repo, "owners"),
                       (customer_endpoints.customer.repo, "customers"),
                       (service.customer_repo, "customers"), (service.order_repo, "orders"),
                       (service.repo, "deliveries")]:
        monkeypatch.setattr(repo, "file_path", files[name])
    return files

def stored(files):
    return json.loads(files["deliveries"].read_text())

def post(order_id, headers):
    return client.post("/deliveries/", json={"orderId": order_id}, headers=headers)

@pytest.mark.parametrize("order_id", [1, 6])  # 6: earlier delivery already finished
def test_owner_creates_pending_delivery_for_a_ready_order(data_files, owner_headers, order_id):
    response = post(order_id, owner_headers)
    assert response.status_code == 201, response.text
    body = response.json()
    assert (body["deliveryId"], body["orderId"], body["status"]) == (3, order_id, "pending")
    assert stored(data_files)[-1] == body

@pytest.mark.parametrize("order_id, status, detail", [
    (2, 409, READY), (10, 409, READY), (20, 409, "canceled"), (21, 409, "completed"),
    (8, 409, "active delivery"), (4, 403, ""), (999, 404, ""), (22, 404, "")])
def test_ineligible_order_is_rejected(data_files, owner_headers, order_id, status, detail):
    response = post(order_id, owner_headers)
    assert response.status_code == status and detail in response.json()["detail"]
    assert stored(data_files) == DELIVERY_SEED

def test_simultaneous_requests_create_only_one_delivery(data_files):
    service = deliveryService(repo=deliveryRepo(data_files["deliveries"]), order_repo=orderRepo(data_files["orders"]),
                              customer_repo=customerRepo(data_files["customers"]))
    def attempt(_):
        try:
            service.create_delivery(1, 1)
        except ActiveDeliveryExistsError:
            return "rejected"
        return "created"
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(attempt, range(8)))
    assert sorted(results) == ["created"] + ["rejected"] * 7

@pytest.mark.parametrize("headers", [None, {"Authorization": "Bearer not-a-real-token"}])
def test_creating_a_delivery_requires_an_owner_login(data_files, headers):
    assert post(1, headers).status_code == 401