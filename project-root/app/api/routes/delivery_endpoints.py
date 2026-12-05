from fastapi import APIRouter, Depends, HTTPException, Query
from app.api.dependencies import (
    require_customer_authentication,
    require_driver_authentication,
    require_restaurant_owner,
)
from app.schemas.customer import error_response_model
from app.schemas.delivery import *
from app.services.delivery_service import (
    DeliveryNotEligibleError,
    DeliveryNotFoundError,
    DeliveryForbiddenError,
    DriverNotFoundError,
    OrderNotFoundError,
    deliveryService
)

router: APIRouter= APIRouter(prefix="/deliveries", tags=["deliveries"])
delivery: deliveryService = deliveryService()

@router.get(
    "/restaurant/me/eligible",
    response_model=list[eligible_delivery_model],
    summary="List orders needing delivery assignment",
    description="Returns this restaurant's active orders ready for delivery that do not yet have an assigned driver.",
    responses={401: {"model": error_response_model, "description": "Restaurant owner authentication required"}},
)
def get_eligible_deliveries(session: dict = Depends(require_restaurant_owner)):
    return delivery.get_eligible_deliveries(session["restaurantId"])

@router.get(
    "/restaurant/me/available-drivers",
    response_model=list[available_driver_model],
    summary="List available delivery drivers",
    description="Returns active drivers who are not currently assigned to another active delivery.",
    responses={401: {"model": error_response_model, "description": "Restaurant owner authentication required"}},
)
def get_available_drivers(session: dict = Depends(require_restaurant_owner)):
    return delivery.get_available_drivers()

@router.get("/restaurant/me",
            response_model=list[delivery_model],
            summary="List the restaurant's deliveries",
            description="Returns every delivery created for the logged-in restaurant's orders. Pass ?status= (for example pending, assigned, out for delivery, delivered) to filter",
            responses={401: {"model": error_response_model, "description": "Restaurant owner authentication required"}})
def get_restaurant_deliveries(status: str | None = Query(default=None, max_length=50),
                              session: dict = Depends(require_restaurant_owner)):
    return delivery.get_restaurant_deliveries(session["restaurantId"], status)

@router.get("/driver/me",
            response_model=list[delivery_model],
            summary="List the driver's deliveries",
            description="Returns every delivery assigned to the logged-in driver. Pass ?status= to filter",
            responses={401: {"model": error_response_model, "description": "Driver authentication required"}})
def get_driver_deliveries(status: str | None = Query(default=None, max_length=50),
                          session: dict = Depends(require_driver_authentication)):
    return delivery.get_driver_deliveries(session["dId"], status)

@router.get("/customer/me",
            response_model=list[delivery_driver_response_model],
            summary="List the customer's deliveries",
            description="Returns the status and driver name of every delivery for the logged-in customer's orders. Pass ?status= to filter",
            responses={401: {"model": error_response_model, "description": "Customer authentication required"}})
def get_customer_deliveries(status: str | None = Query(default=None, max_length=50),
                            session: dict = Depends(require_customer_authentication)):
    return delivery.get_customer_deliveries(session["cId"], status)

@router.get("/{delivery_id}/driver",
            response_model=delivery_driver_response_model,
            summary="Get assigned delivery driver info",
            description="Returns delivery driver assignment status and driver details for a customer's order",
            responses={403: {"model": error_response_model, "description": "Not authorized to view this delivery"},
                      404: {"model": error_response_model, "description": "Delivery not found"}})
def get_delivery_driver(delivery_id: int, session: dict = Depends(require_customer_authentication)):
    cId = session["cId"]
    record = delivery.repo.get_delivery_by_id(delivery_id)
    if record is None:
        raise HTTPException(status_code=404, detail="delivery not found")
    if record.get("cId") != cId:
        raise HTTPException(status_code=403, detail="not authorized to view this delivery")
    return delivery.get_driver_info(delivery_id, cId)

@router.post("/",
             response_model=delivery_model,
             status_code=201,
             summary="Create a delivery for an order",
             description="Creates a pending delivery for one of the restaurant's orders. Only orders that are ready for delivery are eligible, and an order can only have one active delivery at a time",
             responses={401: {"model": error_response_model, "description": "Restaurant owner authentication required"},
                        403: {"model": error_response_model, "description": "Order belongs to another restaurant"},
                        404: {"model": error_response_model, "description": "Order not found"},
                        409: {"model": error_response_model, "description": "Order is not eligible, or already has an active delivery"}})
def create_delivery(request: create_delivery_model, session: dict = Depends(require_restaurant_owner)):
    try:
        return delivery.create_delivery(request.orderId, session["restaurantId"])
    except OrderNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except DeliveryForbiddenError as error:
        raise HTTPException(status_code=403, detail=str(error))
    except DeliveryNotEligibleError as error:
        # also covers ActiveDeliveryExistsError
        raise HTTPException(status_code=409, detail=str(error))

