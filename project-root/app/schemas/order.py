from typing import Literal
from pydantic import BaseModel, Field
from app.schemas.cart import cart_line_model

class order_model(BaseModel):
    """entry of order.json"""
    orderId: int
    cId: int
    restaurantId: int
    items: list[cart_line_model] = Field(min_length=1)
    total: float = Field(ge=0, allow_inf_nan=False)
    paymentMethod: str
    status: Literal[
        "placed",
        "in progress",
        "preparing",
        "ready for pickup",
        "ready for delivery",
        "out for delivery",
        "completed",
        "canceled",
    ]
    active: bool = True
    timestamp: str

class cancel_order_model(BaseModel):
    orderId: int
    cId: int
    restaurantId: int
    status: str
    active: bool = True
    timestamp: str

class update_order_model(BaseModel):
    orderId: int
    restaurantId: int
    status: Literal["placed","in progress","out for delivery"]
    active: bool = True
    timestamp: str