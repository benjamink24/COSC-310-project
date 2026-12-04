import threading
from datetime import datetime, timezone

from app.repositories.customer_repo import customerRepo
from app.repositories.delivery_repo import deliveryRepo
from app.repositories.order_repo import orderRepo
from app.schemas.delivery import delivery_driver_response_model, delivery_model

READY_FOR_DELIVERY = "ready for delivery"
CLOSED_ORDER_STATUSES = {"canceled", "cancelled", "completed", "delivered"}

DELIVERY_STATUS_PENDING = "pending"
FINISHED_DELIVERY_STATUSES = {"delivered", "completed", "canceled", "cancelled"}

DELIVERY_STATUS_DELIVERED = "delivered"
DELIVERY_STATUS_CANCELLED = "cancelled"
CANCELLED_DELIVERY_STATUSES = {"canceled", "cancelled"}
DELIVERED_DELIVERY_STATUSES = {"delivered", "completed"}

def _normalize_status(status) -> str:
    return " ".join(str(status or "").replace("_", " ").replace("-", " ").lower().split())

def _status_category(status: str | None) -> str:
    normalized = _normalize_status(status)
    if normalized in DELIVERED_DELIVERY_STATUSES:
        return DELIVERY_STATUS_DELIVERED
    if normalized in CANCELLED_DELIVERY_STATUSES:
        return DELIVERY_STATUS_CANCELLED
    return "active"

class DeliveryNotFoundError(Exception):
    pass

class DeliveryForbiddenError(Exception):
    pass

class OrderNotFoundError(Exception):
    pass

class DeliveryNotEligibleError(Exception):
    pass

class ActiveDeliveryExistsError(DeliveryNotEligibleError):
    pass

class deliveryService:
    def __init__(
        self,
        repo: deliveryRepo | None = None,
        order_repo: orderRepo | None = None,
        customer_repo: customerRepo | None = None,
    ) -> None:
        self.repo = repo or deliveryRepo()
        self.order_repo = order_repo or orderRepo()
        self.customer_repo = customer_repo or customerRepo()
        self._create_lock = threading.Lock()

    def create_delivery(self, order_id: int, restaurant_id: int) -> delivery_model:
        order = self.order_repo.get_order_by_id(order_id)
        if order is None:
            self._raise_for_missing_order(order_id, restaurant_id)

        # Ownership is checked before eligibility so that a restaurant cannot
        # learn the status of another restaurant's orders.
        if str(order.get("restaurantId")) != str(restaurant_id):
            raise DeliveryForbiddenError("Not authorized to create a delivery for this order")

        self._require_eligible_order(order)

        with self._create_lock:
            active = self._find_active_delivery(order_id)
            if active is not None:
                raise ActiveDeliveryExistsError(
                    f"Order {order_id} already has an active delivery (delivery {active.get('deliveryId')})"
                )
            now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            record = self.repo.add_delivery(
                {
                    "orderId": order["orderId"],
                    "restaurantId": order["restaurantId"],
                    "cId": order["cId"],
                    "driverName": None,
                    "status": DELIVERY_STATUS_PENDING,
                    "createdAt": now,
                    "updatedAt": now,
                    "completedAt": None,
                }
            )
        return delivery_model(**record)

    def _raise_for_missing_order(self, order_id: int, restaurant_id: int) -> None:
        # Cancelled and completed orders leave orders.json for the customer's
        # history; look there so they get a 409 instead of a vague 404.
        closed = self._find_closed_order(order_id, restaurant_id)
        if closed is not None:
            raise DeliveryNotEligibleError(
                f"Order {order_id} is {closed.get('status')} and cannot have a delivery created"
            )
        raise OrderNotFoundError(f"Order {order_id} not found")

    def _find_closed_order(self, order_id: int, restaurant_id: int) -> dict | None:
        for customer in self.customer_repo.get_all_customers():
            for past_order in customer.get("orderHistory") or []:
                if (
                    str(past_order.get("orderId")) == str(order_id)
                    and str(past_order.get("restaurantId")) == str(restaurant_id)
                ):
                    return past_order
        return None

    @staticmethod
    def _require_eligible_order(order: dict) -> None:
        status = _normalize_status(order.get("status"))
        if status in CLOSED_ORDER_STATUSES:
            raise DeliveryNotEligibleError(
                f"Order {order.get('orderId')} is {order.get('status')} and cannot have a delivery created"
            )
        if order.get("active") is False:
            raise DeliveryNotEligibleError(
                f"Order {order.get('orderId')} is no longer active and cannot have a delivery created"
            )
        if status != READY_FOR_DELIVERY:
            raise DeliveryNotEligibleError(
                f"Order {order.get('orderId')} is '{order.get('status')}'; "
                "a delivery can only be created once the order is ready for delivery"
            )

    def _find_active_delivery(self, order_id: int) -> dict | None:
        for record in self.repo.get_deliveries_by_order_id(order_id):
            if (
                record.get("completedAt") is None
                and _normalize_status(record.get("status")) not in FINISHED_DELIVERY_STATUSES
            ):
                return record
        return None

    def get_driver_info(self, delivery_id: int, customer_id: int) -> delivery_driver_response_model:
        record = self.repo.get_delivery_by_id(delivery_id)
        if record is None:
            raise DeliveryNotFoundError(f"Delivery {delivery_id} not found")

        delivery = delivery_model(**record)
        if delivery.cId != customer_id:
            raise DeliveryForbiddenError("Not authorized to view this delivery")
        assigned_name = delivery.driverName.strip() if delivery.driverName else None
        is_assigned = bool(assigned_name)
        return delivery_driver_response_model(
            deliveryId=delivery.deliveryId,
            orderId=delivery.orderId,
            isAssigned=is_assigned,
            driverName=assigned_name if is_assigned else None,
            status=delivery.status,
        )

    def get_delivery_status(self, delivery_id: int, customer_id: int) -> dict:
        record = self.repo.get_delivery_by_id(delivery_id)
        if record is None:
            raise DeliveryNotFoundError(f"Delivery {delivery_id} not found")

        delivery = delivery_model(**record)
        if str(delivery.cId) != str(customer_id):
            raise DeliveryForbiddenError("Not authorized to view this delivery")

        return {
            "deliveryId": delivery.deliveryId,
            "orderId": delivery.orderId,
            "status": delivery.status,
            "category": _status_category(delivery.status),
            "driverName": delivery.driverName,
            "createdAt": delivery.createdAt,
            "updatedAt": delivery.updatedAt,
            "completedAt": delivery.completedAt,
        }