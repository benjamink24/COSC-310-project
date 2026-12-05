"""Unit tests for reportService using temporary order and restaurant files."""
import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.repositories.order_repo import orderRepo
from app.repositories.restaurant_repo import resRepo
from app.services.report_service import reportService

RESTAURANTS = [
    {
        "id": 1,
        "Name": "Waterfront Wines",
        "active": True,
        "menu": [
            {"Name": "Grilled Salmon", "Price": 32.0, "Availability": True, "sales": 0},
            {"Name": "Beef Tenderloin", "Price": 42.0, "Availability": True, "sales": 1},
        ],
        "report": {
            "revenue": 10.0,
            "highest_sales": None,
            "status": {
                "placed": 0,
                "preparing": 0,
                "out for delivery": 0,
                "completed": 1,
                "canceled": 2,
            },
        },
    },
    {
        "id": 2,
        "Name": "Bohemian Cafe",
        "active": True,
        "menu": [
            {"Name": "French Toast", "Price": 16.0, "Availability": True, "sales": 0},
        ],
        "report": {
            "revenue": 0,
            "highest_sales": None,
            "status": {
                "placed": 0,
                "preparing": 0,
                "out for delivery": 0,
                "completed": 0,
                "canceled": 0,
            },
        },
    },
]


def order(order_id, status, restaurant_id=1, name="Grilled Salmon", price=32.0, quantity=1):
    return {
        "orderId": order_id,
        "cId": 1,
        "restaurantId": restaurant_id,
        "items": [{"Name": name, "Price": price, "quantity": quantity}],
        "total": round(price * quantity, 2),
        "paymentMethod": "credit",
        "status": status,
        "active": status not in ("completed", "canceled"),
        "timestamp": "2026-12-02T12:00:00",
    }


@pytest.fixture
def repos(tmp_path):
    files = {
        "orders": tmp_path / "orders.json",
        "restaurants": tmp_path / "restaurants.json",
    }
    files["orders"].write_text(json.dumps({"orders": []}))
    files["restaurants"].write_text(json.dumps(RESTAURANTS))
    return SimpleNamespace(
        orders=orderRepo(files["orders"]),
        res=resRepo(files["restaurants"]),
    )


@pytest.fixture
def service(repos):
    return reportService(res_repo=repos.res, order_repo=repos.orders)


def save_orders(repos, orders):
    repos.orders.save_all({"orders": orders})


def test_get_report_returns_the_stored_report(service):
    report = service.get_report(1)
    assert report["revenue"] == 10.0
    assert report["status"]["completed"] == 1
    assert report["status"]["canceled"] == 2


def test_status_change_counts_saved_orders_and_leaves_sales_alone(service, repos):
    save_orders(repos, [
        order(1, "placed"),
        order(2, "preparing"),
        order(3, "out for delivery"),
        order(4, "placed", restaurant_id=2, name="French Toast", price=16.0),
    ])

    report = service.update_report(order(2, "preparing"))

    assert report["status"] == {
        "placed": 1,
        "preparing": 1,
        "ready for delivery": 0,
        "out for delivery": 1,
        "completed": 1,
        "canceled": 2,
    }
    assert report["revenue"] == 10.0
    assert report["highest_sales"] is None
    assert service.get_report(1)["status"] == report["status"]
    menu = repos.res.get_menu_items(1, "Grilled Salmon")
    assert menu["sales"] == 0


def test_completed_order_adds_sales_and_revenue(service, repos):
    save_orders(repos, [order(2, "placed", name="Beef Tenderloin", price=42.0)])
    completed = order(1, "completed", quantity=2)

    report = service.update_report(completed)

    salmon = repos.res.get_menu_items(1, "Grilled Salmon")
    tenderloin = repos.res.get_menu_items(1, "Beef Tenderloin")
    assert salmon["sales"] == 2
    assert tenderloin["sales"] == 1
    assert report["revenue"] == 74.0
    assert report["highest_sales"]["Name"] == "Grilled Salmon"
    assert report["highest_sales"]["sales"] == 2
    assert report["status"]["placed"] == 1
    assert report["status"]["completed"] == 2
    assert report["status"]["canceled"] == 2


def test_completed_revenue_and_sales_accumulate(service, repos):
    service.update_report(order(1, "completed", quantity=2))
    report = service.update_report(order(2, "Completed", name="Beef Tenderloin", price=42.0, quantity=3))

    assert repos.res.get_menu_items(1, "Grilled Salmon")["sales"] == 2
    assert repos.res.get_menu_items(1, "Beef Tenderloin")["sales"] == 4
    assert report["revenue"] == 200.0
    assert report["highest_sales"]["Name"] == "Beef Tenderloin"
    assert report["status"]["completed"] == 3


def test_canceled_order_increments_canceled_without_changing_sales(service, repos):
    save_orders(repos, [order(2, "placed")])

    report = service.update_report(order(1, "canceled", quantity=4))

    assert report["status"]["canceled"] == 3
    assert report["status"]["completed"] == 1
    assert report["status"]["placed"] == 1
    assert report["revenue"] == 10.0
    assert repos.res.get_menu_items(1, "Grilled Salmon")["sales"] == 0


def test_counts_ignore_another_restaurants_orders(service, repos):
    save_orders(repos, [
        order(1, "placed", restaurant_id=2, name="French Toast", price=16.0),
        order(2, "preparing", restaurant_id=2, name="French Toast", price=16.0),
    ])

    report = service.update_report(order(2, "preparing", restaurant_id=2, name="French Toast", price=16.0))

    assert report["status"]["placed"] == 1
    assert report["status"]["preparing"] == 1
    assert service.get_report(1)["status"]["placed"] == 0


def test_completed_order_for_a_missing_menu_item_raises_404(service, repos):
    missing = order(1, "completed", name="Duck Confit", price=36.0)

    with pytest.raises(HTTPException) as error:
        service.update_report(missing)

    assert error.value.status_code == 404
    assert "Duck Confit" in error.value.detail
    assert service.get_report(1)["revenue"] == 10.0
    assert repos.res.get_menu_items(1, "Grilled Salmon")["sales"] == 0


def test_revenue_for_one_order_is_rounded_to_cents(service):
    items = [{"Name": "Cookie", "Price": 0.1, "quantity": 3}]
    assert service.get_revenue(items) == 0.3
