from fastapi import APIRouter, Depends, Header, HTTPException, Response
from app.services.customer_service import customerService, customer_service
from app.schemas.customer import *
from app.api.dependencies import require_customer_authentication

router: APIRouter = APIRouter(prefix="/customer", tags=["customer"])
customer: customerService = customer_service

#logs in to cusotmmer accoint
@router.post("/login",
             response_model=customer_login_response_model,
             summary="Authenticate a customer",
             description="Checks the customer's username and password and returns a bearer token.")
def login_customer(credentials: customer_login_model):
    session = customer.authenticate_customer( credentials.username, credentials.password)
    if session is None:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    return session


# add customer
@router.post("/sign-up", 
             response_model=customer_model,
             summary="Create a customer account",
             description="Creates a customer account using the submitted profile and sign-in details.",
             status_code=201)
def create_customer(customer_data: add_customer_model):
    return customer.create_customer(customer_data.model_dump())


@router.get("/me",
            response_model = customer_model,
            summary="Get the signed-in customer's profile",
            description="Returns the profile belonging to the customer identified by the bearer token.",
            responses={404: {"model": error_response_model, "description": "customer not found"}})
def get_customer(session: dict = Depends(require_customer_authentication),):
    cId = session["cId"]
    individualCustomer = customer.get_customers_by_id(cId)
    if individualCustomer is None:
            raise HTTPException(status_code=404, detail="customer not found")
    return  individualCustomer

@router.put("/me", 
            response_model=customer_model,
            summary="Update the signed-in customer's profile",
            description="Updates the profile belonging to the customer identified by the bearer token.",
            status_code=201)
def update_customer(update_data: update_customer_model, session: dict = Depends(require_customer_authentication)):
    cId = session["cId"]
    updated = customer.update_customer(cId, update_data.model_dump())
    if not updated:
        raise HTTPException(status_code=404, detail="Customer not found")
    return updated



@router.post(
    "/logout",
    status_code=204,
    summary="End the customer session",
    description="Revokes the bearer token used for this request.",
)
def logout_customer(
    authorization: str = Header(...),
    session: dict = Depends(require_customer_authentication),
):
    _, _, access_token = authorization.partition(" ")
    customer.revoke_session(access_token.strip())
    return Response(status_code=204)


@router.post(
    "/deactivate",
    status_code=204,
    summary="Deactivate the authenticated customer",
    description="Deactivates the customer account associated with the bearer token.",
)
def deactivate_customer(
    session: dict = Depends(require_customer_authentication),
):
    customer.deactivate_customer(session["cId"])
    return Response(status_code=204)