"""End-to-end: cart -> checkout -> history, through the real routes and real
repositories"""
import json

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api.routes import (
    cart_endpoints,
    checkout_endpoints,
    customer_endpoints,
    order_endpoints,
)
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

RESTAURANT_SEED = [
    {
        "id": 1,
        "Name": "Waterfront Wines",
        "Cuisine": "Farm-to-Table",
        "Address": "1180 Sunset Dr #104, Kelowna, BC",
        "Hours": "5:00 PM - 10:00 PM",
        "Photos": [],
        "menu": [
            {"Name": "Grilled Salmon", "Price": 32.0, "Availability": True},
            {"Name": "Beef Tenderloin", "Price": 42.0, "Availability": True},
            {"Name": "Duck Confit", "Price": 36.0, "Availability": False},
        ],
    },
    {
        "id": 2,
        "Name": "Bohemian Cafe",
        "Cuisine": "Breakfast & Brunch",
        "Address": "572 Bernard Ave, Kelowna, BC",
        "Hours": "7:00 AM - 2:30 PM",
        "Photos": [],
        "menu": [{"Name": "French Toast", "Price": 16.0, "Availability": True}],
    },
]
#   cart_endpoints.cart needs attributes cart_repo res_repo customer_repo
#   checkout_endpoints.checkout needs attributes cart_repo history_repo customer_repo res_repo

@pytest.fixture(autouse=True)
def data_files(tmp_path, monkeypatch):
    """Give every test fresh temp copies of the four JSON files and point every
    repository at them"""
    files = {
        name: tmp_path / f"{name}.json"
        for name in ("cart", "history", "customers", "restaurants", "orders")
    }
    files["cart"].write_text("[]")
    files["history"].write_text("[]")
    files["orders"].write_text(json.dumps({"orders": []}))
    files["customers"].write_text(json.dumps(CUSTOMER_SEED))
    files["restaurants"].write_text(json.dumps(RESTAURANT_SEED))

    cart_service = cart_endpoints.cart
    checkout_service = checkout_endpoints.checkout
    targets = [
        (cart_service.cart_repo, "cart"),
        (cart_service.res_repo, "restaurants"),
        (cart_service.customer_repo, "customers"),
        (checkout_service.cart_repo, "cart"),
        (checkout_service.history_repo, "history"),
        (checkout_service.order_repo, "orders"),
        (checkout_service.customer_repo, "customers"),
        (checkout_service.res_repo, "restaurants"),
        (customer_endpoints.customer.repo, "customers"),
        (order_endpoints.order.order_repo, "orders"),
        (order_endpoints.order.customer_repo, "customers"),
    ]
    for repo, name in targets:
        monkeypatch.setattr(repo, "file_path", files[name])
    return files

def add_to_cart(client, cId=1, restaurantId=1, Name="Grilled Salmon", quantity=2):
    return client.post(
        "/cart/me/items",
        json={"restaurantId": restaurantId, "Name": Name, "quantity": quantity},
        headers=login(cId),
    )

def checkout(client, cId=1, paymentMethod="credit"):
    # cId stays in the body because checkout_request_model still requires it,
    # but the order is placed for the customer in the token
    return client.post(
        "/checkout/",
        json={"cId": cId, "paymentMethod": paymentMethod},
        headers=login(cId),
    )

def read(path):
    return json.loads(path.read_text())

def edit_restaurants(path, change): # helper to edit the restaurants.json file in place
    restaurants = read(path)
    change(restaurants)
    path.write_text(json.dumps(restaurants))

def test_full_flow_cart_to_checkout_to_history(data_files):
    add_to_cart(client, Name="Grilled Salmon", quantity=2)
    add_to_cart(client, Name="Beef Tenderloin", quantity=1)
    assert client.get("/cart/me", headers=login(1)).json()["total"] == 106.0
    response = checkout(client)
    assert response.status_code == 201
    order = response.json()
    assert order["orderId"] == 1
    assert order["cId"] == 1
    assert order["restaurantId"] == 1
    assert order["total"] == 106.0
    assert order["status"] == "placed"
    assert len(order["items"]) == 2
    assert client.get("/cart/me", headers=login(1)).status_code == 404   # cart was cleared
    history = client.get("/checkout/history/me", headers=login(1))
    assert history.status_code == 200
    assert history.json() == []
    assert order["active"] is True
    assert read(data_files["orders"])["orders"] == [order]

