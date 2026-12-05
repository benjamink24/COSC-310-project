import json
from pathlib import Path
import os
from .repository import AbstractRepository


def running_tests() -> bool:
    return os.environ.get("RUNNING_TESTS") == "1"


def empty_report() -> dict:
    return {
        "revenue": 0,
        "highest_sales": None,
        "status": {
            "placed": 0,
            "preparing": 0,
            "ready for delivery": 0,
            "out for delivery": 0,
            "completed": 0,
            "canceled": 0,
        },
    }

class resRepo(AbstractRepository):
    def __init__(self, file_path: str | None = None):
        if file_path is None:
            file_path =  "./data/restaurants.json" #causes error as the file switches "./data/test.json" if running_tests() else

        self.file_path: Path = Path(file_path)


    def get_all(self) -> list:
        if not self.file_path.exists():
            return []
        with open(self.file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                return data
            return data.get("restaurants", [])


    def get_by_field(self, field: str, value: str) -> list:
        restaurants = self.get_all()
        filtered = []
        for r in restaurants:
            if str(field).strip().lower() == "id":
                if "id" in r and str(r.get("id")) == str(value):
                    filtered.append(r)
            else:
                if str(r.get(field, "")).strip().lower() == str(value).strip().lower():
                    filtered.append(r)
        return filtered


    def add(self, item_dict: dict) -> dict:
        return self.add_restaurants(item_dict)

    def update(self, identifier, update_data: dict) -> dict:
        return self.update_res(identifier, update_data)

    def get_all_restaurants(self) -> list:
        return self.get_all()

    def get_restaurants_by_id(
        self, restaurant_id, include_inactive: bool = False
    ) -> dict | None:
        results = self.get_by_field("id", restaurant_id)
        if not results:
            return None
        restaurant = results[0]
        if not include_inactive and restaurant.get("active", True) is False:
            return None
        return restaurant

    def get_restaurants_by_cuisine_type(self, cuisine_type: str) -> list:
        return self.get_by_field("Cuisine", cuisine_type)

    def save_all(self, data):
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)

    def add_restaurants(self, res_dict: dict) -> dict:
        restaurants = self.get_all_restaurants()
        if restaurants and "id" in restaurants[-1]:
            new_id = int(restaurants[-1]["id"]) + 1
        else:
            new_id = 1
        res_dict["id"] = new_id
        res_dict["report"] = empty_report()
        restaurants.append(res_dict)
        self.save_all(restaurants)
        return res_dict


    def update_res(self, restaurant_id, update_data: dict) -> dict:
        restaurants = self.get_all_restaurants()
        for r in restaurants:
            if "id" in r and str(r.get("id")) == str(restaurant_id): #why cast as string if both are ints?
                r.update(update_data)
                self.save_all(restaurants)
                return r
        return None

    def get_menu_items(self, restaurant_id, menu_item_name: str) -> dict:
        restaurant = self.get_restaurants_by_id(restaurant_id)
        if not restaurant:
            return None
        for j in restaurant.get("menu", []):
            if (
                str(j.get("Name", "")).strip().lower()
                == str(menu_item_name).strip().lower()
            ):
                return j
        return None

    def add_menu_item(self, restaurant_id, menu_item_dict: dict) -> dict:
        restaurants = self.get_all_restaurants()
        for r in restaurants:
            if "id" in r and str(r.get("id")) == str(restaurant_id):
                if "menu" not in r or r["menu"] is None:
                    r["menu"] = []
                menu_item_dict["sales"]=0
                r["menu"].append(menu_item_dict)
                self.save_all(restaurants)
                return r
        return None

    def update_menu_item(
        self, restaurant_id, item_name: str, update_data: dict
    ) -> dict:
        restaurants = self.get_all_restaurants()
        for r in restaurants:
            if "id" in r and str(r.get("id")) == str(restaurant_id):
                menu = r.get("menu") or []
                for item in menu:
                    if (
                        str(item.get("Name", "")).strip().lower()
                        == str(item_name).strip().lower()
                    ):
                        item.update(update_data)
                        self.save_all(restaurants)
                        return r
        return None
    
    def update_report(self, restaurant_id: int, update_data: dict):
        restaurants = self.get_all_restaurants()
        for r in restaurants:
            if "id" in r and str(r.get("id")) == str(restaurant_id):
                if not isinstance(r.get("report"), dict):
                    r["report"] = empty_report()
                r["report"].update(update_data)
                self.save_all(restaurants)
                return r["report"]
        return None
    
    def get_menu_item_by_highest_sales(self, restaurant_id: int):
        restaurants = self.get_all_restaurants()
        for r in restaurants:
            if "id" in r and str(r.get("id")) == str(restaurant_id):
                highest = 0
                menu = r.get("menu") or []
                highest_menu_item = None 
                for item in menu:
                    sales = item.get("sales", 0)
                    if sales > highest:
                        highest = sales
                        highest_menu_item = item             
                return highest_menu_item
        return None

    def get_reports(self, restaurantId:int):
        restaurant = self.get_restaurants_by_id(restaurantId)
        if restaurant is None:
            return None
        return restaurant.get("report")

