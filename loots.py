import random

def get_enemy_drop(enemy_name):
    loot_table = {
        "Wild Skeleton": [
            "Health Potion",
            "Iron Sword",
            "Fire fruit"
        ],

        "Dark Phantom": [
            "Health Potion",
            "Shadow Essence",
            "Steel Armor"
        ],

        "Inferno Dragon": [
            "Dragon Scale",
            "Steel Armor"
        ]
    }

    possible_drops = loot_table.get(enemy_name, [])

    if not possible_drops:
        return None

    return random.choice(possible_drops)
