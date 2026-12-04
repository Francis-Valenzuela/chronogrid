class Inventory:
    RARITY_ORDER = {"Legendary": 0, "Epic": 1, "Rare": 2, "Common": 3}

    def __init__(self):
        self.items = {}
        self.gold = 0

    def add_item(self, item_name):
        self.items[item_name] = self.items.get(item_name, 0) + 1

    def add_gold(self, amount):
        self.gold += amount

    def remove_item(self, item_name):
        if item_name not in self.items:
            return False
        self.items[item_name] -= 1
        if self.items[item_name] <= 0:
            del self.items[item_name]
        return True

    def get_sorted_items(self, item_data, sort_mode="rarity"):
        item_names = list(self.items.keys())
        if sort_mode == "name":
            return sorted(item_names, key=str.lower)
        if sort_mode == "quantity":
            return sorted(item_names, key=lambda name: (-self.items[name], name.lower()))
        return sorted(item_names, key=lambda name: (
            self.RARITY_ORDER.get(item_data.get(name, {}).get("rarity", "Common"), 99),
            name.lower()
        ))

    def display_inventory(self, item_data=None, sort_mode="rarity"):
        print("\n===== INVENTORY =====")
        print("Gold:", self.gold)
        if not self.items:
            print("Your inventory is empty.")
            return
        item_data = item_data or {}
        for item in self.get_sorted_items(item_data, sort_mode):
            rarity = item_data.get(item, {}).get("rarity", "Common")
            print(f"[{rarity}] {item} x{self.items[item]}")