@router.put("/{delivery_id}/driver",
            response_model=delivery_model,
            summary="Assign a driver to a delivery",
            description="Assigns an available active driver, identified by dId, to an eligible delivery belonging to this restaurant. A driver can be changed until the delivery is out for delivery.",
            responses={401: {"model": error_response_model, "description": "Restaurant owner authentication required"},
                       403: {"model": error_response_model, "description": "Delivery belongs to another restaurant"},
                       404: {"model": error_response_model, "description": "Delivery or driver not found"},
                       409: {"model": error_response_model, "description": "Delivery is already out for delivery or finished"}})
def assign_driver(delivery_id: int, request: assign_driver_model, session: dict = Depends(require_restaurant_owner)):
    try:
        return delivery.assign_driver(delivery_id, request.dId, session["restaurantId"])
    except (DeliveryNotFoundError, DriverNotFoundError) as error:
        raise HTTPException(status_code=404, detail=str(error))
    except DeliveryForbiddenError as error:
        raise HTTPException(status_code=403, detail=str(error))
    except DeliveryNotEligibleError as error:
        raise HTTPException(status_code=409, detail=str(error))

@router.post("/{delivery_id}/dispatch",
             response_model=delivery_model,
             summary="Mark an assigned delivery as out for delivery",
             description="The assigned driver picks the order up. The delivery and its order both become 'out for delivery'",
             responses={401: {"model": error_response_model, "description": "Driver authentication required"},
                        403: {"model": error_response_model, "description": "Delivery is not assigned to this driver"},
                        404: {"model": error_response_model, "description": "Delivery not found"},
                        409: {"model": error_response_model, "description": "Delivery is not assigned yet, or is already out for delivery or finished"}})
def dispatch_delivery(delivery_id: int, session: dict = Depends(require_driver_authentication)):
    try:
        return delivery.dispatch_delivery(delivery_id, session["dId"])
    except (DeliveryNotFoundError, OrderNotFoundError) as error:
        raise HTTPException(status_code=404, detail=str(error))
    except DeliveryForbiddenError as error:
        raise HTTPException(status_code=403, detail=str(error))
    except DeliveryNotEligibleError as error:
        raise HTTPException(status_code=409, detail=str(error))

@router.post("/{delivery_id}/complete",
             response_model=delivery_model,
             summary="Mark an assigned delivery as completed",
             description="Sets a dispatched delivery to delivered and marks its order as delivered. Only the assigned driver can complete a delivery, and a delivery can only be completed once",
             responses={401: {"model": error_response_model, "description": "Driver authentication required"},
                        403: {"model": error_response_model, "description": "Delivery is not assigned to this driver"},
                        404: {"model": error_response_model, "description": "Delivery not found"},
                        409: {"model": error_response_model, "description": "Delivery is not dispatched, or is already completed"}})
def complete_delivery(delivery_id: int, session: dict = Depends(require_driver_authentication)):
    try:
        return delivery.complete_delivery(delivery_id, session["dId"])
    except DeliveryNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except DeliveryForbiddenError as error:
        raise HTTPException(status_code=403, detail=str(error))
    except DeliveryNotEligibleError as error:
        raise HTTPException(status_code=409, detail=str(error))

@router.get("/{delivery_id}/status",
            response_model=delivery_status_response_model,
            summary="Get order delivery status",
            description="Returns the current delivery status and whether the order is active, delivered, or cancelled",
            responses={403: {"model": error_response_model, "description": "Not authorized to view this delivery"},
                       404: {"model": error_response_model, "description": "Delivery not found"}})
def get_delivery_status(delivery_id: int, session: dict = Depends(require_customer_authentication)):
    cId = session["cId"]
    try:
        return delivery.get_delivery_status(delivery_id, cId)
    except DeliveryNotFoundError:
        raise HTTPException(status_code=404, detail="delivery not found")
    except DeliveryForbiddenError:
        raise HTTPException(status_code=403, detail="not authorized to view this delivery")

@router.patch("/{delivery_id}/status",
              response_model=delivery_status_response_model,
              summary="Update delivery status",
              description="Updates delivery progress status and records completion timestamp when delivered",
              responses={400: {"model": error_response_model, "description": "Invalid delivery status"},
                         401: {"model": error_response_model, "description": "Restaurant owner authentication required"},
                         404: {"model": error_response_model, "description": "Delivery not found"}})
def update_delivery_status(
    delivery_id: int,
    request: update_delivery_status_model,
    session: dict = Depends(require_restaurant_owner),
):
    try:
        return delivery.update_delivery_status(delivery_id, request.status, session["restaurantId"])
    except DeliveryNotFoundError:
        raise HTTPException(status_code=404, detail="delivery not found")
    except DeliveryForbiddenError as error:
        raise HTTPException(status_code=403, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

