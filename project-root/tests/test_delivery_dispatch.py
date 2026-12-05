"""Assign a driver, dispatch ('out for delivery'), list deliveries, and order ready-for-delivery.

Seeds its own temp data files. Two drivers share the SAME NAME on purpose: drivers
must be told apart by dId, never by name.
"""
import json

import pytest
from fastapi.testclient import TestClient

from app.api.routes import (
    customer_endpoints,
    delivery_endpoints,
    driver_endpoints,
    order_endpoints,
    restaurant_owner_endpoints,
)
from app.main import app
from app.services.customer_service import customerService
from app.services.driver_service import driverService
from app.services.restaurant_owner_service import restaurantOwnerService

client = TestClient(app)
PASSWORD = "Password1"
# hashing is slow on purpose, so hash once per file
DRIVER_HASH = driverService._hash_password(PASSWORD)
CUSTOMER_HASH = customerService._hash_password(PASSWORD)
OWNER_HASH = restaurantOwnerService._hash_password(PASSWORD)


def _driver(dId, username, first="Jordan", last="Rivera", active=True):
    return {
        "dId": dId, "firstName": first, "lastName": last, "Address": "10 Example Street",
        "emailAddress": f"{username}@example.com", "phoneNumber": "250 555 0100",
        "username": username, "password": DRIVER_HASH, "deliveryHistory": [], "active": active,
    }


def _order(orderId, status, restaurantId=1):
    return {
        "orderId": orderId, "cId": 1, "restaurantId": restaurantId,
        "items": [{"Name": "Grilled Salmon", "Price": 32.0, "quantity": 1}],
        "total": 32.0, "paymentMethod": "credit", "status": status, "active": True,
        "timestamp": "2026-12-04T12:00:00",
    }


def _delivery(deliveryId, orderId, status, dId=None, name=None, restaurantId=1, cId=1, **kw):
    return {
        "deliveryId": deliveryId, "orderId": orderId, "restaurantId": restaurantId, "cId": cId,
        "dId": dId, "driverName": name, "status": status, "createdAt": "2026-12-04T17:00:00Z",
        "updatedAt": "2026-12-04T17:00:00Z", "completedAt": None, **kw,
    }


DRIVER_SEED = [
    _driver(1, "jrivera"),
    _driver(2, "jrivera2"),                                  # same name as driver 1
    _driver(3, "slee", "Sam", "Lee", active=False),          # deactivated
    _driver(4, "casey", "Casey", "Park"),
]
OWNER_SEED = [{
    "ownerId": 1, "firstName": "Test", "lastName": "Owner", "emailAddress": "o@example.com",
    "phoneNumber": "250-555-0100", "username": "owner_one", "restaurantId": 1,
    "Address": "10 Example Street", "active": True, "passwordHash": OWNER_HASH,
}]
CUSTOMER_SEED = {
    "cId": 1, "firstName": "Jane", "lastName": "Doe", "Address": "804 Acadamey Way, Kelowna, BC",
    "emailAddress": "jane@example.com", "paymentMethod": "credit", "phoneNumber": "250 555 4567",
    "active": True, "username": "Jane", "password": CUSTOMER_HASH, "orderHistory": [],
}
ORDER_SEED = [
    _order(31, "ready for delivery"),
    _order(32, "ready for delivery"),
    _order(33, "ready for delivery"),
    _order(34, "out for delivery"),
    _order(35, "ready for delivery", restaurantId=2),
    # 36 and 37 are deliberately missing: already closed / gone
    _order(41, "ready for delivery"),
    _order(50, "preparing"),
    _order(51, "preparing", restaurantId=2),
    _order(52, "placed"),
]
DELIVERY_SEED = [
    _delivery(1, 31, "pending"),
    _delivery(2, 32, "assigned", dId=1, name="Jordan Rivera"),
    _delivery(3, 33, "assigned", dId=2, name="Jordan Rivera"),   # same name, different driver
    _delivery(4, 34, "out for delivery", dId=1, name="Jordan Rivera"),
    _delivery(5, 35, "pending", restaurantId=2, cId=3),
    _delivery(6, 36, "delivered", dId=1, name="Jordan Rivera", completedAt="2026-12-04T17:45:00Z"),
    _delivery(7, 37, "assigned", dId=1, name="Jordan Rivera"),   # its order no longer exists
]

