from app.repositories.delivery_repo import deliveryRepo
from app.schemas.delivery import delivery_driver_response_model, delivery_model

class DeliveryNotFoundError(Exception):
    pass


class DeliveryForbiddenError(Exception):
    pass

class deliveryService:
    def __init__(self, repo: deliveryRepo | None = None) -> None:
        self.repo = repo or deliveryRepo()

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
        

