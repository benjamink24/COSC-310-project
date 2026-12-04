from pydantic import BaseModel, Field


class driver_delivery_model(BaseModel):
    deliveryHistory: list[dict] = []


class driver_login_model(BaseModel):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)


class driver_login_response_model(BaseModel):
    username: str
    role: str
    dId: int
    accessToken: str
    tokenType: str
    expiresIn: int


class driver_model(BaseModel):
    dId: int
    firstName: str = Field(min_length=1, max_length=100)
    lastName: str = Field(min_length=1, max_length=100)
    Address: str = Field(min_length=1, max_length=100)
    emailAddress: str = Field(min_length=1, max_length=100)
    phoneNumber: str = Field(min_length=1, max_length=100)
    deliveryHistory: list[dict] = []
    active: bool


class add_driver_model(BaseModel):
    firstName: str = Field(min_length=1, max_length=100)
    lastName: str = Field(min_length=1, max_length=100)
    Address: str = Field(min_length=1, max_length=100)
    emailAddress: str = Field(min_length=1, max_length=100)
    phoneNumber: str = Field(min_length=1, max_length=100)
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=100)


class update_driver_model(BaseModel):
    firstName: str = Field(min_length=1, max_length=100)
    lastName: str = Field(min_length=1, max_length=100)
    Address: str = Field(min_length=1, max_length=100)
    emailAddress: str = Field(min_length=1, max_length=100)
    phoneNumber: str = Field(min_length=1, max_length=100)
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=100)


class error_response_model(BaseModel):
    """Error body returned with 404 responses."""

    detail: str