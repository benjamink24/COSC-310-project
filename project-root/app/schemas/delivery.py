from pydantic import BaseModel, Field

class create_delivery_model(BaseModel):
    """Body of POST /deliveries/"""
    orderId: int = Field(ge=1)

class assign_driver_model(BaseModel):
    """Body of PUT /deliveries/{delivery_id}/driver"""
    dId: int = Field(ge=1)


class eligible_delivery_model(BaseModel):
    orderId: int
    deliveryId: int | None
    orderStatus: str
    deliveryStatus: str | None


class available_driver_model(BaseModel):
    dId: int
    firstName: str
    lastName: str


class delivery_driver_response_model(BaseModel):
    """Body of GET /deliveries/{delivery_id}/driver"""
    deliveryId: int
    orderId: int
    isAssigned: bool
    driverName: str | None = None
    status: str

class delivery_model(BaseModel):
    """entry of deliveries.json"""
    deliveryId: int
    orderId: int
    restaurantId: int
    cId: int
    dId: int | None = None          # the real link to the driver
    driverName: str | None = None   # display copy only, never used to look a driver up
    status: str
    createdAt: str
    updatedAt: str
    completedAt: str | None = None

     
class update_delivery_status_model(BaseModel):
    """Body of PATCH /deliveries/{delivery_id}/status"""
    status: str = Field(min_length=1, max_length=50)

class delivery_status_response_model(BaseModel):
    """Body of GET /deliveries/{delivery_id}/status"""
    deliveryId: int
    orderId: int
    status: str
    category: str  # "active" | "delivered" | "cancelled"
    driverName: str | None = None
    createdAt: str
    updatedAt: str
    completedAt: str | None = None
    
