"""End-to-end API walks for the customer, driver, and delivery-list screens."""
import json
import uuid

import pytest
from fastapi.testclient import TestClient

from app.api.routes import (
    cart_endpoints,
    checkout_endpoints,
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
DRIVER_PASSWORD = "DriverPass1"
CUSTOMER_HASH = customerService._hash_password(PASSWORD)
OWNER_HASH = restaurantOwnerService._hash_password(PASSWORD)


def _customer():
    return {
        "cId": 1,
        "firstName": "Jane",
        "lastName": "Doe",
        "Address": "804 Acadamey Way, Kelowna, BC",
        "emailAddress": "jane@example.com",
        "paymentMethod": "credit",
        "phoneNumber": "250 555 4567",
        "orderHistory": [],
        "active": True,
        "username": "Jane",
        "password": CUSTOMER_HASH,
    }


def _restaurant():
    return {
        "id": 1,
        "Name": "Waterfront Wines",
        "Cuisine": "Farm-to-Table",
        "Address": "1180 Sunset Dr #104, Kelowna, BC",
        "Hours": "5:00 PM - 10:00 PM",
        "Photos": [],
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


def _owner():
    return {
        "ownerId": 1,
        "firstName": "Test",
        "lastName": "Owner",
        "emailAddress": "o@example.com",
        "phoneNumber": "250-555-0100",
        "username": "owner_one",
        "restaurantId": 1,
        "Address": "10 Example Street",
        "active": True,
        "passwordHash": OWNER_HASH,
    }


@pytest.fixture
def files(tmp_path, monkeypatch):
    paths = {
        name: tmp_path / f"{name}.json"
        for name in ("cart", "history", "customers", "restaurants", "orders", "owners", "drivers", "deliveries")
    }
    paths["cart"].write_text("[]")
    paths["history"].write_text("[]")
    paths["orders"].write_text(json.dumps({"orders": []}))
    paths["customers"].write_text(json.dumps([_customer()]))
    paths["restaurants"].write_text(json.dumps([_restaurant()]))
    paths["owners"].write_text(json.dumps([_owner()]))
    paths["drivers"].write_text("[]")
    paths["deliveries"].write_text("[]")

    cart = cart_endpoints.cart
    checkout = checkout_endpoints.checkout
    order = order_endpoints.order
    delivery = delivery_endpoints.delivery
    targets = [
        (cart.cart_repo, "cart"),
        (cart.res_repo, "restaurants"),
        (cart.customer_repo, "customers"),
        (checkout.cart_repo, "cart"),
        (checkout.history_repo, "history"),
        (checkout.order_repo, "orders"),
        (checkout.customer_repo, "customers"),
        (checkout.res_repo, "restaurants"),
        (customer_endpoints.customer.repo, "customers"),
        (order.order_repo, "orders"),
        (order.customer_repo, "customers"),
        (order.res_repo, "restaurants"),
        (order.report_service.res_repo, "restaurants"),
        (order.report_service.order_repo, "orders"),
        (restaurant_owner_endpoints.owner.repo, "owners"),
        (driver_endpoints.driver.repo, "drivers"),
        (delivery.repo, "deliveries"),
        (delivery.order_repo, "orders"),
        (delivery.customer_repo, "customers"),
        (delivery.driver_repo, "drivers"),
        (delivery.res_repo, "restaurants"),
    ]
    for repo, name in targets:
        monkeypatch.setattr(repo, "file_path", paths[name])
    return paths


def login(path, username, password=PASSWORD):
    response = client.post(path, json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['accessToken']}"}


def test_customer_can_place_cancel_and_look_up_an_order(files):
    customer = login("/customer/login", "Jane")
    added = client.post(
        "/cart/me/items",
        json={"restaurantId": 1, "Name": "Grilled Salmon", "quantity": 1},
        headers=customer,
    )
    assert added.status_code == 201, added.text
    placed = client.post("/checkout/", json={"cId": 1, "paymentMethod": "credit"}, headers=customer)
    assert placed.status_code == 201, placed.text
    order = placed.json()
    assert order["status"] == "placed"

    active = client.get("/order/active/customer/me", headers=customer)
    assert active.status_code == 200
    assert [item["orderId"] for item in active.json()] == [order["orderId"]]

    canceled = client.put(
        "/order/cancel",
        json={
            "orderId": order["orderId"],
            "cId": 1,
            "restaurantId": 1,
            "status": "placed",
            "active": True,
            "timestamp": order["timestamp"],
        },
        headers=customer,
    )
    assert canceled.status_code == 201, canceled.text
    assert client.get("/order/active/customer/me", headers=customer).json() == []

    history = client.get("/checkout/history/me", headers=customer)
    assert history.status_code == 200
    assert history.json()[0]["status"] == "canceled"

    looked_up = client.get(f"/order/{order['orderId']}", headers=customer)
    assert looked_up.status_code == 200
    assert looked_up.json()["status"] == "canceled"

    placed_again = client.post(
        "/cart/me/items",
        json={"restaurantId": 1, "Name": "Grilled Salmon", "quantity": 1},
        headers=customer,
    )
    assert placed_again.status_code == 201, placed_again.text
    second = client.post("/checkout/", json={"cId": 1, "paymentMethod": "credit"}, headers=customer)
    assert second.status_code == 201, second.text
    owner = login("/restaurant-owners/login", "owner_one")
    preparing = client.put(
        "/order/update",
        json={
            "orderId": second.json()["orderId"],
            "restaurantId": 1,
            "status": "preparing",
            "active": True,
            "timestamp": second.json()["timestamp"],
        },
        headers=owner,
    )
    assert preparing.status_code == 201, preparing.text
    rejected = client.put(
        "/order/cancel",
        json={
            "orderId": second.json()["orderId"],
            "cId": 1,
            "restaurantId": 1,
            "status": "preparing",
            "active": True,
            "timestamp": second.json()["timestamp"],
        },
        headers=customer,
    )
    assert rejected.status_code == 400


def test_driver_can_sign_up_update_and_deactivate(files):
    username = f"driver_{uuid.uuid4().hex[:8]}"
    created = client.post("/driver/sign-up", json={
        "firstName": "Jordan",
        "lastName": "Rivera",
        "Address": "10 Example Street",
        "emailAddress": f"{username}@example.com",
        "phoneNumber": "250-555-0199",
        "username": username,
        "password": DRIVER_PASSWORD,
    })
    assert created.status_code == 201, created.text

    headers = login("/driver/login", username, DRIVER_PASSWORD)
    profile = client.get("/driver/me", headers=headers)
    assert profile.status_code == 200
    assert profile.json()["firstName"] == "Jordan"

    updated = client.put("/driver/me", json={
        "firstName": "Jordan",
        "lastName": "Lee",
        "Address": "10 Example Street",
        "emailAddress": f"{username}@example.com",
        "phoneNumber": "250-555-0199",
        "username": username,
        "password": DRIVER_PASSWORD,
    }, headers=headers)
    assert updated.status_code == 201, updated.text
    assert updated.json()["lastName"] == "Lee"

    deactivated = client.post("/driver/deactivate", headers=headers)
    assert deactivated.status_code == 204
    rejected = client.post("/driver/login", json={"username": username, "password": DRIVER_PASSWORD})
    assert rejected.status_code == 401


def test_owner_and_customer_can_list_deliveries(files):
    delivery = {
        "deliveryId": 1,
        "orderId": 9,
        "restaurantId": 1,
        "cId": 1,
        "dId": 1,
        "driverName": "Jordan Rivera",
        "status": "assigned",
        "createdAt": "2026-12-04T17:00:00Z",
        "updatedAt": "2026-12-04T17:00:00Z",
        "completedAt": None,
    }
    files["deliveries"].write_text(json.dumps([delivery]))

    owner = login("/restaurant-owners/login", "owner_one")
    restaurant_list = client.get("/deliveries/restaurant/me", headers=owner)
    assert restaurant_list.status_code == 200
    assert restaurant_list.json()[0]["deliveryId"] == 1
    filtered = client.get("/deliveries/restaurant/me?status=assigned", headers=owner)
    assert [item["deliveryId"] for item in filtered.json()] == [1]
    assert client.get("/deliveries/restaurant/me?status=delivered", headers=owner).json() == []

    customer = login("/customer/login", "Jane")
    customer_list = client.get("/deliveries/customer/me", headers=customer)
    assert customer_list.status_code == 200
    assert customer_list.json()[0]["driverName"] == "Jordan Rivera"

    driver = client.get("/deliveries/1/driver", headers=customer)
    assert driver.status_code == 200
    assert driver.json()["isAssigned"] is True
    status = client.get("/deliveries/1/status", headers=customer)
    assert status.status_code == 200
    assert status.json()["category"] == "active"
