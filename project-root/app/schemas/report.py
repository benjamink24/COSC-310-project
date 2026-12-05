from pydantic import BaseModel, Field


class report_menu_item_model(BaseModel):
    Name: str = Field(min_length=1)
    Price: float = Field(ge=0, allow_inf_nan=False)
    Availability: bool
    sales: int = Field(ge=0)


class report_order_status_model(BaseModel):
    placed: int = Field(ge=0)
    preparing: int = Field(ge=0)
    ready_for_delivery: int = Field(ge=0, alias="ready for delivery")
    out_for_delivery: int = Field(ge=0, alias="out for delivery")
    completed: int = Field(ge=0)
    canceled: int = Field(ge=0)


class report_response_model(BaseModel):
    revenue: float = Field(ge=0, allow_inf_nan=False)
    highest_sales: report_menu_item_model | None
    status: report_order_status_model