def _restaurant(restaurant_id):
    return {
        "id": restaurant_id,
        "Name": f"Restaurant {restaurant_id}",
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
    }


RESTAURANT_SEED = [_restaurant(1), _restaurant(2)]

_tokens = {}


def _login(path, username):
    key = (path, username)
    if key not in _tokens:
        response = client.post(path, json={"username": username, "password": PASSWORD})
        assert response.status_code == 200, response.text
        _tokens[key] = response.json()["accessToken"]
    return {"Authorization": f"Bearer {_tokens[key]}"}


@pytest.fixture(autouse=True)
def data_files(tmp_path, monkeypatch):
    names = ("drivers", "owners", "customers", "orders", "deliveries", "restaurants")
    files = {n: tmp_path / f"{n}.json" for n in names}
    files["drivers"].write_text(json.dumps(DRIVER_SEED))
    files["owners"].write_text(json.dumps(OWNER_SEED))
    files["customers"].write_text(json.dumps([CUSTOMER_SEED]))
    files["orders"].write_text(json.dumps({"orders": ORDER_SEED}))
    files["deliveries"].write_text(json.dumps(DELIVERY_SEED))
    files["restaurants"].write_text(json.dumps(RESTAURANT_SEED))
    service = delivery_endpoints.delivery
    for repo, name in [
        (driver_endpoints.driver.repo, "drivers"),                 # driver login
        (restaurant_owner_endpoints.owner.repo, "owners"),         # owner login
        (customer_endpoints.customer.repo, "customers"),           # customer login
        (service.driver_repo, "drivers"),
        (service.customer_repo, "customers"),
        (service.order_repo, "orders"),
        (service.res_repo, "restaurants"),
        (service.repo, "deliveries"),
        (order_endpoints.order.order_repo, "orders"),
        (order_endpoints.order.res_repo, "restaurants"),
    ]:
        monkeypatch.setattr(repo, "file_path", files[name])
    return files


@pytest.fixture
def owner(data_files):
    return _login("/restaurant-owners/login", "owner_one")


@pytest.fixture
def driver1(data_files):
    return _login("/driver/login", "jrivera")


@pytest.fixture
def driver2(data_files):
    return _login("/driver/login", "jrivera2")


@pytest.fixture
def driver4(data_files):
    return _login("/driver/login", "casey")


@pytest.fixture
def customer(data_files):
    return _login("/customer/login", "Jane")


def load(files, name):
    return json.loads(files[name].read_text())


def stored_order(files, order_id):
    return next(o for o in load(files, "orders")["orders"] if o["orderId"] == order_id)


# ---------- PUT /deliveries/{id}/driver (assign by dId) ----------
def test_owner_lists_eligible_orders_and_available_drivers(data_files, owner):
    eligible = client.get("/deliveries/restaurant/me/eligible", headers=owner)
    assert eligible.status_code == 200
    assert eligible.json() == [
        {
            "orderId": 31,
            "deliveryId": 1,
            "orderStatus": "ready for delivery",
            "deliveryStatus": "pending",
        },
        {
            "orderId": 41,
            "deliveryId": None,
            "orderStatus": "ready for delivery",
            "deliveryStatus": None,
        },
    ]

    available = client.get(
        "/deliveries/restaurant/me/available-drivers",
        headers=owner,
    )
    assert available.status_code == 200
    assert available.json() == [
        {"dId": 4, "firstName": "Casey", "lastName": "Park"}
    ]


@pytest.mark.parametrize(
    "path",
    [
        "/deliveries/restaurant/me/eligible",
        "/deliveries/restaurant/me/available-drivers",
    ],
)
def test_owner_assignment_lists_require_owner_authentication(
    data_files, customer, path
):
    assert client.get(path).status_code == 401
    assert client.get(path, headers=customer).status_code == 401


