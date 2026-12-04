from fastapi import APIRouter, Depends, Header, HTTPException, Response
from app.services.order_service import orderService
from app.schemas.order import *
from app.schemas.customer import error_response_model
from app.api.dependencies import require_customer_authentication
from app.api.dependencies import require_restaurant_owner

router: APIRouter = APIRouter(prefix="/order", tags=["order"])
order: orderService = orderService()

@router.put("/cancel",
             response_model=cancel_order_model,
             summary="Cancels an order that is still applicable to cancel",
             description="Cancels the authenticated customer's order if it is still in the placed status, then saves it to order history.",
             responses={
                        404: {"model": error_response_model, "description": "Customer not found"},
                        409: {"model": error_response_model, "description": "An item is no longer available"}},
             status_code=201)
def cancel_order(request: cancel_order_model, session: dict = Depends(require_customer_authentication)):
        return order.cancel_order(request.model_dump(), session)


@router.put("/update",
             response_model=update_order_model,
             summary="Updates an existing order",
             description="Changes the status of an order belonging to the authenticated owner's restaurant.",
             responses={
                        404: {"model": error_response_model, "description": "Customer not found"},
                        409: {"model": error_response_model, "description": "An item is no longer available"}},
             status_code=201)
def update_order(request: update_order_model, session: dict = Depends(require_restaurant_owner)):
        return order.update_order(request.model_dump(), session)

@router.put("/{order_id}/ready-for-pickup",
            response_model=update_order_model,
            summary="Marks an order as ready for the customer to pick up",
            description="Restaurant only. The order must belong to the restaurant and currently be 'preparing'",
            responses={
                       403: {"model": error_response_model, "description": "Order belongs to another restaurant"},
                       404: {"model": error_response_model, "description": "Order not found"},
                       409: {"model": error_response_model, "description": "Order is not being prepared"}})
def ready_for_pickup(order_id: int, session: dict = Depends(require_restaurant_owner)):
    return order.mark_ready_for_pickup(order_id, session)

@router.put("/{order_id}/ready-for-delivery",
            response_model=update_order_model,
            summary="Marks an order as ready for a driver",
            description="Restaurant only. The order must belong to the restaurant and currently be 'preparing'. A delivery can be created for it afterwards",
            responses={
                       403: {"model": error_response_model, "description": "Order belongs to another restaurant"},
                       404: {"model": error_response_model, "description": "Order not found"},
                       409: {"model": error_response_model, "description": "Order is not being prepared"}})
def ready_for_delivery(order_id: int, session: dict = Depends(require_restaurant_owner)):
    return order.mark_ready_for_delivery(order_id, session)

@router.get("/active/restaurant/me",
            response_model = list[order_model],
            summary="List active restaurant orders",
            description="Returns active orders for the restaurant associated with the owner's bearer token.",
            responses={404: {"model": error_response_model, "description": "restaurant not found"}})
def active_restaurant_orders(session: dict = Depends(require_restaurant_owner)):
        return order.view_orders_restaurants(session)

@router.get("/active/customer/me",
            response_model = list[order_model],
            summary="List the customer's active orders",
            description="Returns active orders belonging to the customer identified by the bearer token.",
            responses={404: {"model": error_response_model, "description": "Customer not found"}})
def active_customer_orders(session: dict = Depends(require_customer_authentication)):
    return order.view_orders_customers(session)


@router.get(
    "/{order_id}",
    response_model=order_model,
    summary="Get one of the authenticated customer's orders",
    description="Returns the requested order if it belongs to the authenticated customer, including historical orders.",
    responses={404: {"model": error_response_model, "description": "Order not found"}},
)
def customer_order(
    order_id: int,
    session: dict = Depends(require_customer_authentication),
):
    return order.view_order_customer(order_id, session)