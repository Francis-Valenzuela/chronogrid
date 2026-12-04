
class Inventory:
    def __init__(self):
        self.items = {}
        self.gold = 0

    def add_item(self, item_name):
        if item_name in self.items:
            self.items[item_name] += 1
        else:
            self.items[item_name] = 1

    def add_gold(self, amount):
        self.gold += amount

    def remove_item(self, item_name):
        if item_name in self.items:
            self.items[item_name] -= 1

            if self.items[item_name] <= 0:
                del self.items[item_name]

    def display_inventory(self):
        print("\n===== INVENTORY =====")
        print("Gold:", self.gold)

        for item, quantity in self.items.items():
            print(f"{item} x{quantity}")
