#view active orders cancel avalible orders update state after a certain ampiunt of time to become preping once preping orders cannot be canceled. once an orer is canceld or completed it will be added to histtory json 
#once fully implemented the order will call update reports when the order is uncancelable and that data will be used.
# tn only up do preapering will be implemented
#

from datetime import datetime
from app.repositories.customer_repo import customerRepo
from app.repositories.history_repo import histRepo
from app.repositories.restaurant_repo import resRepo
from app.repositories.order_repo import orderRepo
from app.services.report_service import reportService
from fastapi import HTTPException

PREPARING = "preparing"
READY_FOR_DELIVERY = "ready for delivery"
READY_FOR_PICKUP = "ready for pickup"


class orderService:
    def __init__(self, history_repo=None, customer_repo=None, res_repo=None, order_repo=None, report_service=None):
        self.history_repo = history_repo if history_repo is not None else histRepo()
        self.order_repo = order_repo if order_repo is not None else orderRepo()
        self.customer_repo = customer_repo if customer_repo is not None else customerRepo()
        self.res_repo = res_repo if res_repo is not None else resRepo()
        self.report_service = report_service if report_service is not None else reportService(
            res_repo=self.res_repo,
            order_repo=self.order_repo,
        )
    
    
    def update_order(self, request: dict, session: dict):
        rid = session["restaurantId"]
        if rid != request["restaurantId"]:
            raise HTTPException(status_code=403, detail="You do not have permission to update this order")

        if not self.res_repo.get_restaurants_by_id(request["restaurantId"]):
            raise HTTPException(status_code=404, detail="Restaurant not found")

        order = self.order_repo.get_order_by_id(request["orderId"])

        order["status"] = request["status"]
        if request["status"] == "completed":
            order["active"] = False
            self.add_to_history(order)
            completed_order = self.order_repo.delete(order)
            if completed_order is None:
                raise HTTPException(status_code=404, detail="order not found")
            self.report_service.update_report(order)
            return completed_order
        updated_order = self.order_repo.update(request["orderId"], order)
        self.report_service.update_report(order)
        return updated_order

    def mark_ready_for_pickup(self, order_id: int, session: dict):
        """Restaurant says the food is ready for the customer to collect."""
        return self._advance_order(order_id, session, READY_FOR_PICKUP)

    def mark_ready_for_delivery(self, order_id: int, session: dict):
        """Restaurant says the food is ready for a driver. A delivery can be created after this."""
        return self._advance_order(order_id, session, READY_FOR_DELIVERY)

    def _advance_order(self, order_id: int, session: dict, new_status: str):
        order = self.order_repo.get_order_by_id(order_id)
        if order is None:
            raise HTTPException(status_code=404, detail="order not found")
        if str(order.get("restaurantId")) != str(session["restaurantId"]):
            raise HTTPException(status_code=403, detail="You do not have permission to update this order")
        if order.get("active") is False or order.get("status") != PREPARING:
            raise HTTPException(
                status_code=409,
                detail=f"Order is '{order.get('status')}'; it can only be marked '{new_status}' while it is '{PREPARING}'",
            )
        return self.order_repo.update(order_id, {"status": new_status})

    def cancel_order(self, request: dict, session: dict):
            cId = session["cId"]
            if cId != request["cId"]:
                raise HTTPException(status_code=403, detail="You do not have permission to update this order")
    
            if not self.customer_repo.get_customers_by_id(request["cId"]):
                raise HTTPException(status_code=404, detail="customer not found")
    
            order = self.order_repo.get_order_by_id(request["orderId"])
            if order["status"] != "placed":
                raise HTTPException(status_code=400, detail="Order cannot be canceled at this stage")
            order["status"] = "canceled"
            order["active"] = False
            self.add_to_history(order)
            canceled_order =self.order_repo.delete(order)
            if canceled_order is None:
                raise HTTPException(status_code=404, detail="order not found")
            return canceled_order

    def cancel_order(self, request: dict, session: dict):
            cId = session["cId"]
            if cId != request["cId"]:
                raise HTTPException(status_code=403, detail="You do not have permission to update this order")
    
            if not self.customer_repo.get_customers_by_id(request["cId"]):
                raise HTTPException(status_code=404, detail="customer not found")
    
            order = self.order_repo.get_order_by_id(request["orderId"])
            if order["status"] != "placed":
                raise HTTPException(status_code=400, detail="Order cannot be canceled at this stage")
            order["status"] = "canceled"
            order["active"] = False
            self.add_to_history(order)
            canceled_order = self.order_repo.delete(order)
            if canceled_order is None:
                raise HTTPException(status_code=404, detail="order not found")
            self.report_service.update_report(order)
            return canceled_order

    def view_orders_restaurants(self, session: dict):
        restaurantId=session["restaurantId"]
        
        if not self.res_repo.get_restaurants_by_id(restaurantId):
            raise HTTPException(status_code=404, detail="Restaurant not found")
       
        orders = self.order_repo.get_orders_by_rid(restaurantId)
        active_orders = [o for o in orders if o.get("active") is True]
        return active_orders

    def view_orders_customers(self, session: dict):
        cId = session["cId"]
        
        if not self.customer_repo.get_customers_by_id(cId):
            raise HTTPException(status_code=404, detail="customer not found")
        
        orders = self.order_repo.get_orders_by_cid(cId)
        active_orders = [o for o in orders if o.get("active") is True]
        return active_orders

    def view_order_customer(self, order_id: int, session: dict):
        cId = session["cId"]
        if not self.customer_repo.get_customers_by_id(cId):
            raise HTTPException(status_code=404, detail="customer not found")

        order = self.order_repo.get_order_by_id(order_id)
        if order is not None:
            if str(order.get("cId")) != str(cId):
                raise HTTPException(status_code=404, detail="Order not found")
            return order

        history = self.customer_repo.get_orders_by_cId(cId) or []
        for historical_order in history:
            if (
                str(historical_order.get("orderId")) == str(order_id)
                and str(historical_order.get("cId")) == str(cId)
            ):
                return historical_order
        raise HTTPException(status_code=404, detail="Order not found")

    def add_to_history(self, order: dict):
        return self.customer_repo.add_order(order)