import random

class EncounterManager:
    def get_random_encounter(self):
        encounters = ["enemy", "chest", "nothing", "special"]

        weights = [30, 25, 35, 10]

        return random.choices(
            encounters,
            weights=weights,
            k=1
        )[0]