def test_owner_assigns_available_driver_and_customer_can_identify_them(
    data_files, owner, customer
):
    response = client.put("/deliveries/1/driver", json={"dId": 4}, headers=owner)

    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["dId"], body["driverName"], body["status"]) == (
        4,
        "Casey Park",
        "assigned",
    )
    assert load(data_files, "deliveries")[0] == body
    assert load(data_files, "deliveries")[1:] == DELIVERY_SEED[1:]
    assert client.get(
        "/deliveries/restaurant/me/available-drivers",
        headers=owner,
    ).json() == []

    driver_info = client.get("/deliveries/1/driver", headers=customer)
    assert driver_info.status_code == 200
    assert driver_info.json()["driverName"] == "Casey Park"


def test_owner_can_change_driver_before_pickup(data_files, owner):
    response = client.put("/deliveries/2/driver", json={"dId": 4}, headers=owner)

    assert response.status_code == 200
    assert response.json()["dId"] == 4


def test_owner_cannot_assign_a_driver_with_another_active_delivery(data_files, owner):
    response = client.put("/deliveries/1/driver", json={"dId": 2}, headers=owner)

    assert response.status_code == 409
    assert "already assigned" in response.json()["detail"]
    assert load(data_files, "deliveries") == DELIVERY_SEED


def test_owner_cannot_assign_a_driver_to_an_ineligible_order(data_files, owner):
    orders = load(data_files, "orders")["orders"]
    next(order for order in orders if order["orderId"] == 31).update(
        {"status": "canceled", "active": False}
    )
    data_files["orders"].write_text(json.dumps({"orders": orders}))

    response = client.put("/deliveries/1/driver", json={"dId": 4}, headers=owner)

    assert response.status_code == 409
    assert load(data_files, "deliveries") == DELIVERY_SEED


@pytest.mark.parametrize("delivery_id, dId, status", [
    (999, 1, 404),   # no such delivery
    (1, 999, 404),   # no such driver
    (1, 3, 404),     # deactivated driver
    (5, 1, 403),     # another restaurant's delivery
    (4, 2, 409),     # already out for delivery
    (6, 2, 409),     # already delivered
])
def test_assign_driver_rejections_change_nothing(data_files, owner, delivery_id, dId, status):
    response = client.put(f"/deliveries/{delivery_id}/driver", json={"dId": dId}, headers=owner)

    assert response.status_code == status, response.text
    assert load(data_files, "deliveries") == DELIVERY_SEED


def test_assign_driver_rejects_a_name_instead_of_an_id(data_files, owner):
    response = client.put("/deliveries/1/driver", json={"driverName": "Jordan Rivera"}, headers=owner)

    assert response.status_code == 422
    assert load(data_files, "deliveries") == DELIVERY_SEED


@pytest.mark.parametrize("who", [None, "driver", "customer"])
def test_assign_driver_requires_an_owner_login(data_files, driver1, customer, who):
    headers = {"driver": driver1, "customer": customer}.get(who)
    response = client.put("/deliveries/1/driver", json={"dId": 1}, headers=headers)

    assert response.status_code == 401
    assert load(data_files, "deliveries") == DELIVERY_SEED


# ---------- POST /deliveries/{id}/dispatch (out for delivery) ----------
def test_assigned_driver_dispatches_delivery_and_order(data_files, driver1):
    response = client.post("/deliveries/2/dispatch", headers=driver1)

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "out for delivery"
    assert load(data_files, "deliveries")[1] == response.json()
    assert stored_order(data_files, 32)["status"] == "out for delivery"
    # nothing else moved
    assert stored_order(data_files, 31)["status"] == "ready for delivery"
    assert [d for i, d in enumerate(load(data_files, "deliveries")) if i != 1] == \
        [d for i, d in enumerate(DELIVERY_SEED) if i != 1]


