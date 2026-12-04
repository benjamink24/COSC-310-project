from fastapi import APIRouter, Depends, Header, HTTPException, Response

from app.api.dependencies import require_driver_authentication
from app.schemas.driver import *
from app.services.driver_service import driverService, driver_service

router: APIRouter = APIRouter(prefix="/driver", tags=["driver"])
driver: driverService = driver_service


# logs in to driver account
@router.post(
    "/login",
    response_model=driver_login_response_model,
    summary="Authenticates a driver account",
)
def login_driver(credentials: driver_login_model):
    session = driver.authenticate_driver(credentials.username, credentials.password)
    if session is None:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    return session


# add driver
@router.post(
    "/sign-up",
    response_model=driver_model,
    summary="create a new driver",
    description="Creates a new driver in the json file from the provided data which is vetted by the pydantic model",
    status_code=201,
)
def create_driver(driver_data: add_driver_model):
    return driver.create_driver(driver_data.model_dump())


@router.get(
    "/me",
    response_model=driver_model,
    summary="provides all of a driver's personal info",
    description="Returns all fields found in driver_model for a specific driver",
    responses={404: {"model": error_response_model, "description": "driver not found"}},
)
def get_driver(session: dict = Depends(require_driver_authentication)):
    dId = session["dId"]
    individual_driver = driver.get_drivers_by_id(dId)
    if individual_driver is None:
        raise HTTPException(status_code=404, detail="driver not found")
    return individual_driver


@router.put(
    "/me",
    response_model=driver_model,
    summary="updates a driver",
    description="Updates a driver in the json file from the provided data which is vetted by the pydantic model",
    status_code=201,
)
def update_driver(
    update_data: update_driver_model,
    session: dict = Depends(require_driver_authentication),
):
    dId = session["dId"]
    updated = driver.update_driver(dId, update_data.model_dump())
    if not updated:
        raise HTTPException(status_code=404, detail="Driver not found")
    return updated


@router.post("/logout", status_code=204, summary="End the driver session")
def logout_driver(
    authorization: str = Header(...),
    session: dict = Depends(require_driver_authentication),
):
    _, _, access_token = authorization.partition(" ")
    driver.revoke_session(access_token.strip())
    return Response(status_code=204)


@router.post(
    "/deactivate",
    status_code=204,
    summary="Deactivate the authenticated driver",
)
def deactivate_driver(
    session: dict = Depends(require_driver_authentication),
):
    driver.deactivate_driver(session["dId"])
    return Response(status_code=204)