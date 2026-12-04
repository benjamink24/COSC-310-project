"""Unit tests for deliveryService: real repositories on temp JSON files, no HTTP."""
import json
from types import SimpleNamespace

import pytest

from app.repositories.delivery_repo import deliveryRepo
from app.schemas.delivery import delivery_driver_response_model
from app.services.delivery_service import (
    DeliveryForbiddenError,
    DeliveryNotFoundError,
    deliveryService,
)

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


@pytest.fixture
def repos(tmp_path):
    files = {name: tmp_path / f"{name}.json" for name in ("deliveries",)}
    files["deliveries"].write_text(json.dumps(DELIVERIES_SEED))
    return SimpleNamespace(
        delivery=deliveryRepo(files["deliveries"]),
    )


@pytest.fixture
def service(repos):
    return deliveryService(repo=repos.delivery)


# ---------- get_driver_info ----------
def test_get_driver_info_returns_driver_when_assigned(service):
    result = service.get_driver_info(delivery_id=101, customer_id=1)

    assert isinstance(result, delivery_driver_response_model)
    assert result.deliveryId == 101
    assert result.orderId == 501
    assert result.isAssigned is True
    assert result.driverName == "Jordan Rivera"
    assert result.status == "out_for_delivery"


def test_get_driver_info_indicates_unassigned_when_driver_is_none(service):
    result = service.get_driver_info(delivery_id=102, customer_id=1)

    assert result.deliveryId == 102
    assert result.orderId == 502
    assert result.isAssigned is False
    assert result.driverName is None
    assert result.status == "pending"


def test_get_driver_info_for_another_customer_raises_forbidden(service):
    with pytest.raises(DeliveryForbiddenError):
        service.get_driver_info(delivery_id=103, customer_id=1)


def test_get_driver_info_for_missing_delivery_raises_not_found(service):
    with pytest.raises(DeliveryNotFoundError):
        service.get_driver_info(delivery_id=999, customer_id=1)

def test_get_delivery_status_active_category(service):
    result = service.get_delivery_status(delivery_id=101, customer_id=1)
    assert result["status"] == "out_for_delivery"
    assert result["category"] == "active"
    assert result["completedAt"] is None


def test_get_delivery_status_delivered_category(service, repos):
    repos.delivery.update_delivery(
        101,
        {
            "status": "delivered",
            "updatedAt": "2026-12-03T18:00:00Z",
            "completedAt": "2026-12-03T18:00:00Z",
        },
    )
    result = service.get_delivery_status(delivery_id=101, customer_id=1)
    assert result["status"] == "delivered"
    assert result["category"] == "delivered"
    assert result["completedAt"] == "2026-12-03T18:00:00Z"


def test_get_delivery_status_cancelled_category(service, repos):
    repos.delivery.update_delivery(102, {"status": "cancelled"})
    result = service.get_delivery_status(delivery_id=102, customer_id=1)
    assert result["status"] == "cancelled"
    assert result["category"] == "cancelled"


def test_get_delivery_status_other_customer_raises_forbidden(service):
    with pytest.raises(DeliveryForbiddenError):
        service.get_delivery_status(delivery_id=103, customer_id=1)


def test_get_delivery_status_missing_raises_not_found(service):
    with pytest.raises(DeliveryNotFoundError):
        service.get_delivery_status(delivery_id=999, customer_id=1)