def test_same_name_driver_cannot_dispatch_another_drivers_delivery(data_files, driver1, driver2):
    # delivery 3 belongs to dId 2; driver 1 has the identical name
    assert client.post("/deliveries/3/dispatch", headers=driver1).status_code == 403
    assert load(data_files, "deliveries") == DELIVERY_SEED
    assert client.post("/deliveries/3/dispatch", headers=driver2).status_code == 200


@pytest.mark.parametrize("delivery_id, status, detail", [
    (999, 404, "not found"),
    (1, 403, None),                       # pending: nobody is assigned
    (3, 403, None),                       # belongs to driver 2
    (4, 409, "already out for delivery"),
    (6, 409, "already delivered"),
    (7, 409, "no longer active"),         # order is gone
])
def test_dispatch_rejections_change_nothing(data_files, driver1, delivery_id, status, detail):
    response = client.post(f"/deliveries/{delivery_id}/dispatch", headers=driver1)

    assert response.status_code == status, response.text
    if detail:
        assert detail in response.json()["detail"]
    assert load(data_files, "deliveries") == DELIVERY_SEED
    assert load(data_files, "orders")["orders"] == ORDER_SEED


def test_owner_token_cannot_dispatch(data_files, owner):
    # dispatching is the driver's job; an owner token is not a driver token
    assert client.post("/deliveries/2/dispatch", headers=owner).status_code == 401


def test_dispatch_requires_a_driver_login(data_files, customer):
    assert client.post("/deliveries/2/dispatch").status_code == 401
    assert client.post("/deliveries/2/dispatch", headers=customer).status_code == 401
    assert load(data_files, "deliveries") == DELIVERY_SEED


