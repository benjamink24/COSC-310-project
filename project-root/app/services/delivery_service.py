import threading
from datetime import datetime, timezone

from app.repositories.customer_repo import customerRepo
from app.repositories.delivery_repo import deliveryRepo
from app.repositories.driver_repo import driverRepo
from app.repositories.order_repo import orderRepo

from app.repositories.restaurant_repo import resRepo
from app.schemas.delivery import (
    available_driver_model,
    delivery_driver_response_model,
    delivery_model,
    eligible_delivery_model,
)
from app.services.report_service import reportService


READY_FOR_DELIVERY = "ready for delivery"
ORDER_STATUS_OUT_FOR_DELIVERY = "out for delivery"
ORDER_STATUS_COMPLETED = "completed"
CLOSED_ORDER_STATUSES = {"canceled", "cancelled", "completed", "delivered"}

DELIVERY_STATUS_PENDING = "pending"          # created, no driver yet
DELIVERY_STATUS_ASSIGNED = "assigned"        # a driver has been picked, not on the road yet
DELIVERY_STATUS_DISPATCHED = "out for delivery"
DELIVERY_STATUS_DELIVERED = "delivered"
FINISHED_DELIVERY_STATUSES = {"delivered", "completed", "canceled", "cancelled"}
# a driver can still be (re)assigned until the delivery is on the road
REASSIGNABLE_DELIVERY_STATUSES = {DELIVERY_STATUS_PENDING, DELIVERY_STATUS_ASSIGNED}
DELIVERY_STATUS_CANCELLED = "cancelled"
CANCELLED_DELIVERY_STATUSES = {"canceled", "cancelled"}
DELIVERED_DELIVERY_STATUSES = {"delivered", "completed"}

def _normalize_status(status) -> str:
    return " ".join(str(status or "").replace("_", " ").replace("-", " ").lower().split())


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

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

