ITEM_DATA = {
    "Health Potion": {
        "Rarity": "Common", 
        "Type": "Consumable",
        "Description": "Restores 40 HP.",
        "Effect": "Heal",
        "Value": 40,
        "Buy Price": 100,
        "Sell Price": 70,
    }, 
    "Iron Sword": {
      "Rarity": "Common", 
      "Type": "Weapon",
      "Description": "Basic Sword. +5 Melee Attack", 
      "Attack Bonus": 5,
      "Buy Price": 150,
      "Sell Price": 100,
    },
    "EXP Boost": {
        "Rarity": "Rare", 
        "Type": "Consumable",
        "Description": "Grants 100 EXP", 
        "Effect": "EXP",
        "Value" : 100,
        "Buy Price": 100,
        "Sell Price": 70,
    },
    "Health Boost": {
          "Rarity": "Rare", 
          "Type": "Consumable",
          "Description": "Restores 100 HP",
          "Effect": "Heal", 
          "Value": 100,
          "Buy Price": 120,
          "Sell Price": 100,
    },
    "Steel Armor": {
              "Rarity": "Rare", 
              "Type": "Armor",
              "Description": "Protective Armor. Gives +5 Defense", 
              "Defense Bonus": 5,
              "Buy Price": 150,
                "Sell Price": 100,
    },
    "Skill Boost": {
              "Rarity": "Epic", 
              "Type": "Consumable",
              "Description": "Temporarily Increases Skill Power by 5 for 2 minutes.",
              "Effect": "Skill Power", 
              "Value": 5,
              "Buy Price": 200,
                      "Sell Price": 150,
    },
    "Nightfall": {
              "Rarity": "Legendary", 
              "Type": "Weapon",
              "Description": "An old Legendary Sword. +12 Melee Attack", 
              "Attack Bonus": 12,
              "Buy Price": 250,
                      "Sell Price": 200,
    },
    "Lightning Book": {
        "Rarity": "Epic",
        "Type": "Skill",
        "Description": "Unlock the Lightning skill path.",
        "Effect": "Skill Orb",
        "Skill": "Lightning Strike",
        "Buy Price": 400,
                "Sell Price": 350,
    },
    "Fire Fruit": {
       "Rarity": "Epic",
        "Type": "Skill",
        "Description": "Unlock the Fire skill path.",
        "Effect": "Skill Orb",
        "Skill": "Fireball",
        "Buy Price": 450,
                "Sell Price": 350, 
    },
    "Nature's Blessing": {
        "Rarity": "Epic",
        "Type": "Skill",
        "Description": "Unlock the Nature skill path.",
        "Effect": "Skill Orb",
        "Skill": "Nature's Blessing",
        "Buy Price": 350,
                "Sell Price": 300, 
    }
}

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
        if item_name not in self.items:
            return False
        self.items[item_name] -= 1

        if self.items[item_name] <=0:
            del self.items[item_name]

        return True
    
    def has_item(self, item_name):
        return self.items.get(item_name, 0) > 0

    def get_sorted_items(self):
        rarity_order = {
            "Common": 1,
            "Uncommon": 2,
            "Rare": 3,
            "Epic": 4,
            "Legendary": 5
        }

        return sorted(
            self.items.items(),
            key=lambda item: rarity_order.get(
                ITEM_DATA.get(item[0], {}).get("Rarity", "Common"), 1
            ),
            reverse=True
        )
    def spend_gold(self, amount):
        if self.gold < amount:
            return False
        self.gold -= amount
        return True

    def display_inventory(self):
        print("\n===== INVENTORY =====")
        print("Gold:", self.gold)

        for item, quantity in self.get_sorted_items():
            rarity = ITEM_DATA.get(item, {}).get("Rarity", "Unknown")
            print(f"[{rarity}] {item} x{quantity}")