def test_failed_order_update_rolls_the_delivery_back(data_files, driver1, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("disk error")
    monkeypatch.setattr(delivery_endpoints.delivery.order_repo, "update", boom)

    with pytest.raises(RuntimeError):
        client.post("/deliveries/2/dispatch", headers=driver1)

    assert load(data_files, "deliveries") == DELIVERY_SEED


def test_complete_still_needs_the_assigned_driver_id(data_files, driver1, driver2):
    # delivery 4 is out for delivery with dId 1; same-name driver 2 must be refused
    assert client.post("/deliveries/4/complete", headers=driver2).status_code == 403
    assert client.post("/deliveries/4/complete", headers=driver1).status_code == 200


# ---------- whole flow ----------
def test_full_flow_create_assign_dispatch_complete(data_files, owner, driver4):
    created = client.post("/deliveries/", json={"orderId": 41}, headers=owner)
    assert created.status_code == 201, created.text
    delivery_id = created.json()["deliveryId"]
    assert created.json()["dId"] is None and created.json()["status"] == "pending"

    assigned = client.put(f"/deliveries/{delivery_id}/driver", json={"dId": 4}, headers=owner)
    assert assigned.json()["status"] == "assigned"

    dispatched = client.post(f"/deliveries/{delivery_id}/dispatch", headers=driver4)
    assert dispatched.json()["status"] == "out for delivery"
    assert stored_order(data_files, 41)["status"] == "out for delivery"

    done = client.post(f"/deliveries/{delivery_id}/complete", headers=driver4)
    assert done.status_code == 200, done.text
    assert done.json()["status"] == "delivered" and done.json()["completedAt"]
    assert all(o["orderId"] != 41 for o in load(data_files, "orders")["orders"])
    history = load(data_files, "customers")[0]["orderHistory"]
    assert [(o["orderId"], o["status"]) for o in history] == [(41, "completed")]


# ---------- get deliveries ----------
def ids(response):
    assert response.status_code == 200, response.text
    return [d["deliveryId"] for d in response.json()]


def test_restaurant_lists_only_its_own_deliveries(data_files, owner):
    assert ids(client.get("/deliveries/restaurant/me", headers=owner)) == [1, 2, 3, 4, 6, 7]


def test_restaurant_can_filter_by_status(data_files, owner):
    assert ids(client.get("/deliveries/restaurant/me?status=assigned", headers=owner)) == [2, 3, 7]
    # underscores and capitals are accepted, like everywhere else in the service
    assert ids(client.get("/deliveries/restaurant/me?status=Out_For_Delivery", headers=owner)) == [4]
    assert ids(client.get("/deliveries/restaurant/me?status=canceled", headers=owner)) == []


def test_driver_lists_only_deliveries_assigned_to_their_id(data_files, driver1, driver2):
    assert ids(client.get("/deliveries/driver/me", headers=driver1)) == [2, 4, 6, 7]
    assert ids(client.get("/deliveries/driver/me", headers=driver2)) == [3]   # same name, own id only
    assert ids(client.get("/deliveries/driver/me?status=delivered", headers=driver1)) == [6]


def test_customer_lists_own_deliveries_without_driver_or_restaurant_ids(data_files, customer):
    response = client.get("/deliveries/customer/me", headers=customer)

    assert ids(response) == [1, 2, 3, 4, 6, 7]       # delivery 5 belongs to customer 3
    for item in response.json():
        assert set(item) == {"deliveryId", "orderId", "isAssigned", "driverName", "status"}
    assert response.json()[0]["isAssigned"] is False
    assert response.json()[1]["driverName"] == "Jordan Rivera"


@pytest.mark.parametrize("path", ["/deliveries/restaurant/me", "/deliveries/driver/me", "/deliveries/customer/me"])
def test_delivery_lists_require_the_matching_login(data_files, owner, driver1, customer, path):
    assert client.get(path).status_code == 401
    wrong = {"/deliveries/restaurant/me": driver1, "/deliveries/driver/me": customer,
             "/deliveries/customer/me": owner}[path]
    assert client.get(path, headers=wrong).status_code == 401


def test_existing_customer_driver_lookup_is_unchanged(data_files, customer):
    response = client.get("/deliveries/2/driver", headers=customer)

    assert response.status_code == 200
    assert response.json() == {
        "deliveryId": 2, "orderId": 32, "isAssigned": True,
        "driverName": "Jordan Rivera", "status": "assigned",
    }


# ---------- order: ready for delivery ----------
def test_ready_for_delivery_lets_the_owner_create_a_delivery(data_files, owner):
    assert client.post("/deliveries/", json={"orderId": 50}, headers=owner).status_code == 409

    response = client.put("/order/50/ready-for-delivery", headers=owner)
    assert response.status_code == 200 and response.json()["status"] == "ready for delivery"

    assert client.post("/deliveries/", json={"orderId": 50}, headers=owner).status_code == 201


@pytest.mark.parametrize("order_id, status", [
    (999, 404),   # unknown order
    (51, 403),    # another restaurant's order
    (52, 409),    # still 'placed', not preparing yet
    (31, 409),    # already ready
])
def test_ready_rejections_change_nothing(data_files, owner, order_id, status):
    response = client.put(f"/order/{order_id}/ready-for-delivery", headers=owner)

    assert response.status_code == status, response.text
    assert load(data_files, "orders")["orders"] == ORDER_SEED


def test_ready_requires_an_owner_login(data_files, customer):
    assert client.put("/order/50/ready-for-delivery").status_code == 401
    assert client.put("/order/50/ready-for-delivery", headers=customer).status_code == 401
    assert load(data_files, "orders")["orders"] == ORDER_SEED


def test_legacy_name_only_delivery_is_not_given_to_two_same_name_drivers(data_files, driver1, driver2):
    # an old row with only driverName: with two 'Jordan Rivera' drivers nobody can claim it
    legacy = {k: v for k, v in _delivery(8, 38, "assigned", name="Jordan Rivera").items() if k != "dId"}
    data_files["deliveries"].write_text(json.dumps(DELIVERY_SEED + [legacy]))

    assert client.post("/deliveries/8/dispatch", headers=driver1).status_code == 403
    assert client.post("/deliveries/8/dispatch", headers=driver2).status_code == 403
    assert 8 not in ids(client.get("/deliveries/driver/me", headers=driver1))