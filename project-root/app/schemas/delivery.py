from pydantic import BaseModel, Field

class create_delivery_model(BaseModel):
    """Body of POST /deliveries/"""
    orderId: int = Field(ge=1)

class assign_driver_model(BaseModel):
    """Body of PUT /deliveries/{delivery_id}/driver"""
    dId: int = Field(ge=1)
    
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
