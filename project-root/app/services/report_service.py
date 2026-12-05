from app.repositories.restaurant_repo import resRepo
from app.repositories.order_repo import orderRepo
from fastapi import HTTPException

class reportService:
    Completed_Status = "completed"

    def __init__(self, res_repo=None, order_repo=None):
        self.res_repo = res_repo if res_repo is not None else resRepo()
        self.order_repo = order_repo if order_repo is not None else orderRepo()

    def get_report(self, restaurantId: int):
        return self.res_repo.get_reports(restaurantId)

    def update_report(self, order_data: dict):
        """Canceled orders update status counts only. Completed orders also add sales and revenue."""
        restaurant_id = order_data["restaurantId"]
        restaurant = self.res_repo.get_restaurants_by_id(restaurant_id)
        current = restaurant.get("report") if isinstance(restaurant, dict) else None
        if not isinstance(current, dict):
            current = {}

        revenue = current.get("revenue") or 0
        highest_sales = current.get("highest_sales")
        if order_data["status"].strip().lower() == self.Completed_Status:
            self.update_item_quantity(restaurant_id, order_data["items"])
            revenue = round(revenue + self.get_revenue(order_data["items"]), 2)
            highest_sales = self.res_repo.get_menu_item_by_highest_sales(restaurant_id)

        return self.res_repo.update_report(restaurant_id, {
            "revenue": revenue,
            "highest_sales": highest_sales,
            "status": self.get_total_order_status(order_data),
        })

    def update_item_quantity(self, restaurantId, line_items: list[dict]):
        for line in line_items:
            stored_item = self.res_repo.get_menu_items(restaurantId, line["Name"])
            if stored_item is None:
                raise HTTPException(status_code=404, detail=f"{line['Name']} is no longer on the menu")
            sold = stored_item.get("sales", 0) + line["quantity"]
            self.res_repo.update_menu_item(restaurantId, line["Name"], {"sales": sold})

    def get_revenue(self, items: list[dict]):
        return round(sum(i["Price"] * i["quantity"] for i in items), 2)

    def get_total_order_status(self, order_data):
        restaurant = self.res_repo.get_restaurants_by_id(order_data["restaurantId"])
        report = restaurant.get("report") if isinstance(restaurant, dict) else {}
        old_status = report.get("status") if isinstance(report, dict) else {}
        if not isinstance(old_status, dict):
            old_status = {}

        completed = old_status.get("completed") or 0
        canceled = old_status.get("canceled") or 0
        status = order_data["status"].strip().lower()
        if status == "canceled":
            canceled += 1
        elif status == self.Completed_Status:
            completed += 1

        restaurant_id = order_data["restaurantId"]
        return {
            "placed": self.order_repo.count_by_status_rid("placed", restaurant_id),
            "preparing": self.order_repo.count_by_status_rid("preparing", restaurant_id),
            "ready for delivery": self.order_repo.count_by_status_rid("ready for delivery", restaurant_id),
            "out for delivery": self.order_repo.count_by_status_rid("out for delivery", restaurant_id),
            "completed": completed,
            "canceled": canceled,
        }
