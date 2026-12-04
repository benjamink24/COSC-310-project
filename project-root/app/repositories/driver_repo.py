import json
from pathlib import Path

from .repository import AbstractRepository


class driverRepo(AbstractRepository):
    def __init__(self, file_path: str | None = None):
        if file_path is None:
            file_path = "./data/drivers.json"
        self.file_path: Path = Path(file_path)

    def get_all(self) -> list:
        if not self.file_path.exists():
            return []
        with open(self.file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                return data
            return data.get("drivers", [])

    def get_by_field(self, field: str, value: str) -> list:
        drivers = self.get_all()
        filtered = []
        for d in drivers:
            if str(field).strip().lower() == "did":
                if "dId" in d and str(d.get("dId")) == str(value):
                    filtered.append(d)
            else:
                if str(d.get(field, "")).strip().lower() == str(value).strip().lower():
                    filtered.append(d)
        return filtered

    def get_all_drivers(self) -> list:
        return self.get_all()

    def get_by_credentials(self, username: str, password: str) -> dict | None:
        for driver in self.get_all_drivers():
            if (
                driver.get("username") == username
                and driver.get("password") == password
                and driver.get("active", True)
            ):
                return driver
        return None

    def add_driver(self, driver_dict: dict) -> dict:
        drivers = self.get_all_drivers()
        if drivers and "dId" in drivers[-1]:
            new_id = int(drivers[-1]["dId"]) + 1
        else:
            new_id = 1
        payload = dict(driver_dict)
        payload.setdefault("deliveryHistory", [])
        payload["active"] = True
        payload["dId"] = new_id
        drivers.append(payload)
        self.save_all(drivers)
        return payload

    def update_driver(self, dId, update_data: dict) -> dict | None:
        drivers = self.get_all_drivers()
        for d in drivers:
            if "dId" in d and str(d.get("dId")) == str(dId):
                d.update(update_data)
                self.save_all(drivers)
                return d
        return None

    def get_drivers_by_id(self, dId) -> dict | None:
        results = self.get_by_field("dId", dId)
        return results[0] if results else None

    def add(self, item_dict: dict) -> dict:
        return self.add_driver(item_dict)

    def update(self, identifier, update_data: dict) -> dict | None:
        return self.update_driver(identifier, update_data)

    def save_all(self, data):
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)