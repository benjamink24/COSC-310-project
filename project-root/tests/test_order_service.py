"""Unit tests for orderService: active lists, cancel, and status updates."""
import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.repositories.customer_repo import customerRepo
from app.repositories.order_repo import orderRepo
from app.repositories.restaurant_repo import resRepo
from app.services.order_service import orderService


CUSTOMERS = [
    {"cId": 1, "firstName": "Jane", "active": True, "orderHistory": []},
    {"cId": 3, "firstName": "Sam", "active": True, "orderHistory": []},
]

RESTAURANTS = [
    {"id": 1, "Name": "Waterfront Wines", "active": True},
    {"id": 2, "Name": "Bohemian Cafe", "active": True},
]


def placed_order(**overrides):
    order = {
        "cId": 1,
        "restaurantId": 1,
        "items": [{"Name": "Grilled Salmon", "Price": 32.0, "quantity": 1}],
        "total": 32.0,
        "paymentMethod": "credit",
        "status": "placed",
        "active": True,
        "timestamp": "2026-12-02T12:00:00",
    }
    order.update(overrides)
    return order


@pytest.fixture
def repos(tmp_path):
    files = {
        name: tmp_path / f"{name}.json"
        for name in ("orders", "customers", "restaurants")
    }
    files["orders"].write_text(json.dumps({"orders": []}))
    files["customers"].write_text(json.dumps(CUSTOMERS))
    files["restaurants"].write_text(json.dumps(RESTAURANTS))
    return SimpleNamespace(
        orders=orderRepo(files["orders"]),
        customer=customerRepo(files["customers"]),
        res=resRepo(files["restaurants"]),
    )


@pytest.fixture
def service(repos):
    return orderService(
        customer_repo=repos.customer,
        res_repo=repos.res,
        order_repo=repos.orders,
    )


def test_active_orders_are_listed_for_the_customer_and_restaurant(service, repos):
    own = repos.orders.add_order(placed_order())
    repos.orders.add_order(placed_order(cId=3))
    repos.orders.add_order(placed_order(restaurantId=2))

    customer_orders = service.view_orders_customers({"cId": 1})
    restaurant_orders = service.view_orders_restaurants({"restaurantId": 1})

    assert [order["orderId"] for order in customer_orders] == [own["orderId"], 3]
    assert all(order["cId"] == 1 for order in customer_orders)
    assert [order["orderId"] for order in restaurant_orders] == [own["orderId"], 2]
    assert all(order["restaurantId"] == 1 for order in restaurant_orders)


def test_inactive_orders_are_left_out_of_both_lists(service, repos):
    active = placed_order()
    inactive = placed_order(active=False)
    missing_active = placed_order()
    missing_active.pop("active")
    repos.orders.save_all({
        "orders": [
            {**active, "orderId": 1},
            {**inactive, "orderId": 2},
            {**missing_active, "orderId": 3},
        ]
    })

    listed = service.view_orders_customers({"cId": 1})
    assert [order["orderId"] for order in listed] == [1]
    assert service.view_orders_restaurants({"restaurantId": 1}) == listed


def test_cancel_removes_the_order_and_copies_it_to_customer_history(service, repos):
    saved = repos.orders.add_order(placed_order())
    request = {
        "orderId": saved["orderId"],
        "cId": 1,
        "restaurantId": 1,
        "status": saved["status"],
        "active": True,
        "timestamp": saved["timestamp"],
    }

    canceled = service.cancel_order(request, {"cId": 1})

    assert canceled["orderId"] == saved["orderId"]
    assert repos.orders.get_order_by_id(saved["orderId"]) is None
    history = repos.customer.get_orders_by_cId(1)
    assert len(history) == 1
    assert history[0]["status"] == "canceled"
    assert history[0]["active"] is False


def test_cancel_rejects_a_different_customer(service, repos):
    saved = repos.orders.add_order(placed_order())

    with pytest.raises(HTTPException) as error:
        service.cancel_order(
            {
                "orderId": saved["orderId"],
                "cId": 1,
                "restaurantId": 1,
                "status": "placed",
                "active": True,
                "timestamp": saved["timestamp"],
            },
            {"cId": 3},
        )

    assert error.value.status_code == 403
    assert repos.orders.get_order_by_id(saved["orderId"])["status"] == "placed"
    assert repos.customer.get_orders_by_cId(1) == []


def test_placed_order_can_be_marked_preparing(service, repos):
    saved = repos.orders.add_order(placed_order())

    updated = service.update_order(
        {
            "orderId": saved["orderId"],
            "restaurantId": 1,
            "status": "preparing",
            "active": True,
            "timestamp": saved["timestamp"],
        },
        {"restaurantId": 1},
    )

    assert updated["status"] == "preparing"
    assert updated["active"] is True
    assert repos.orders.get_order_by_id(saved["orderId"])["status"] == "preparing"
    assert repos.customer.get_orders_by_cId(1) == []


def test_update_rejects_a_status_other_than_preparing_from_placed(service, repos):
    saved = repos.orders.add_order(placed_order())

    with pytest.raises(HTTPException) as error:
        service.update_order(
            {
                "orderId": saved["orderId"],
                "restaurantId": 1,
                "status": "ready for delivery",
                "active": True,
                "timestamp": saved["timestamp"],
            },
            {"restaurantId": 1},
        )

    assert error.value.status_code == 409
    assert repos.orders.get_order_by_id(saved["orderId"])["status"] == "placed"


def test_status_update_rejects_a_different_restaurant(service, repos):
    saved = repos.orders.add_order(placed_order())

    with pytest.raises(HTTPException) as error:
        service.update_order(
            {
                "orderId": saved["orderId"],
                "restaurantId": 1,
                "status": "preparing",
                "active": True,
                "timestamp": saved["timestamp"],
            },
            {"restaurantId": 2},
        )

    assert error.value.status_code == 403
    assert repos.orders.get_order_by_id(saved["orderId"])["status"] == "placed"

def test_cancel_order_status_check(service, repos):
    saved = repos.orders.add_order(placed_order())
    updated = service.update_order(
            {
                "orderId": saved["orderId"],
                "restaurantId": 1,
                "status": "preparing",
                "active": True,
                "timestamp": saved["timestamp"],
            },
            {"restaurantId": 1},
        )
   

    with pytest.raises(HTTPException) as error:
        service.cancel_order(updated, {"cId": 1})
    assert error.value.status_code == 400
    assert repos.orders.get_order_by_id(updated["orderId"])["status"] == "preparing"