class DriverNotFoundError(Exception):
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
        driver_repo: driverRepo | None = None,
        res_repo: resRepo | None = None,
        report_service: reportService | None = None,
    ) -> None:
        self.repo = repo or deliveryRepo()
        self.order_repo = order_repo or orderRepo()
        self.customer_repo = customer_repo or customerRepo()
        self.driver_repo = driver_repo or driverRepo()
        self.res_repo = res_repo or resRepo()
        self.report_service = report_service or reportService(
            res_repo=self.res_repo,
            order_repo=self.order_repo,
        )
        self._create_lock = threading.Lock()
        self._complete_lock = threading.Lock()
        # guards assign + dispatch so a driver cannot be swapped while the delivery is being picked up
        self._state_lock = threading.Lock()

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
            now = _now()
            record = self.repo.add_delivery(
                {
                    "orderId": order["orderId"],
                    "restaurantId": order["restaurantId"],
                    "cId": order["cId"],
                    "dId": None,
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

    # ---------- assign a driver (restaurant owner) ----------
    def assign_driver(self, delivery_id: int, driver_id: int, restaurant_id: int) -> delivery_model:
        with self._state_lock:
            record = self.repo.get_delivery_by_id(delivery_id)
            if record is None:
                raise DeliveryNotFoundError(f"Delivery {delivery_id} not found")

            # ownership before status, same reasoning as create_delivery
            if str(record.get("restaurantId")) != str(restaurant_id):
                raise DeliveryForbiddenError("Not authorized to assign a driver to this delivery")

            status = _normalize_status(record.get("status"))
            if status not in REASSIGNABLE_DELIVERY_STATUSES:
                raise DeliveryNotEligibleError(
                    f"Delivery {delivery_id} is '{record.get('status')}'; "
                    "a driver can only be assigned before the delivery is out for delivery"
                )

            order = self.order_repo.get_order_by_id(record["orderId"])
            if order is None:
                raise DeliveryNotEligibleError(
                    f"Order {record['orderId']} is no longer active and cannot be assigned"
                )
            if str(order.get("restaurantId")) != str(restaurant_id):
                raise DeliveryForbiddenError(
                    "Not authorized to assign a driver to this order"
                )
            self._require_eligible_order(order)

            driver = self.driver_repo.get_drivers_by_id(driver_id)
            if driver is None or driver.get("active", True) is False:
                raise DriverNotFoundError(f"Driver {driver_id} not found")
            if self._driver_has_active_delivery(driver_id, excluding_delivery_id=delivery_id):
                raise DeliveryNotEligibleError(
                    f"Driver {driver_id} is already assigned to an active delivery"
                )

            updated = self.repo.update_delivery(
                delivery_id,
                {
                    "dId": driver["dId"],
                    "driverName": self._display_name(driver),
                    "status": DELIVERY_STATUS_ASSIGNED,
                    "updatedAt": _now(),
                },
            )
        return delivery_model(**updated)

    @staticmethod
    def _display_name(driver: dict) -> str:
        return " ".join(f"{driver.get('firstName', '')} {driver.get('lastName', '')}".split())

    # ---------- out for delivery (assigned driver) ----------
    def dispatch_delivery(self, delivery_id: int, driver_id: int) -> delivery_model:
        """The assigned driver picks the order up: delivery and order both become 'out for delivery'."""
        with self._state_lock:
            record = self.repo.get_delivery_by_id(delivery_id)
            if record is None:
                raise DeliveryNotFoundError(f"Delivery {delivery_id} not found")

            # assignment before status so a driver cannot probe someone else's deliveries
            if not self._is_assigned_to(record, driver_id):
                raise DeliveryForbiddenError("Not authorized to dispatch this delivery")

            status = _normalize_status(record.get("status"))
            if status == DELIVERY_STATUS_DISPATCHED:
                raise DeliveryNotEligibleError(f"Delivery {delivery_id} is already out for delivery")
            if status in FINISHED_DELIVERY_STATUSES:
                raise DeliveryNotEligibleError(f"Delivery {delivery_id} is already {record.get('status')}")
            if status != DELIVERY_STATUS_ASSIGNED:
                raise DeliveryNotEligibleError(
                    f"Delivery {delivery_id} is '{record.get('status')}'; "
                    "it must be assigned to a driver before it can go out for delivery"
                )

            order = self.order_repo.get_order_by_id(record["orderId"])
            if order is None:
                raise DeliveryNotEligibleError(
                    f"Order {record['orderId']} is no longer active and cannot go out for delivery"
                )

            updated = self.repo.update_delivery(
                delivery_id,
                {"status": DELIVERY_STATUS_DISPATCHED, "updatedAt": _now()},
            )
            try:
                synced = self.order_repo.update(
                    record["orderId"], {"status": ORDER_STATUS_OUT_FOR_DELIVERY}
                )
                if synced is None:
                    raise OrderNotFoundError(f"Order {record['orderId']} not found")
                self.report_service.update_report(synced)
            except Exception:
                # keep the two files consistent: undo the delivery and order changes
                self.repo.update_delivery(
                    delivery_id,
                    {key: record.get(key) for key in ("status", "updatedAt")},
                )
                self.order_repo.update(record["orderId"], {"status": order.get("status")})
                raise
        return delivery_model(**updated)

    # ---------- delivery complete (assigned driver) ----------
    def complete_delivery(self, delivery_id: int, driver_id: int) -> delivery_model:
        with self._complete_lock:
            record = self.repo.get_delivery_by_id(delivery_id)
            if record is None:
                raise DeliveryNotFoundError(f"Delivery {delivery_id} not found")

            # Assignment is checked before status so a driver cannot probe
            # the state of deliveries that belong to someone else.
            if not self._is_assigned_to(record, driver_id):
                raise DeliveryForbiddenError("Not authorized to complete this delivery")

            status = _normalize_status(record.get("status"))
            if status in {DELIVERY_STATUS_DELIVERED, "completed"}:
                raise DeliveryNotEligibleError(f"Delivery {delivery_id} is already completed")
            if status != DELIVERY_STATUS_DISPATCHED:
                raise DeliveryNotEligibleError(
                    f"Delivery {delivery_id} is '{record.get('status')}'; "
                    "it must be dispatched before it can be completed"
                )

            now = _now()
            updated = self.repo.update_delivery(
                delivery_id,
                {"status": DELIVERY_STATUS_DELIVERED, "updatedAt": now, "completedAt": now},
            )
            try:
                self._sync_order_as_delivered(record)
            except Exception:
                # keep the two files consistent: undo the delivery change
                self.repo.update_delivery(
                    delivery_id,
                    {key: record.get(key) for key in ("status", "updatedAt", "completedAt")},
                )
                raise
        return delivery_model(**updated)

    def _is_assigned_to(self, record: dict, driver_id: int) -> bool:
        if "dId" in record and record["dId"] is not None:
            return str(record["dId"]) == str(driver_id)
        # Legacy records only stored the driver's name. Name matching is a
        # fallback for those rows only (new assignments always write dId), and
        # it only counts when exactly one driver has that name. If two drivers
        # share it we cannot tell whose delivery it is, so nobody gets it.
        if "dId" in record:
            return False
        assigned = " ".join(str(record.get("driverName") or "").split()).casefold()
        if not assigned:
            return False
        matches = [
            d for d in self.driver_repo.get_all_drivers()
            if self._display_name(d).casefold() == assigned
        ]
        return len(matches) == 1 and str(matches[0].get("dId")) == str(driver_id)

    def _driver_has_active_delivery(
        self, driver_id: int, excluding_delivery_id: int | None = None
    ) -> bool:
        for record in self.repo.get_all_deliveries():
            if (
                excluding_delivery_id is not None
                and str(record.get("deliveryId")) == str(excluding_delivery_id)
            ):
                continue
            if (
                record.get("completedAt") is not None
                or _normalize_status(record.get("status")) in FINISHED_DELIVERY_STATUSES
            ):
                continue
            if self._is_assigned_to(record, driver_id):
                return True
        return False

    def _sync_order_as_delivered(self, record: dict) -> None:
        order = self.order_repo.get_order_by_id(record["orderId"])
        if order is None:
            return  # already closed and moved to the customer's history
        previous = dict(order)
        order = {**order, "status": ORDER_STATUS_COMPLETED, "active": False}
        # same flow as completing or cancelling an order: history first, then remove
        if self.customer_repo.add_order(order) is None:
            raise OrderNotFoundError(f"Customer {order.get('cId')} not found for order {order['orderId']}")
        if self.order_repo.delete(order) is None:
            raise OrderNotFoundError(f"Order {order['orderId']} not found")
        try:
            self.report_service.update_report(order)
        except Exception:
            orders = self.order_repo.get_all_orders()
            orders.append(previous)
            self.order_repo.save_all({"orders": orders})
            raise

    # ---------- get deliveries ----------
    def get_eligible_deliveries(
        self, restaurant_id: int
    ) -> list[eligible_delivery_model]:
        candidates = []
        for order in self.order_repo.get_orders_by_rid(restaurant_id):
            if order.get("active") is False:
                continue
            if _normalize_status(order.get("status")) != READY_FOR_DELIVERY:
                continue

            active_delivery = self._find_active_delivery(order["orderId"])
            if active_delivery is not None:
                if (
                    _normalize_status(active_delivery.get("status"))
                    != DELIVERY_STATUS_PENDING
                    or active_delivery.get("dId") is not None
                    or active_delivery.get("driverName")
                ):
                    continue
                delivery_id = active_delivery["deliveryId"]
                delivery_status = active_delivery["status"]
            else:
                delivery_id = None
                delivery_status = None

            candidates.append(
                eligible_delivery_model(
                    orderId=order["orderId"],
                    deliveryId=delivery_id,
                    orderStatus=order["status"],
                    deliveryStatus=delivery_status,
                )
            )
        return candidates

    def get_available_drivers(self) -> list[available_driver_model]:
        return [
            available_driver_model(
                dId=driver["dId"],
                firstName=driver.get("firstName", ""),
                lastName=driver.get("lastName", ""),
            )
            for driver in self.driver_repo.get_all_drivers()
            if driver.get("active", True) is not False
            and not self._driver_has_active_delivery(driver["dId"])
        ]

    def get_restaurant_deliveries(self, restaurant_id: int, status: str | None = None) -> list[delivery_model]:
        records = self.repo.get_deliveries_by_restaurant_id(restaurant_id)
        return self._to_models(self._filter_by_status(records, status))

    def get_driver_deliveries(self, driver_id: int, status: str | None = None) -> list[delivery_model]:
        records = [r for r in self.repo.get_all_deliveries() if self._is_assigned_to(r, driver_id)]
        return self._to_models(self._filter_by_status(records, status))

    def get_customer_deliveries(self, customer_id: int, status: str | None = None) -> list[delivery_driver_response_model]:
        """Customer view: same shape as GET /deliveries/{id}/driver, so no driver id or restaurant data."""
        records = self._filter_by_status(self.repo.get_deliveries_by_customer_id(customer_id), status)
        return [self._customer_view(delivery_model(**r)) for r in records]

    @staticmethod
    def _filter_by_status(records: list[dict], status: str | None) -> list[dict]:
        if not status:
            return records
        wanted = _normalize_status(status)
        return [r for r in records if _normalize_status(r.get("status")) == wanted]

    @staticmethod
    def _to_models(records: list[dict]) -> list[delivery_model]:
        return [delivery_model(**r) for r in records]

    @staticmethod
    def _customer_view(delivery: delivery_model) -> delivery_driver_response_model:
        assigned_name = delivery.driverName.strip() if delivery.driverName else None
        return delivery_driver_response_model(
            deliveryId=delivery.deliveryId,
            orderId=delivery.orderId,
            isAssigned=bool(assigned_name),
            driverName=assigned_name or None,
            status=delivery.status,
        )

    def get_driver_info(self, delivery_id: int, customer_id: int) -> delivery_driver_response_model:
        record = self.repo.get_delivery_by_id(delivery_id)
        if record is None:
            raise DeliveryNotFoundError(f"Delivery {delivery_id} not found")

        delivery = delivery_model(**record)
        if delivery.cId != customer_id:
            raise DeliveryForbiddenError("Not authorized to view this delivery")
        return self._customer_view(delivery)

        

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

