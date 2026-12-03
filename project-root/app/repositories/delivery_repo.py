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
            return json.load(f)

    def get_delivery_by_id(self, deliveryId) -> dict | None:
        for d in self.get_all_deliveries():
            if str(d.get("deliveryId")) == str(deliveryId):
                return d
        return None
    