def test_second_order_gets_the_next_id(data_files):
    # orderRepo.add_order sets orderId = last orderId + 1. Both orders stay in
    # the orders file. Checkout does not copy them into order history.
    add_to_cart(client)
    first = checkout(client).json()
    add_to_cart(client, Name="Beef Tenderloin", quantity=1)
    second = checkout(client).json()

    assert (first["orderId"], second["orderId"]) == (1, 2)
    assert client.get("/checkout/history/me", headers=login(1)).json() == []
    assert [order["orderId"] for order in read(data_files["orders"])["orders"]] == [1, 2]


def test_customer_can_view_only_their_own_active_and_historical_orders(data_files):
    add_to_cart(client)
    active_order = checkout(client).json()
    headers = login(1)

    active_response = client.get(
        f"/order/{active_order['orderId']}",
        headers=headers,
    )
    assert active_response.status_code == 200
    assert active_response.json() == active_order

    historical_order = {
        **active_order,
        "orderId": 99,
        "status": "completed",
        "active": False,
    }
    order_endpoints.order.customer_repo.add_order(historical_order)
    history_response = client.get("/order/99", headers=headers)
    assert history_response.status_code == 200
    assert history_response.json() == historical_order

    assert client.get(f"/order/{active_order['orderId']}").status_code == 401
    assert client.get(
        f"/order/{active_order['orderId']}",
        headers=login(3),
    ).status_code == 404


def test_can_order_from_another_restaurant_after_checkout():
    add_to_cart(client, restaurantId=1)
    checkout(client)
    response = add_to_cart(client, restaurantId=2, Name="French Toast", quantity=1)
    assert response.status_code == 201
    assert response.json()["restaurantId"] == 2

def test_customers_have_separate_carts_and_histories(data_files):
    # Sams cart must still be there after Jane checks out
    add_to_cart(client, cId=1, Name="Grilled Salmon", quantity=1)
    add_to_cart(client, cId=3, restaurantId=2, Name="French Toast", quantity=2)

    checkout(client, cId=1)
    assert client.get("/cart/me", headers=login(3)).status_code == 200       # Sam's cart untouched
    assert client.get("/checkout/history/me", headers=login(3)).json() == []

    checkout(client, cId=3)
    assert client.get("/checkout/history/me", headers=login(1)).json() == []
    assert client.get("/checkout/history/me", headers=login(3)).json() == []
    orders = read(data_files["orders"])["orders"]
    jane = [order for order in orders if order["cId"] == 1]
    sam = [order for order in orders if order["cId"] == 3]
    assert jane[0]["total"] == 32.0
    assert sam[0]["total"] == 32.0
    assert sam[0]["restaurantId"] == 2

# ---------- refused checkouts must change nothing ----------
def test_checkout_with_no_cart_returns_400_and_writes_nothing(data_files):
    #runs a 400 error and history should be empty
    response = checkout(client)
    assert response.status_code == 400
    assert read(data_files["history"]) == []

def test_checkout_invalid_body_returns_422():
    #   checkout_request_model requires cId and a non empty
    #   paymentMethod and FastAPI returns 422 when they are missing or empty
    assert client.post("/checkout/", json={"cId": 1}, headers=login(1)).status_code == 422
    assert client.post("/checkout/", json={"paymentMethod": "credit"}, headers=login(1)).status_code == 422
    assert client.post("/checkout/", json={"cId": 1, "paymentMethod": ""}, headers=login(1)).status_code == 422

def test_price_change_after_adding_is_applied_at_checkout(data_files):
    #   The test changes Grilled Salmon from 32.0 to 35.0 after it was added
    #   order must use the NEW price 2 x 35.0 = 70.0
    add_to_cart(client, Name="Grilled Salmon", quantity=2)

    def raise_price(restaurants):
        restaurants[0]["menu"][0]["Price"] = 35.0

    edit_restaurants(data_files["restaurants"], raise_price)

    order = checkout(client).json()
    assert order["items"][0]["Price"] == 35.0
    assert order["total"] == 70.0

# ---------- history endpoint ----------
def test_history_for_customer_with_no_orders_is_an_empty_list():
    response = client.get("/checkout/history/me", headers=login(1))
    assert response.status_code == 200
    assert response.json() == []

def test_history_for_unknown_customer_returns_404(data_files):
    headers = login(1)
    data_files["customers"].write_text("[]")   # the account no longer exists
    assert client.get("/checkout/history/me", headers=headers).status_code == 404

# ---------- authentication ----------
def test_checkout_requires_login():
    response = client.post("/checkout/", json={"cId": 1, "paymentMethod": "credit"})
    assert response.status_code == 401

def test_history_requires_login():
    assert client.get("/checkout/history/me").status_code == 401

def test_history_rejects_unknown_token():
    response = client.get("/checkout/history/me", headers={"Authorization": "Bearer not-a-real-token"})
    assert response.status_code == 401