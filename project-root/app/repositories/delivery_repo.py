import json
from pathlib import Path

from app.schemas.delivery import delivery_model

class deliveryRepo:
    def __init__(self, file_path: str | None = None):
        if file_path is None:
            file_path = "./data/deliveries.json"

        self.file_path: Path = Path(file_path)

    def get_all_deliveries(self) -> list[dict]:
        if not self.file_path.exists():
            return []
        with self.file_path.open("r", encoding="utf-8") as f:
            raw = f.read()
        if not raw.strip():
            return []
        data = json.loads(raw)
        if isinstance(data, list):
            return data
        return data.get("deliveries", [])

    def get_delivery_by_id(self, deliveryId) -> dict | None:
        for d in self.get_all_deliveries():
            if str(d.get("deliveryId")) == str(deliveryId):
                return d
        return None
    
    def get_deliveries_by_order_id(self, orderId) -> list[dict]:
        return [d for d in self.get_all_deliveries() if str(d.get("orderId")) == str(orderId)]

    def get_deliveries_by_restaurant_id(self, restaurantId) -> list[dict]:
        """Every delivery created for a restaurant's orders. [] if none."""
        return [d for d in self.get_all_deliveries() if str(d.get("restaurantId")) == str(restaurantId)]

    def get_deliveries_by_customer_id(self, cId) -> list[dict]:
        """Every delivery for a customer's orders. [] if none."""
        return [d for d in self.get_all_deliveries() if str(d.get("cId")) == str(cId)]

    def add_delivery(self, delivery_dict: dict) -> dict:
        deliveries = self.get_all_deliveries()
        ids = []
        for d in deliveries:
            try:
                ids.append(int(d["deliveryId"]))
            except (KeyError, TypeError, ValueError):
                pass
        delivery = {**delivery_dict, "deliveryId": max(ids) + 1 if ids else 1}
        deliveries.append(delivery)
        self.save_all(deliveries)
        return delivery

    def save_all(self, data: list[dict]) -> None:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        with self.file_path.open("w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)


    def update_delivery(self, deliveryId, update_data: dict) -> dict | None:
        deliveries = self.get_all_deliveries()
        for d in deliveries:
            if str(d.get("deliveryId")) == str(deliveryId):
                d.update(update_data)
                self.save_all(deliveries)
                return d
        return None