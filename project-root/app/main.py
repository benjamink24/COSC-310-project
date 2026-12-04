from fastapi import FastAPI
from app.api.routes.restaurant_endpoints import router as restaurant_router
from app.api.routes.customer_endpoints import router as customer_router
from app.api.routes.cart_endpoints import router as cart_router
from app.api.routes.checkout_endpoints import router as checkout_router
from app.api.routes.restaurant_owner_endpoints import router as restaurant_owner_router
from app.api.routes.delivery_endpoints import router as delivery_router
from app.api.routes.order_endpoints import router as order_router
from app.api.routes.driver_endpoints import router as driver_router
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins= [
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "null",
    ],
    allow_credentials= False,
    allow_methods= ["*"],
    allow_headers= ["*"],
)



app.include_router(restaurant_router)
app.include_router(customer_router)
app.include_router(cart_router)
app.include_router(checkout_router)
app.include_router(restaurant_owner_router)
app.include_router(delivery_router)
app.include_router(order_router)
app.include_router(driver_router)



@app.get(
    "/health",
    summary="Check API health",
    description="Returns a simple status response to confirm the API is running.",
)
def health():
    return {"status": "ok"}