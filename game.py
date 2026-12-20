import pygame
import sys
import os
import math
import time
from settings import *
from pathfinder import Pathfinder
from grid_map import GridMap
from unit import Unit
from floating_text import FloatingText
from encounter_manager import EncounterManager
from inventory import Inventory, ITEM_DATA
from loots import get_enemy_drop
import random

# 5. Main Game Engine
class ChronoGridGame:
    def __init__(self):
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("ChronoGrid: Multi-Map Portal RPG")
        self.clock = pygame.time.Clock()

        self.game_state = "START_MENU"
        btn_w, btn_h = 260, 64
        center_x = WIDTH // 2 - btn_w // 2
        self.start_btn_rect = pygame.Rect(center_x, HEIGHT // 2 - 10, btn_w, btn_h)
        self.exit_btn_rect = pygame.Rect(center_x, HEIGHT // 2 + 75, btn_w, btn_h)

        self.selected_gender = "Male"
        self.selected_skill = "Slash"
        self.current_map_id = 1
        self.inventory = Inventory()
        self.show_inventory = False
        self.inventory_selected_index = 0
        self.show_stats = False
        self.show_shop = False
        self.shop_mode = "BUY"
        self.shop_selected_index = 0
        self.skill_boost_bonus = 0
        self.skill_boost_end_time = 0
        self.show_pause_menu = False

        self.grid_map = None
        self.player = None
        self.recovery_start_time = None
        self.is_recovering = False
        self.player_last_regen_time = time.monotonic()
        self.enemy = None
        self.units = []
        self.command_log = ["[SYSTEM] I-explore ang mundo at palakasin ang mandirigma!"]
        self.floating_texts = []
        self.current_state = "PLAYER_TURN"
        self.winner = None
        self.screen_flash_timer = 0
        self.encounter_manager = EncounterManager()
        self.inventory = Inventory()
        self.explored_tiles = set()  
        self.pending_tile_event = None
        self.tile_encounters = {}

        self.undo_stack = []

        # Load character previews for the selection screen.
        script_dir = os.path.dirname(os.path.abspath(__file__))
        # Load character selection background
        bg_path = os.path.join(script_dir, "assets/backgrounds/battle-background-sunny-hillsx4.png")

        self.selection_background = None

        #Battle Field Background
        self.battle_attack_bg = None

        if os.path.exists(bg_path):
            bg_image = pygame.image.load(bg_path).convert()

            # Resize while keeping the original aspect ratio
            scale = max(WIDTH / bg_image.get_width(),
                        HEIGHT / bg_image.get_height())

            new_width = int(bg_image.get_width() * scale)
            new_height = int(bg_image.get_height() * scale)

            bg_image = pygame.transform.scale(
                bg_image, (new_width, new_height)
            )

            # Crop the center to fit the game window
            crop_x = (new_width - WIDTH) // 2
            crop_y = (new_height - HEIGHT) // 2

            self.selection_background = bg_image.subsurface(
                pygame.Rect(crop_x, crop_y, WIDTH, HEIGHT)
            ).copy()

        self.selection_sprites = {}

        for gender, filename in (
                ("Male", "male_knight_sheet.png"),
                ("Female", "female_knight_sheet.png"),
        ):
            image_path = os.path.join(CHARACTERS_DIR, filename)

            if os.path.exists(image_path):
                try:
                    sheet = pygame.image.load(image_path).convert_alpha()

                    # Row 2 = front-facing, column 0 = idle
                    frame = sheet.subsurface(
                        pygame.Rect(0, 2 * 64, 64, 64)
                    )

                    self.selection_sprites[gender] = pygame.transform.scale(
                        frame, (112, 112)
                    )

                except (pygame.error, ValueError) as e:
                    print(f"[WARNING] Could not load {filename}: {e}")

    def init_game(self, gender):
        self.selected_gender = gender
        self.tile_encounters = {}
        self.skill_boost_bonus = 0
        self.skill_boost_end_time = 0
        self.player = Unit(
            "Paladin Knight" if gender == "Male" else "Valkyrie Knight",
            1, 1,
            is_player=True,
            gender=gender,
            level=1,
            max_hp=100,
            attack=6
        )
        self.skill_paths = {
            "Fireball": {
                "item": "Fire Fruit",
                "abilities": [
                    ("Fireball", 0),
                    ("Flame Burst", 5),
                    ("Meteor Strike", 10)
                ],
                "mastery": 0,
                "skill_exp": 0,
                "exp_to_next_level": 100
            },
            "Lightning Strike": {
                "item": "Lightning Book",
                "abilities": [
                    ("Lightning Strike", 0),
                    ("Chain Lightning", 5),
                    ("Thunderstorm", 10)
                ],
                "mastery": 0,
                "skill_exp": 0,
                "exp_to_next_level": 100
            },
            "Nature's Blessing": {
                "item": "Nature's Blessing",
                "abilities": [
                    ("Nature's Blessing", 0),
                    ("Thorn Prison", 5),
                    ("Wrath of Nature", 10)
                ],
                "mastery": 0,
                "skill_exp": 0,
                "exp_to_next_level": 100
            }
        }
        self.unlocked_skills = []
        self.equipped_skill = None
        self.mastered_skills = []
        self.show_skill_selection = False
        self.show_skill_tree = False
        self.heal_cooldown = 0
        self.heal_cooldown_max = 3
        self.turn_delay = 1.0
        self.turn_ready_time = 0

        self.show_inventory = False
        self.show_stats = False
        self.show_shop = False
        self.show_skill_selection = False
        self.return_state_after_level_up = "MAIN_HUB"
        self.game_state = "MAIN_HUB"
    def start_adventure(self):
        self.show_inventory = False
        self.show_stats = False
        self.show_shop = False
        self.show_skill_selection = False

        self.return_state_after_level_up = "OVERWORLD"
        self.load_map(1)
        self.game_state = "OVERWORLD"

    def gain_skill_exp(self, amount=25):
        if not self.equipped_skill:
            return

        skill_data = self.skill_paths[self.equipped_skill]
        if skill_data["mastery"] >= 10:
            return
        skill_data["skill_exp"] += amount
        self.command_log.append(
            f"[SKILL EXP] {self.equipped_skill}: "
            f"{skill_data['skill_exp']}/{skill_data['exp_to_next_level']}")

        while (
            skill_data["skill_exp"] >= skill_data["exp_to_next_level"]
            and skill_data["mastery"] < 10
        ):
            skill_data["skill_exp"] -= skill_data["exp_to_next_level"]
            skill_data["mastery"] += 1

            skill_data["exp_to_next_level"] = int(skill_data["exp_to_next_level"] * 1.5 + 0.5)

            mastery = skill_data["mastery"]

            self.command_log.append(
            f"[SKILL LEVEL UP] {self.equipped_skill}: {mastery}/10")

            if mastery == 5:
                self.command_log.append("[SKILL TREE] Second Skill Unlocked!")

            if mastery == 10:
                if self.equipped_skill not in self.mastered_skills:
                    self.mastered_skills.append(self.equipped_skill)

                self.command_log.append("[SKILL TREE] Ultimate Unlocked!")
        if skill_data["mastery"] >= 10:
            skill_data["skill_exp"] = 0

    def update_skill_boost(self):
        if self.skill_boost_bonus > 0:
            if time.monotonic() >= self.skill_boost_end_time:
                self.skill_boost_bonus = 0
                self.skill_boost_end_time = 0
                self.command_log.append("[SKILL BOOST] Temporary Skill Boost has Expired!")

    def get_effective_skill_power(self):
        return self.player.skill_power + self.skill_boost_bonus

    def get_skill_boost_remaining(self):
        if self.skill_boost_bonus <= 0:
            return 0
        return max(0, self.skill_boost_end_time - time.monotonic())
    

    def draw_inventory(self):
        inventory_rect = pygame.Rect(250, 100, 600, 500)

        pygame.draw.rect(
            self.screen, (35, 35, 50),
            inventory_rect, border_radius=12
        )
        pygame.draw.rect(
            self.screen, (220, 220, 220),
            inventory_rect, 3, border_radius=12
        )

        title = FONT.render(
            "INVENTORY", True, (255, 255, 255)
        )
        self.screen.blit(title, (470, 120))

        gold_text = FONT.render(
            f"Gold: {self.inventory.gold}", True, (255, 215, 0)
        )
        self.screen.blit(gold_text, (290, 165))

        weapon_text = FONT.render(
            f"Weapon: {self.player.weapon or 'None'}", True, (220, 220, 220)
        )
        self.screen.blit(weapon_text, (290, 200))

        armor_text = FONT.render(
        f"Armor: {self.player.armor or 'None'}", True, (220, 220, 220)
        )
        self.screen.blit(armor_text, (290, 230))

        items = self.inventory.get_sorted_items()
        if not items:
            empty_text = FONT.render(
                "Your Inventory is Empty",
                True, (180, 180, 180)
            )
            self.screen.blit(empty_text, (290, 290))

        else:
            self.inventory_selected_index %= len(items)
            y = 280

            for index, (item_name, quantity) in enumerate(items):
                item_info = ITEM_DATA.get(item_name, {})
                rarity = item_info.get("Rarity", "Unknown")

                if index == self.inventory_selected_index:
                    item_color = (255,215, 0)
                    prefix = ">"
                else:
                    item_color = (255, 255, 255)
                    prefix = " "
                item_text = FONT.render(
                    f"{prefix}[{rarity}]{item_name} x {quantity}", True, item_color)
                self.screen.blit(item_text, (290, y))

                y += 35

                if y > 520:
                    break
            controls_text = FONT.render(
                "UP/DOWN: Select    SPACEBAR: Use       E: Equip        I: Close",
                True, (200, 200, 200)
            )
            self.screen.blit(controls_text, (300, 560))

    def draw_skill_selection(self):
        panel = pygame.Rect(150, 70, 800, 570)

        pygame.draw.rect(self.screen, (25, 25, 45), panel, border_radius=12)
        pygame.draw.rect(self.screen, YELLOW, panel, 3, border_radius=12)

        title = FONT_TITLE.render("SKILL TREE", True, YELLOW)
        self.screen.blit(title, (panel.centerx - title.get_width() // 2, 85))

        columns = [
            ("Fireball", 190, (255, 110, 40), "1"),
            ("Lightning Strike", 415, (80, 170, 255), "2"),
            ("Nature's Blessing", 640, (80, 220, 120), "3")
        ]

        for skill_name, x, color, key in columns:
            data = self.skill_paths[skill_name]
            mastery = data["mastery"]
            unlocked = skill_name in self.unlocked_skills
            equipped = self.equipped_skill == skill_name

            header = FONT_BOLD.render(skill_name, True, color)
            self.screen.blit(header, (x, 155))

            status = (
                "EQUIPPED" if equipped
                else "UNLOCKED" if unlocked
                else "LOCKED"
            )

            status_text = FONT.render(status, True, GREEN if unlocked else RED)
            self.screen.blit(status_text, (x, 185))

            pygame.draw.rect(
                self.screen, (60, 60, 60),
                (x, 220, 160, 12)
            )
            pygame.draw.rect(
                self.screen, color,
                (x, 220, int(160 * mastery / 10), 12)
            )

            mastery_text = FONT.render(f"Mastery: {mastery}/10", True, WHITE)
            self.screen.blit(mastery_text, (x, 240))

            if mastery >= 10:
                exp_text = FONT.render("EXP: MAX LEVEL", True, YELLOW)
            else: 
                remaining_exp = max(
                    0,
                    data["exp_to_next_level"] - data["skill_exp"]
                )
                exp_text = FONT.render(
                    f" EXP to Level: {data["skill_exp"]}/{data["exp_to_next_level"]}", 
                    True, YELLOW)
            self.screen.blit(exp_text, (x, 260))

            previous_y = 300

            for index, (ability, required) in enumerate(data["abilities"]):
                ability_unlocked = (unlocked and mastery >= required)
                node_rect = pygame.Rect(x, previous_y, 165, 55)
                node_color = (
                    (45, 110, 65)
                    if ability_unlocked
                    else (65, 65, 75)
                )

                pygame.draw.line(
                    self.screen, color,
                    (x + 82, previous_y - 20),
                    (x + 82, previous_y),
                    3
                )

                pygame.draw.rect(
                    self.screen, node_color,
                    node_rect, border_radius=7
                )
                pygame.draw.rect(
                    self.screen, color,
                    node_rect, 2, border_radius=7
                )
                ability_text = FONT.render(
                    ability, True, WHITE
                )
                self.screen.blit(
                    ability_text,
                    (
                        node_rect.centerx -
                        ability_text.get_width() // 2,
                        node_rect.y + 5
                    )
                )

                level_text = FONT.render(f"Mastery {required}", True, YELLOW)
                self.screen.blit(
                    level_text,
                    (
                        node_rect.centerx -
                        level_text.get_width() // 2,
                        node_rect.y + 30
                    )
                )

                previous_y += 85

            if unlocked:
                equip_text = FONT_BOLD.render(
                    f"[{key}] Equip Path",
                    True, YELLOW
                )
            else:
                equip_text = FONT.render(
                    "Not Unlocked",
                    True, RED
                )
            self.screen.blit(
                equip_text, (x, 555)
            )

        controls = FONT.render(
            "Press 1, 2, or 3 to equip an unlocked path | T or ESC: Close",
            True, WHITE
        )

        self.screen.blit(
            controls,
            (
                panel.centerx - controls.get_width() // 2,
                610
            )
        )

    def confirm_skill_choice(self, skill_name):
        available_skills = [
            "Fireball",
            "Lightning Strike",
            "Nature's Blessing"
        ]
        if skill_name not in available_skills:
            return
        if self.skill_path_locked:
            return
        if not self.pending_skill_item:
            return
        if not self.inventory.has_item(self.pending_skill_item):
            self.command_log.append("[SKILL] Skill orb not found!")
            return

        self.inventory.remove_item(self.pending_skill_item)
        self.equipped_skill = skill_name
        self.unlocked_skills.append(skill_name)
        self.skill_path_locked = True
        self.skill_mastery = 0
        self.show_skill_selection = False
        self.pending_skill_choice = None
        self.pending_skill_item = None
        self.command_log.append(f" [NEW SKILL] {skill_name} unlocked and equipped!")

    def gain_skill_mastery(self):
        if not self.equipped_skill:
            self.command_log.append("[MASTERY ERROR] No skill is equipped")
            return

        if self.equipped_skill not in self.skill_paths:
            self.command_log.append(f"[MASTERY ERROR] Invalid Skill: {self.equipped_skill}")
            return

        skill_data = self.skill_paths[self.equipped_skill]

        if skill_data["mastery"] >= 10:
            self.command_log.append("[MASTERY] This skill is already maxed!")
            return

        skill_data["mastery"] += 1
        mastery = skill_data['mastery']
        self.command_log.append(f"[MASTERY]{self.equipped_skill}: {mastery}/10")

        if mastery == 5:
            self.command_log.append("[SKILL TREE] Second Skill Unlocked!")

        if mastery == 10:
            if self.equipped_skill not in self.mastered_skills:
                self.mastered_skills.append(self.equipped_skill)
                self.command_log.append("[SKILL TREE] Ultimate Unlocked")

    def draw_stats(self):
        center_x = WIDTH // 2
        center_y = HEIGHT // 2
        radius = 145

        stats = [
            ("MELEE", self.player.attack_power, 20),
            ("SKILLS", self.player.skill_power, 20),
            ("DEFENSE", self.player.defense + self.player.armor_bonus, 20),
            ("ATTACK", self.player.attack_power + self.player.weapon_bonus, 40),
            ("EXP", self.player.exp, self.player.exp_to_next_level)
        ]
        panel = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        panel.fill((0, 0, 0, 190))
        self.screen.blit(panel, (0, 0))

        points = []
        total_stats = len(stats)

        for i, (name, value, maximum) in enumerate(stats):
            angle = math.radians(-90 + i * (360 / total_stats))
            ratio = min(value / max(maximum, 1), 1.0)
            if value > 0:
                ratio = max(ratio, 0.55)

            x = center_x + math.cos(angle) * radius * ratio
            y = center_y + math.sin(angle) * radius * ratio
            points.append((x,y))

        outer_points = []
        for i in range(total_stats):
            angle = math.radians(-90 + i * (360 / total_stats))
            x = center_x + math.cos(angle) * radius
            y = center_y + math.sin(angle) * radius
            outer_points.append((x,y))

        pygame.draw.polygon(
            self.screen, (100, 160, 200), outer_points, 2
        )
        pygame.draw.polygon(
            self.screen, (50, 180, 220), points
        )
        pygame.draw.polygon(
            self.screen, (120, 220, 255), points, 3
        )

        for i, (name, value, maximum) in enumerate(stats):
            angle = math.radians(-90 + i * (360 / total_stats))
            x = center_x + math. cos(angle) * (radius + 60)
            y = center_y + math.sin(angle) * (radius + 60) 

            label = FONT_BOLD.render( f"{name}: {value}", True, WHITE)
            self.screen.blit(
                label, 
                (int(x- label.get_width() / 2),
                int(y - label.get_height() / 2))
            )
        close_text = FONT.render(
            "Press C or ESC to close.", True, WHITE
        )

        self.screen.blit(
            close_text,
            (center_x - close_text.get_width() // 2, 
             center_y + radius + 65)
        )
    
    def draw_character_status(self):
        panel_x = WIDTH - STATUS_PANEL_WIDTH
        panel = pygame.Rect(panel_x, 0, STATUS_PANEL_WIDTH, HEIGHT)

        # Panel background
        pygame.draw.rect(self.screen, (20, 27, 42), panel)
        pygame.draw.line(
            self.screen, (160, 135, 85),
            (panel_x, 0), (panel_x, HEIGHT), 3
        )

        x = panel_x + 20
        y = 20
        content_width = STATUS_PANEL_WIDTH - 40

        # Panel title
        title = FONT_BOLD.render("CHARACTER STATUS", True, YELLOW)
        self.screen.blit(title, (x, y))
        y += 45

        # Character portrait
        portrait = self.selection_sprites.get(self.selected_gender)
        if portrait:
            portrait = pygame.transform.scale(portrait, (100, 100))
            self.screen.blit(portrait, (panel_x + 100, y))

        y += 110

        # Character name and level
        name = FONT_BOLD.render(self.player.name, True, WHITE)
        self.screen.blit(name, (x, y))
        y += 25

        level = FONT.render(
            f"LEVEL {self.player.level}", True, YELLOW
        )
        self.screen.blit(level, (x, y))
        y += 40

        # HP BAR
        hp = max(0, self.player.hp)
        max_hp = max(1, self.player.max_hp)
        hp_ratio = min(hp / max_hp, 1)

        hp_text = FONT_BOLD.render(
            f"HEALTH: {hp}/{max_hp}", True, (255, 120, 120)
        )
        self.screen.blit(hp_text, (x, y))
        y += 25

        bar_rect = pygame.Rect(x, y, content_width, 12)
        pygame.draw.rect(self.screen, (65, 40, 45), bar_rect)
        pygame.draw.rect(
            self.screen, (220, 65, 75),
            (x, y, int(content_width * hp_ratio), 12)
        )
        y += 35

        # EXP BAR
        exp = max(0, self.player.exp)
        exp_required = max(1, self.player.exp_to_next_level)
        exp_ratio = min(exp / exp_required, 1)

        exp_text = FONT_BOLD.render(
            f"EXP: {exp}/{exp_required}", True, (240, 205, 100)
        )
        self.screen.blit(exp_text, (x, y))
        y += 25

        pygame.draw.rect(
            self.screen, (65, 55, 35),
            (x, y, content_width, 12)
        )
        pygame.draw.rect(
            self.screen, (230, 185, 65),
            (x, y, int(content_width * exp_ratio), 12)
        )
        y += 40

        # EQUIPMENT
        pygame.draw.line(
        self.screen, (90, 105, 125),
            (x, y), (x + content_width, y), 1
        )
        y += 15

        heading = FONT_BOLD.render("EQUIPMENT", True, YELLOW)
        self.screen.blit(heading, (x, y))
        y += 30

        weapon = FONT.render(
            f"Weapon: {self.player.weapon or 'None'}", True, WHITE
        )
        self.screen.blit(weapon, (x, y))
        y += 25

        armor = FONT.render(
            f"Armor: {self.player.armor or 'None'}", True, WHITE
        )
        self.screen.blit(armor, (x, y))
        y += 40

        # ATTRIBUTES
        pygame.draw.line(
            self.screen, (90, 105, 125),
            (x, y), (x + content_width, y), 1
        )
        y += 15

        heading = FONT_BOLD.render("ATTRIBUTES", True, YELLOW)
        self.screen.blit(heading, (x, y))
        y += 30

        stats = [
            ("Attack", self.player.attack_power + self.player.weapon_bonus),
            ("Defense", self.player.defense + self.player.armor_bonus),
            ("Skill Power", self.get_effective_skill_power())
        ]

        for stat_name, value in stats:
            stat_text = FONT.render(
                f"{stat_name}: {value}", True, WHITE
            )
            self.screen.blit(stat_text, (x, y))
            y += 25

        y += 15

        # EQUIPPED SKILL
        pygame.draw.line(
            self.screen, (90, 105, 125),
            (x, y), (x + content_width, y), 1
        )
        y += 15

        heading = FONT_BOLD.render("EQUIPPED SKILL", True, YELLOW)
        self.screen.blit(heading, (x, y))
        y += 30

        if self.equipped_skill:
            skill_text = FONT.render(
                self.equipped_skill, True, (100, 200, 255)
            )
            self.screen.blit(skill_text, (x, y))
            y += 25
    
            skill_data = self.skill_paths.get(self.equipped_skill, {})
            mastery = skill_data.get("mastery", 0)

            mastery_text = FONT.render(
                f"Mastery: {mastery}/10", True, WHITE
            )
            self.screen.blit(mastery_text, (x, y))
            y += 25

            mastery_ratio = min(mastery / 10, 1)

            pygame.draw.rect(
                self.screen, (50, 55, 70),
                (x, y, content_width, 10)
            )
            pygame.draw.rect(
                self.screen, (80, 170, 230),
                (x, y, int(content_width * mastery_ratio), 10)
            )
        else:
            none_text = FONT.render(
                "No skill equipped", True, (170, 170, 170)
            )
            self.screen.blit(none_text, (x, y))

    def gain_exp(self, amount):
        self.player.exp += amount

        self.command_log.append(f"[EXP GAIN] You gained {amount} EXP, Explore more to Level Up!")

        while self.player.exp >= self.player.exp_to_next_level:
            self.player.exp -= self.player.exp_to_next_level
            self.player.level += 1
            self.player.upgrade_points += 1
            self.player.exp_to_next_level = int(self.player.exp_to_next_level * 1.5)
            self.command_log.append(f"[LEVEL UP] Congratulations! {self.player.name} is now Level {self.player.level}!")

        if self.player.upgrade_points > 0:
            self.game_state = "LEVEL_UP"

    def upgrade_player(self, choice):
        if self.player.upgrade_points <= 0:
            return

        if choice == "melee":
            self.player.attack_power += 5
            self.command_log.append(f"[UPGRADE] You've Upgraded Melee Attack! +5 Melee Power")

        elif choice == "skills":
            self.player.skill_power += 5
            self.command_log.append(f"[UPGRADE] You've Upgraded Skill Power! +5 Skill Power")
        elif choice == "defense":
            self.player.max_hp += 20
            self.player.hp += 20
            self.command_log.append(f"[UPGRADE] Maximum HP +20!")
        else:
            return

        self.player.upgrade_points -= 1

        if self.player.upgrade_points > 0:
            self.game_state = "LEVEL_UP"
        else:
            self.game_state = self.return_state_after_level_up

    def equip_skill_path(self, skill_name):
        if skill_name not in self.unlocked_skills:
            self.command_log.append("[SKILL] This skill path is still locked!")
            return

        self.equipped_skill = skill_name
        self.command_log.append(f"[SKILL EQUIPPED] {skill_name} equipped!")


    def load_map(self, map_id):
        self.current_map_id = map_id
        theme = MAP_THEMES[map_id]
        self.grid_map = GridMap(GRID_SIZE, theme["obstacles"])
        self.enemy = None

        if self.player:
            self.player.set_position(1, 1)
        self.units = [self.player]

        self.explored_tiles = set()
        self.pending_tile_event = None

        self.winner = None
        self.undo_stack.clear()
        self.command_log = [f"[SYSTEM] Lumipat sa {theme['name']}!"]

    def load_battle_background(self, map_id):
        filename = BATTLE_BACKGROUND_FILES.get(map_id)

        self.battle_attack_bg = None

        if filename:
            bg_path = os.path.join(BACKGROUNDS_DIR, filename)

            if os.path.exists(bg_path):
                bg_image = pygame.image.load(bg_path).convert()

                scale = max(
                    WIDTH / bg_image.get_width(),
                    HEIGHT / bg_image.get_height()
                )

                new_width = int(bg_image.get_width() * scale)
                new_height = int(bg_image.get_height() * scale)

                bg_image = pygame.transform.scale(
                    bg_image, (new_width, new_height)
                )

                crop_x = (new_width - WIDTH) // 2
                crop_y = (new_height - HEIGHT) // 2

                self.battle_attack_bg = bg_image.subsurface(
                    pygame.Rect(crop_x, crop_y, WIDTH, HEIGHT)
                ).copy()
            else:
                print(f"[WARNING] Battle background not found: {bg_path}")

            # Heavy blur for Map 1 and Map 2
            if map_id in (1, 2):
                self.battle_attack_bg = pygame.transform.smoothscale(
                    self.battle_attack_bg,
                    (WIDTH // 30, HEIGHT // 30)
                )

                self.battle_attack_bg = pygame.transform.smoothscale(
                    self.battle_attack_bg,
                    (WIDTH, HEIGHT)
                )

    def enter_battle_scene(self):
        self.overworld_position = (self.player.x, self.player.y)
        self.game_state = "BATTLE"
        self.load_battle_background(self.current_map_id)
        theme = MAP_THEMES[self.current_map_id]
        self.command_log.append(f"[BATTLE] Sagupaan laban sa {theme['enemy_name']}!")

        # Stop previous movement
        for unit in (self.player, self.enemy):
            unit.is_moving = False
            unit.walk_frame = 0
            unit.animation_timer = 0

        # Player position
        self.player.pixel_x = 185
        self.player.pixel_y = 260
        self.player.target_pixel_x = self.player.pixel_x
        self.player.target_pixel_y = self.player.pixel_y
        self.player.facing_row = 3

        # Enemy position
        self.enemy.pixel_x = 785
        self.enemy.pixel_y = 260
        self.enemy.target_pixel_x = self.enemy.pixel_x
        self.enemy.target_pixel_y = self.enemy.pixel_y
        self.enemy.facing_row = 1  # Face left

        self.current_state = "PLAYER_TURN"
        self.turn_ready_time = time.monotonic()

    def leave_battle(self):
        x, y = self.overworld_position
        self.player.set_position(x,y)

        tile_key = (self.current_map_id, x, y)
        if tile_key in self.tile_encounters:
            encounter = self.tile_encounters[tile_key]

            if encounter["type"] == "enemy" and not encounter["defeated"]:
                encounter["last_regen_time"] = time.monotonic()

        self.game_state = "OVERWORLD"
        self.enemy = None
        self.units = [self.player]
        self.winner = None
        self.current_state = "PLAYER_TURN"
        self.player_last_regen_time = time.monotonic()
        self.player.set_position(self.player.x, self.player.y)
        self.command_log.append("[BATTLE] You retreated! Recover and Proceed to Battle when ready.")

    def respawn_or_next_map(self, next_map_id):
        target_theme = MAP_THEMES[next_map_id]
        if self.player.level < target_theme["required_level"]:
            self.command_log.append(
                f"[BABALA] Kailangan mo ng Level {target_theme['required_level']} para makapasok dito!")
            return
        self.load_map(next_map_id)
        self.game_state = "OVERWORLD"

    def perform_move(self, new_x, new_y):
        old_x, old_y = self.player.x, self.player.y
        self.undo_stack.append((old_x, old_y))
        self.player.start_moving_to(new_x, new_y)
        self.pending_tile_event = (new_x, new_y)
        self.command_log.append(f"Lumipat sa ({new_x}, {new_y})")

    def resolve_title_event(self):
        if self.pending_tile_event is None:
            return
        if self.player.is_moving:
            return

        tile = self.pending_tile_event
        self.pending_tile_event = None
        portal = MAP_THEMES[self.current_map_id].get("portal")

        if portal and tile == portal:
            next_map_id = self.current_map_id + 1
            if next_map_id in MAP_THEMES:
                required_level = MAP_THEMES[next_map_id]["required_level"]
                if self.player.level >= required_level:
                    self.command_log.append("[PORTAL] Entering Next Area!")
                    self.respawn_or_next_map(next_map_id)
                else:
                    self.command_log.append(
                        f"[PORTAL] You need Level {required_level} to enter!"
                    )

        tile_key = (self.current_map_id, tile[0], tile[1])
        saved_encounter = self.tile_encounters.get(tile_key)

        if saved_encounter:
            if saved_encounter["type"] == "enemy":
                if not saved_encounter["defeated"]:
                    self.enemy = saved_encounter["enemy"]
                    saved_encounter["last_regen_time"] = None
                    self.units = [self.player, self.enemy]
                    self.enter_battle_scene()
                return
            return
        self.explored_tiles.add(tile)
        event_type = self.encounter_manager.get_random_encounter()

        if event_type == "enemy":
            self.spawn_enemy()

        elif event_type == "chest":
            self.open_chest()
            self.tile_encounters[tile_key] = {
                "type": "chest",
                "Collected": True
            }

        elif event_type == "special":
            self.rare_item_drop()
            self.tile_encounters[tile_key] = {
                "type": "special",
                "collected": True
            }
        else:
            self.tile_encounters[tile_key] = {
            "type": "nothing"
        }
        self.command_log.append(
            "[EXPLORE MORE] Nothing found here, keep exploring!"
        )

    def spawn_enemy(self):
        tile_key = (
            self.current_map_id,
            self.player.x, 
            self.player.y
        )

        saved_encounter = self.tile_encounters.get(tile_key)
        if saved_encounter and saved_encounter["type"] == "enemy":
            self.enemy = saved_encounter["enemy"]

        else: 
            enemy_pool = MAP_ENEMY_POOLS.get(
                self.current_map_id,
                [MAP_THEMES[self.current_map_id]["enemy_name"]]
            )

            enemy_name = random.choice(enemy_pool)
            enemy_data = ENEMY_ROSTER[enemy_name]

            self.enemy = Unit(
                enemy_name, self.player.x, self.player.y,
                is_player=False, 
                level=enemy_data["level"],
                max_hp=enemy_data["hp"],
                attack=enemy_data["attack"]
            )

            self.tile_encounters[tile_key] = {
                "type": "enemy",
                "enemy": self.enemy,
                "defeated": False,
                "last_regen_time": None
            }
        self.units = [self.player, self.enemy]
        self.command_log.append(f"[ENEMY SPOTTED] A {self.enemy.name} has appeared. Prepare for Battle!")
        self.enter_battle_scene()

    def spawn_random_enemy_tile(self):
        if random.random() > 0.35:
            self.command_log.append("[ENEMY SPAWN] No other enemy appeared.")
            return
        
        available_tiles = []

        for y in range(GRID_SIZE):
            for x in range(GRID_SIZE):
                tile_key = (self.current_map_id, x, y)

                if (x, y) == (self.player.x, self.player.y):
                    continue

                if self.grid_map.is_obstacle(x, y):
                    continue

                if tile_key in self.tile_encounters:
                    continue

                available_tiles.append((x, y))

        if not available_tiles:
            self.command_log.append(
                "[ENEMY SPAWN] No available tile for another enemy."
            )
            return
        enemy_pool = MAP_ENEMY_POOLS.get(
            self.current_map_id, 
            [MAP_THEMES[self.current_map_id]["enemy_name"]]
        )
        enemy_name = random.choice(enemy_pool)
        enemy_data = ENEMY_ROSTER[enemy_name]

        spawn_x, spawn_y = random.choice(available_tiles)

        new_enemy = Unit(
            enemy_name, spawn_x, spawn_y,
            is_player=False,
            level=enemy_data["level"],
            max_hp=enemy_data["hp"],
            attack=enemy_data["attack"]
        )

        tile_key = (self.current_map_id, spawn_x, spawn_y)

        self.tile_encounters[tile_key] = {
            "type": "enemy",
            "enemy": new_enemy,
            "defeated": False,
            "last_regen_time": time.monotonic()
        }

        self.command_log.append(
            f"[ENEMY SPAWN] Another {new_enemy.name} appeared "
            f"at tile ({spawn_x}, {spawn_y})!"
        )

    def open_chest(self):
        gold_found = random.randint(10, 50)
        self.inventory.add_gold(gold_found)

        self.command_log.append(f"[LUCKY FOUND] {gold_found} Gold have been found!")

        # Chances of Acquisition of Items
        if random.random() < 0.5:
            item = random.choice([
                "Health Potion",
                "Health Boost",
                "Iron Sword",
                "EXP Boost",
                "Fire Fruit",
                "Lightning Book",
                "Nature's Blessing"
            ])
            self.inventory.add_item(item)
            self.command_log.append(f"[LUCKY FOUND] {item} has been found!")

    def rare_item_drop(self):
        item = random.choice([
            "EXP Boost",
            "Health Boost",
            "Skill Boost",
            "Fire Fruit",
            "Lightning Book",
            "Nature's Blessing",
            "Steel Armor",
            "Nightfall"
        ])
        self.inventory.add_item(item)
        self.command_log.append(f"[RARE DROP] {item} has been found!")

    def use_inventory_item(self, item_name):
        if not self.inventory.has_item(item_name):
            self.command_log.append("[ITEM NOT FOUND] No item has been found!")
            return
        item_data = ITEM_DATA.get(item_name)

        if not item_data:
            return
        if item_data["Type"] != "Consumable":
            self.command_log.append(f"[ITEM]{item_name} must be equipped instead!")
            return

        effect = item_data.get("Effect")
        value = item_data.get("Value", 0)

        if effect == "Heal":
            if self.player.hp >= self.player.max_hp:
                self.command_log.append("[HEAL] HP is already full.")
                return
            
            old_hp = self.player.hp
            self.player.hp = min(self.player.max_hp, self.player.hp + value)
            recovered = self.player.hp - old_hp
            self.inventory.remove_item(item_name)
            self.command_log.append(f"[ITEM USED] {item_name}: + {recovered} HP!")

        elif effect == "EXP":
            self.inventory.remove_item(item_name)
            self.command_log.append(f"[ITEM USED] {item_name}: + {value} EXP!")
            self.gain_exp(value)

        elif effect == "Skill Power":
            self.inventory.remove_item(item_name)
            self.skill_boost_bonus = value
            self.skill_boost_end_time = time.monotonic() + 120
            self.command_log.append(f"[ITEM USED] {item_name:} +{value} Skill Power for 2 minutes")

        elif effect == "Skill Orb":
            skill_name = item_data.get("Skill")

            if skill_name not in self.skill_paths:
                self.command_log.append("[SKILL] Invalid Skill Item!")
                return

            if skill_name in self.unlocked_skills:
                self.command_log.append(f"[SKILL] {skill_name} is already unlocked!")
                return
            
            self.inventory.remove_item(item_name)
            self.unlocked_skills.append(skill_name)
            self.equipped_skill = skill_name
            self.command_log.append(f"[SKILL UNLOCKED] {skill_name} unlocked and equiped")
            self.show_inventory = False
        
    def equip_inventory_item(self, item_name):
        if not self.inventory.has_item(item_name):
            self.command_log.append("[EQUIPMENT] Item not found!")
            return

        item_data = ITEM_DATA.get(item_name)
        if not item_data:
            return

        item_type = item_data["Type"]

        if item_type == "Weapon":
            old_weapon = self.player.weapon
            self.inventory.remove_item(item_name)
            self.player.equip_weapon(item_name, item_data.get("Attack Bonus", 0))

            if old_weapon:
                self.inventory.add_item(old_weapon)
            self.command_log.append(f"[ITEM EQUIPPED] {item_name} has been equipped")

        elif item_type == "Armor":
            old_armor = self.player.armor
            self.inventory.remove_item(item_name)
            self.player.equip_armor(item_name, item_data.get("Defense Bonus", 0))

            if old_armor:
                self.inventory.add_item(old_armor)

            self.command_log.append(f"[ITEM EQUIPPED]{item_name} has been equipped")
        elif item_type == "Skill":
            skill_name = item_data.get("Skill")

            if skill_name not in self.skill_paths:
                self.command_log.append("[SKILL] Invalid skill path!")
                return
            if skill_name not in self.unlocked_skills:
                self.unlocked_skills.append(skill_name)
                self.command_log.append(f"[SKILL UNLOCKED] {skill_name}")
            self.equipped_skill = skill_name
            self.command_log.append(f"[EQUIPPED] Skill: {skill_name}")
            self.show_inventory = False

        else:
            self.command_log.append("[EQUIPMENT] Item cannot be equipped!")
            
    def open_shop(self):
        self.show_shop = True
        self.show_inventory = False
        self.show_stats = False
        self.show_skill_selection = False
        self.shop_mode = "BUY"
        self.shop_selected_index = 0
        self.command_log.append("[SHOP] Welcome to the Shop!")

    def get_shop_items(self):
        if self.shop_mode == "BUY":
            return list(ITEM_DATA.keys())
        return list(self.inventory.items.keys())

    def buy_shop_item(self, item_name):
        item_data = ITEM_DATA.get(item_name)
        if not item_data:
            return

        price = item_data.get("Buy Price", 0)

        if not self.inventory.spend_gold(price):
            self.command_log.append(f"[SHOP] Not enough gold to buy {item_name}!")
            return
        self.inventory.add_item(item_name)
        self.command_log.append(f"[SHOP] Purchased {item_name} for {price} Gold")

    def sell_shop_item(self, item_name):
        if not self.inventory.has_item(item_name):
            self.command_log.append("[SHOP] You do not own this item!")
            return

        item_data = ITEM_DATA.get(item_name, {})
        price = item_data.get("Sell Price", 0)

        if price <= 0:
            self.command_log.append(f" [SHOP] {item_name} cannot be sold!")
            return
        if self.inventory.remove_item(item_name):
            self.inventory.add_gold(price)
        self.command_log.append(f"[SHOP] Sold {item_name} for {price} Gold.")

    def draw_shop(self):
        panel = pygame.Rect(200, 60, 750, 600)
        pygame.draw.rect(
            self.screen, (30, 30, 48),
            panel, border_radius=12
        )
        pygame.draw.rect(
            self.screen, YELLOW,
            panel, 3, border_radius=12
        )
        title = FONT_TITLE.render("CHRONOGRID SHOP", True, YELLOW)
        self.screen.blit(
            title, (panel.centerx - title.get_width() // 2, 80)
        )
        gold_text = FONT_BOLD.render(
            f"Gold: {self.inventory.gold}", True, YELLOW
        )
        self.screen.blit(gold_text, (240, 140))

        mode_text = FONT_BOLD.render(
            f"MODE: {self.shop_mode}", 
            True, GREEN if self.shop_mode == "BUY" else RED
        )
        self.screen.blit(mode_text, (650, 140))

        items = self.get_shop_items()

        if not items:
            empty_text = FONT.render(
                "No items available.", 
                True, WHITE
            )
            self.screen.blit(empty_text, (250, 230))

        else: 
            self.shop_selected_index %= len(items)

            for index, item_name in enumerate(items):
                item_data = ITEM_DATA.get(item_name, {})
                rarity = item_data.get("Rarity", "Unknown")

                if self.shop_mode == "BUY":
                    price = item_data.get("Buy Price", 0)
                    quantity = self.inventory.items.get(item_name, 0)
                    detail = f"Price {price} Gold | Owned {quantity}"
                else:
                    price = item_data.get("Sell Price", 0)
                    quantity = self.inventory.items.get(item_name, 0)
                    detail = f"Sell: {price} Gold | Quantity: {quantity}"
                color = YELLOW if index == self.shop_selected_index else WHITE
                item_text = FONT.render(
                    f"{'>' if index == self.shop_selected_index else ' '}"
                    f"[{rarity}] {item_name}",
                    True, color
                )
                self.screen.blit(item_text, (245, 200 + index * 32))
                detail_text = FONT.render(detail, True, (190, 190, 190))
                self.screen.blit(detail_text, (620, 200 + index * 32))
            selected_item = items[self.shop_selected_index]
            selected_data = ITEM_DATA.get(selected_item, {})
            description = FONT.render(
                selected_data.get("Description", ""),
                True, WHITE
                )
            self.screen.blit(description, (245, 535))

        controls = FONT.render(
            "UP/DOWN: Select | ENTER: Buy/Sell | TAB: Switch Mode",
            True, WHITE
        )
        self.screen.blit(controls, (245, 575))
        close_text = FONT.render(
            "P or ESC: Close Shop", True, YELLOW
        )
        self.screen.blit(close_text, (245, 610))
            
    def undo_last_move(self):
        if self.game_state == "OVERWORLD" and self.undo_stack and not self.player.is_moving:
            prev_x, prev_y = self.undo_stack.pop()
            self.player.set_position(prev_x, prev_y)
            self.command_log.append(f"[UNDO] Bumalik sa posisyong ({prev_x}, {prev_y})")
        elif self.game_state == "BATTLE":
            self.command_log.append("[UNDO] Hindi pwede mag-undo habang nasa Battle Arena!")
        else:
            self.command_log.append("[UNDO] Walang nakaraang galaw para i-undo.")

    def run(self):
        while True:
            self.update_skill_boost()

            if self.game_state == "START_MENU":
                self.handle_start_menu_events()
                self.render_start_menu()

            elif self.game_state == "SELECTION":
                self.handle_selection_events()
                self.render_selection_screen()

            elif self.game_state == "MAIN_HUB":
                self.handle_main_hub_events()
                self.player.update_animation()
                self.render_main_hub()

            elif self.game_state == "OVERWORLD":
                self.handle_overworld_events()
                self.update_overworld()
                self.update_recovery()
                self.render_overworld()

            elif self.game_state == "BATTLE":
                self.handle_battle_events()

                if self.game_state == "BATTLE":
                    self.update_battle()
                    if self.game_state == "BATTLE":
                        self.render_battle()

            elif self.game_state == "LEVEL_UP":
                self.handle_level_up_events()
                self.render_level_up()
            self.clock.tick(60)

    def handle_start_menu_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    self.game_state = "SELECTION"
                elif event.key == pygame.K_ESCAPE:
                    pygame.quit()
                    sys.exit()
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = pygame.mouse.get_pos()
                if self.start_btn_rect.collidepoint(pos):
                    self.game_state = "SELECTION"
                elif self.exit_btn_rect.collidepoint(pos):
                    pygame.quit()
                    sys.exit()

    def render_start_menu(self):
        if self.selection_background:
            self.screen.blit(self.selection_background, (0, 0))
        else:
            self.screen.fill((20, 24, 33))

        panel = pygame.Surface((500, 340), pygame.SRCALPHA)
        pygame.draw.rect(panel, (15, 25, 25, 205), (0, 0, 500, 340), border_radius=18)
        self.screen.blit(panel, (WIDTH // 2 - 250, HEIGHT // 2 - 170))
        pygame.draw.rect(
            self.screen,
            (190, 165, 95),
            (WIDTH // 2 - 250, HEIGHT // 2 - 170, 500, 340),
            width=3,
            border_radius=18,
        )

        title_top = FONT_TITLE.render("ChronoGrid:", True, YELLOW)
        self.screen.blit(
            title_top,
            (WIDTH // 2 - title_top.get_width() // 2, HEIGHT // 2 - 155)
        )

        title_bottom = FONT_BOLD.render("Multi-Map Portal RPG", True, WHITE)
        self.screen.blit(
            title_bottom,
            (WIDTH // 2 - title_bottom.get_width() // 2, HEIGHT // 2 - 95)
        )

        mouse_pos = pygame.mouse.get_pos()
        for rect, label in ((self.start_btn_rect, "START"), (self.exit_btn_rect, "EXIT")):
            hovered = rect.collidepoint(mouse_pos)
            fill = (60, 120, 80) if hovered else PANEL_BG
            border = YELLOW if hovered else (190, 165, 95)
            pygame.draw.rect(self.screen, fill, rect, border_radius=10)
            pygame.draw.rect(self.screen, border, rect, 2, border_radius=10)
            txt = FONT_BOLD.render(label, True, WHITE)
            self.screen.blit(txt, (rect.centerx - txt.get_width() // 2, rect.centery - txt.get_height() // 2))

        pygame.display.flip()

    def handle_selection_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_1 or event.key == pygame.K_m:
                    self.init_game("Male")
                elif event.key == pygame.K_2 or event.key == pygame.K_f:
                    self.init_game("Female")
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = pygame.mouse.get_pos()
                if 300 <= pos[0] <= 520 and 280 <= pos[1] <= 490:
                    self.init_game("Male")
                elif 620 <= pos[0] <= 840 and 280 <= pos[1] <= 490:
                    self.init_game("Female")

    def handle_main_hub_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.show_inventory = False
                    self.show_stats = False
                    self.show_shop = False
                    self.show_skill_selection = False
                elif event.key == pygame.K_RETURN:
                    if not any([
                        self.show_inventory,
                        self.show_stats, 
                        self.show_shop,
                        self.show_skill_selection 
                    ]):
                        self.start_adventure()
                elif self.show_inventory:
                    if event.key == pygame.K_UP:
                        items = self.inventory.get_sorted_items()
                        if items:
                            self.inventory_selected_index = (
                                self.inventory_selected_index - 1
                            ) % len(items)
                    elif event.key == pygame.K_DOWN:
                        items = self.inventory.get_sorted_items()
                        if items:
                            self.inventory_selected_index = (
                                self.inventory_selected_index - 1
                            ) % len(items)
                    elif event.key == pygame.K_SPACE:
                        items = self.inventory.get_sorted_items()
                        if items:
                            item = items[self.inventory_selected_index][0]
                            self.use_inventory_item(item)
                    elif event.key == pygame.K_e:
                        items = self.inventory.get_sorted_items()
                        if items:
                            item = items[self.inventory_selected_index][0]
                            self.equip_inventory_item(item)
                    elif event.key == pygame.K_i:
                        self.show_inventory = False

                elif self.show_shop:
                    if event.key == pygame.K_TAB:
                        self.shop_mode = (
                            "SELL" if self.shop_mode == "BUY" else "BUY"
                        )
                        self.shop_selected_index = 0
                    elif event.key in (pygame.K_UP, pygame.K_DOWN):
                        items = self.get_shop_items()
                        if items:
                            change = -1 if event.key == pygame.K_UP else 1
                            self.shop_selected_index = (
                                self.shop_selected_index + change
                            ) % len(items)
                    elif event.key == pygame.K_RETURN:
                        items = self.get_shop_items()
                        if items:
                            item = items[self.shop_selected_index]
                            if self.shop_mode == "BUY":
                                self.buy_shop_item(item)
                            else:
                                self.sell_shop_item(item)

                                remaining = self.get_shop_items()
                                self.shop_selected_index = (
                                    self.shop_selected_index % len(remaining)
                                    if remaining else 0
                                )
                    elif event.key == pygame.K_p:
                        self.show_shop = False

                elif self.show_skill_selection:
                    if event.key == pygame.K_1:
                        self.equip_skill_path("Fireball")
                    elif event.key == pygame.K_2:
                        self.equip_skill_path("Lightning Strike")
                    elif event.key == pygame.K_3:
                        self.equip_skill_path("Nature's Blessing")
                    elif event.key == pygame.K_t:
                        self.show_skill_selection = False
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = event.pos
                if any([
                    self.show_inventory,
                    self.show_stats,
                    self.show_shop,
                    self.show_skill_selection
                ]):
                    continue
                if self.hub_play_btn.collidepoint(pos):
                    self.start_adventure()
                elif self.hub_inventory_btn.collidepoint(pos):
                    self.show_inventory = True
                elif self.hub_shop_btn.collidepoint(pos):
                    self.open_shop()
                elif self.hub_skill_btn.collidepoint(pos):
                    self.show_skill_selection = True
                elif self.hub_stats_btn.collidepoint(pos):
                    self.show_stats = True
                elif self.hub_upgrade_btn.collidepoint(pos):
                    if self.player.upgrade_points > 0:
                        self.return_state_after_level_up = "MAIN_HUB"
                        self.game_state = "LEVEL_UP"
                    else:
                        self.command_log.append("[UPGRADE] No upgrade points available.")
                elif self.hub_quest_btn.collidepoint(pos):
                    self.command_log.append("[QUEST] Story Quest will be available soon!")
    
    def render_selection_screen(self):

        # 1. Draw the forest background
        if self.selection_background:
            self.screen.blit(self.selection_background, (0, 0))
        else:
            self.screen.fill((20, 24, 33))

        # 2. Main selection panel
        panel = pygame.Surface((710, 440), pygame.SRCALPHA)

        # Rounded faded background
        pygame.draw.rect(
            panel,
            (15, 25, 25, 205),
            (0, 0, 710, 440),
            border_radius=18
        )

        self.screen.blit(panel, (220, 80))

        # Rounded gold border aligned with the background
        pygame.draw.rect(
            self.screen,
            (190, 165, 95),
            (220, 80, 710, 440),
            width=3,
            border_radius=18
        )

        # 3. Title and subtitle
        title = FONT_TITLE.render(
            "CHRONOGRID: LEVEL-LOCKED PORTALS", True, YELLOW
        )
        sub = FONT.render(
            "Pumili ng iyong Mandirigma:", True, WHITE
        )

        self.screen.blit(
            title,
            (WIDTH // 2 - title.get_width() // 2, 120)
        )

        self.screen.blit(
            sub,
            (WIDTH // 2 - sub.get_width() // 2, 195)
        )

        # 4. Male character card
        male_rect = pygame.Rect(300, 280, 220, 210)

        pygame.draw.rect(
            self.screen, PANEL_BG, male_rect, border_radius=12
        )
        pygame.draw.rect(
            self.screen, BLUE, male_rect, 2, border_radius=12
        )

        self.screen.blit(
            FONT_BOLD.render("MALE PALADIN", True, BLUE),
            (350, 320)
        )

        male_sprite = self.selection_sprites.get("Male")

        if male_sprite:
            self.screen.blit(male_sprite, (354, 350))
        else:
            self.screen.blit(
                FONT.render("Male sprite missing", True, WHITE),
                (315, 405)
            )

        # 5. Female character card
        female_rect = pygame.Rect(620, 280, 220, 210)

        pygame.draw.rect(
            self.screen, PANEL_BG, female_rect, border_radius=12
        )
        pygame.draw.rect(
            self.screen, PINK, female_rect, 2, border_radius=12
        )

        self.screen.blit(
            FONT_BOLD.render("FEMALE VALKYRIE", True, PINK),
            (653, 320)
        )

        female_sprite = self.selection_sprites.get("Female")

        if female_sprite:
            self.screen.blit(female_sprite, (674, 350))
        else:
            self.screen.blit(
                FONT.render("Female sprite missing", True, WHITE),
                (635, 405)
            )

        pygame.display.flip()

    def render_main_hub(self):

        if self.selection_background:
            self.screen.blit(self.selection_background, (0, 0))
        else:
            self.screen.fill((20, 24, 33))

        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((5, 5, 20, 145))
        self.screen.blit(overlay, (0, 0))

        title = FONT_TITLE.render("CHRONOGRID", True, YELLOW)
        self.screen.blit(title,(WIDTH // 2 - title.get_width() // 2, 25))

        subtitle = FONT.render(
            "THE SHATTERED TIMELINE", True,WHITE
        )
        self.screen.blit(
        subtitle,
        (WIDTH // 2 - subtitle.get_width() // 2, 75)
        )

        info_panel = pygame.Rect(25, 20, 230, 85)
        pygame.draw.rect(self.screen, PANEL_BG, info_panel, border_radius=8)
        pygame.draw.rect(self.screen, YELLOW, info_panel, 2, border_radius=8)

        self.screen.blit(FONT_BOLD.render(self.player.name, True, WHITE),(40, 32))

        self.screen.blit(FONT.render(f"Level {self.player.level}", True, YELLOW),(40, 58))

        self.screen.blit(FONT.render(f"Gold: {self.inventory.gold}",True, YELLOW),(40, 80))

        character_panel = pygame.Rect(380, 145, 390, 390)
        pygame.draw.rect(self.screen, PANEL_BG, character_panel, border_radius=15)
        pygame.draw.rect(self.screen, GOLD_BORDER, character_panel, 4, border_radius=15)

        character_title = FONT_BOLD.render( "YOUR CHARACTER",True, YELLOW)
        self.screen.blit(
            character_title,
            (
                character_panel.centerx - character_title.get_width() // 2,
                170
            )
        )

        character_sprite = self.selection_sprites.get(
            self.selected_gender
        )

        if character_sprite:
            enlarged_sprite = pygame.transform.scale(
                character_sprite, (190, 190)
            )

            self.screen.blit(
                enlarged_sprite,
                (
                    character_panel.centerx - 95,
                    235
                )
            )
        name_text = FONT_BOLD.render(self.player.name, True, WHITE)
        self.screen.blit(
            name_text,
            (
                character_panel.centerx - name_text.get_width() // 2,
                450
            )
        )

        self.hub_inventory_btn = pygame.Rect(35, 180, 230, 55)
        self.hub_skill_btn = pygame.Rect(35, 250, 230, 55)
        self.hub_upgrade_btn = pygame.Rect(35, 320, 230, 55)

        self.hub_shop_btn = pygame.Rect(885, 180, 230, 55)
        self.hub_quest_btn = pygame.Rect(885, 250, 230, 55)
        self.hub_stats_btn = pygame.Rect(885, 320, 230, 55)

        buttons = [
            (self.hub_inventory_btn, "INVENTORY"),
            (self.hub_skill_btn, "SKILL TREE"),
            (self.hub_upgrade_btn, "UPGRADES"),
            (self.hub_shop_btn, "SHOP"),
            (self.hub_quest_btn, "QUESTS"),
            (self.hub_stats_btn, "CHARACTER STATS")
        ]

        mouse_pos = pygame.mouse.get_pos()

        for rect, label in buttons:
            hovered = rect.collidepoint(mouse_pos)
            color = ((85, 100, 155) if hovered else (40, 45, 80))

            pygame.draw.rect(self.screen, color, rect, border_radius=8)
            pygame.draw.rect(self.screen, YELLOW, rect, 2, border_radius=8)

            text = FONT_BOLD.render(label, True, WHITE)
            self.screen.blit(
                text,
                (
                    rect.centerx - text.get_width() // 2,
                    rect.centery - text.get_height() // 2
                )
            )

        self.hub_play_btn = pygame.Rect(430, 580, 290, 75)

        pygame.draw.rect(
            self.screen, (190, 145, 35),
            self.hub_play_btn, border_radius=10
        )

        pygame.draw.rect(
            self.screen, YELLOW,
            self.hub_play_btn, 3, border_radius=10
        )

        play_text = FONT_TITLE.render("PLAY", True, WHITE)

        self.screen.blit(
            play_text,
            (
                self.hub_play_btn.centerx - play_text.get_width() // 2,
                self.hub_play_btn.centery - play_text.get_height() // 2
            )
        )
        if self.show_inventory:
            self.draw_inventory()
        if self.show_shop:
            self.draw_shop()
        if self.show_skill_selection:
            self.draw_skill_selection()
        if self.show_stats:
            self.draw_stats()

        pygame.display.flip()

    def handle_overworld_events(self):
        for event in pygame.event.get():
            if self.show_pause_menu:
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        self.show_pause_menu = False
                    elif event.key == pygame.K_r:
                        self.show_pause_menu = False
                    elif event.key == pygame.K_m:
                        self.show_pause_menu = False
                        self.game_state = "MAIN_HUB"
                continue
            if self.show_skill_selection:
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_1:
                        self.equip_skill_path("Fireball")
                    elif event.key == pygame.K_2:
                        self.equip_skill_path("Lightning Strike")
                    elif event.key == pygame.K_3:
                        self.equip_skill_path("Nature's Blessing")
                    elif event.key in (pygame.K_t, pygame.K_ESCAPE):
                        self.show_skill_selection = False
                    
                continue
            if self.show_shop:
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_ESCAPE, pygame.K_p):
                        self.show_shop = False
                    elif event.key == pygame.K_TAB:
                        self.shop_mode = (
                            "SELL" if self.shop_mode == "BUY" else "BUY"
                        )
                        self.shop_selected_index = 0
                    elif event.key == pygame.K_UP:
                        items = self.get_shop_items()
                        if items:
                            self.shop_selected_index =  (
                                self.shop_selected_index - 1
                            ) % len(items)
                    elif event.key == pygame.K_DOWN:
                        items = self.get_shop_items()
                        if items:
                            self.shop_selected_index = (
                                self.shop_selected_index + 1
                            ) % len(items)
                    elif event.key == pygame.K_RETURN:
                        items = self.get_shop_items()
                        if items:
                            selected_item = items[self.shop_selected_index]
                            if self.shop_mode == "BUY":
                                self.buy_shop_item(selected_item)
                            else: 
                                self.sell_shop_item(selected_item)
                                remaining_items = self.get_shop_items()
                                if remaining_items:
                                    self.shop_selected_index %= len(remaining_items)
                                else:
                                    self.shop_selected_index = 0
                    continue                
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            elif event.type == pygame.KEYDOWN:
                if self.show_inventory:
                    if event.key == pygame.K_i or event.key == pygame.K_ESCAPE:
                        self.show_inventory = False
                    elif event.key == pygame.K_UP:
                        items = self.inventory.get_sorted_items()
                        if items:
                            self.inventory_selected_index = (self.inventory_selected_index -1) % len(items)
                    elif event.key == pygame.K_DOWN:
                        items = self.inventory.get_sorted_items()
                        if items:
                            self.inventory_selected_index = (
                                self.inventory_selected_index + 1
                            ) % len(items)

                    elif event.key in (pygame.K_e, pygame.K_RETURN):
                        items = self.inventory.get_sorted_items()
                        if items: 
                            selected_item = items[self.inventory_selected_index][0]
                            self.equip_inventory_item(selected_item)

                    elif event.key == pygame.K_SPACE:
                        items = self.inventory.get_sorted_items()
                        if items:
                            selected_item = items[self.inventory_selected_index][0]
                            self.use_inventory_item(selected_item)
                    continue

                elif event.key == pygame.K_u:
                    self.undo_last_move()
                elif event.key == pygame.K_i:
                    self.show_inventory = True
                elif event.key == pygame.K_p:
                    self.open_shop()
                elif event.key == pygame.K_c:
                    self.show_stats = not self.show_stats
                elif event.key == pygame.K_ESCAPE:
                    if self.show_stats: 
                        self.show_stats = False
                    else:
                        self.show_pause_menu = True
                elif event.key == pygame.K_t:
                    self.show_skill_selection = True
                    self.show_inventory = False
                    self.show_stats = False
                
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = pygame.mouse.get_pos()

                if not self.player.is_moving:
                    gx = (pos[0] - GRID_OFFSET_X) // TILE_WIDTH
                    gy = (pos[1] - GRID_OFFSET_Y) // TILE_HEIGHT
                    if 0 <= gx < GRID_SIZE and 0 <= gy < GRID_SIZE:
                        if not self.grid_map.is_obstacle(gx, gy):
                            path = Pathfinder.search(
                                self.grid_map.matrix,
                                (self.player.x, self.player.y),
                                (gx, gy)
                            )

                            if path:
                                self.perform_move(path[0][0], path[0][1])

    def update_overworld(self):
        self.player.update_animation()
        self.update_passive_regeneration()
        self.resolve_title_event()

    
    def draw_map_decoration(self, rect, x, y):
        """Draw deterministic, map-specific environmental decorations."""
        seed = (
            x * 73856093 +
            y * 19349663 +
            self.current_map_id * 83492791
        ) % 100

        cx, cy = rect.center

        # ENCHANTED FOREST
        if self.current_map_id == 1:

            # Bushes
            if seed < 12:
                pygame.draw.circle(
                    self.screen, (25, 85, 40),
                    (cx - 7, cy + 5), 9
                )
                pygame.draw.circle(
                    self.screen, (35, 115, 50),
                    (cx + 4, cy), 10
                )
                pygame.draw.circle(
                    self.screen, (45, 135, 60),
                    (cx - 2, cy - 5), 7
                )

            # Flowers
            elif seed < 28:
                flower_colors = [
                    (255, 210, 100),
                    (255, 130, 160),
                    (180, 150, 255),
                    (255, 255, 220)
                ]

                color = flower_colors[(x + y) % len(flower_colors)]

                pygame.draw.circle(
                    self.screen, color,
                    (cx, cy), 4
                )
                pygame.draw.circle(
                    self.screen, (255, 240, 150),
                    (cx, cy), 2
                )

            # Small stones
            elif seed < 35:
                pygame.draw.ellipse(
                    self.screen, (115, 125, 110),
                    (cx - 9, cy + 8, 15, 8)
                )

        # SHADOW DUNGEONS
        elif self.current_map_id == 2:

            # Dungeon rubble
            if seed < 18:
                pygame.draw.polygon(
                    self.screen, (100, 100, 125),
                    [
                        (cx - 12, cy + 10),
                        (cx - 5, cy - 5),
                        (cx + 8, cy - 3),
                        (cx + 13, cy + 9)
                    ]
                )

                pygame.draw.line(
                    self.screen, (140, 140, 165),
                    (cx - 5, cy - 2),
                    (cx + 5, cy + 5), 2
                )

            # Glowing crystals
            elif seed < 25:
                pygame.draw.polygon(
                    self.screen, (65, 100, 180),
                    [
                        (cx, cy - 15),
                        (cx + 8, cy - 3),
                        (cx + 5, cy + 12),
                        (cx - 5, cy + 12),
                        (cx - 8, cy - 3)
                    ]
                )

                pygame.draw.line(
                    self.screen, (140, 190, 255),
                    (cx, cy - 12),
                    (cx, cy + 7), 2
                )

        # VOLCANIC REALM
        elif self.current_map_id == 3:

            # Volcanic rocks
            if seed < 20:
                pygame.draw.ellipse(
                    self.screen, (45, 35, 35),
                    (cx - 12, cy - 5, 24, 15)
                )

                pygame.draw.line(
                    self.screen, (100, 55, 40),
                    (cx - 6, cy),
                    (cx + 5, cy - 2), 2
                )

            # Small lava cracks
            elif seed < 29:
                pygame.draw.line(
                    self.screen, (190, 65, 20),
                    (cx - 10, cy - 5),
                    (cx, cy + 2), 3
                )

                pygame.draw.line(
                    self.screen, (255, 125, 20),
                    (cx, cy + 2),
                    (cx + 10, cy - 7), 2
                )

    def render_overworld(self):
        self.screen.fill((20, 24, 33))
        theme = MAP_THEMES[self.current_map_id]

        for y in range(GRID_SIZE):
            for x in range(GRID_SIZE):
                rect = pygame.Rect(
                    GRID_OFFSET_X + x * TILE_WIDTH,
                    GRID_OFFSET_Y + y * TILE_HEIGHT,
                    TILE_WIDTH - 2,
                    TILE_HEIGHT - 2
                )
                if self.grid_map.is_obstacle(x, y):
                    center_x, center_y = rect.centerx, rect.centery
                    if theme["obstacle_type"] == "tree":
                        pygame.draw.rect(self.screen, theme["obstacle_color"], rect)
                        pygame.draw.rect(self.screen, theme["trunk_color"], (center_x - 5, center_y + 4, 10, 16))
                        pygame.draw.circle(self.screen, (20, 80, 35), (center_x, center_y - 4), 18)
                    elif theme["obstacle_type"] == "mountain":
                        pygame.draw.rect(self.screen, theme["obstacle_color"], rect)
                        points = [(rect.centerx, rect.top + 4), (rect.left + 4, rect.bottom - 4),
                                  (rect.right - 4, rect.bottom - 4)]
                        pygame.draw.polygon(self.screen, (90, 90, 120), points)
                    else:
                        pygame.draw.rect(self.screen, theme["obstacle_color"], rect)
                        pygame.draw.ellipse(self.screen, theme["lava_color"], (center_x - 16, center_y - 8, 32, 16))
                else:
                    tile_col = (theme["bg_grass"] if (x + y) % 2 == 0 else theme["bg_alt"])
                    pygame.draw.rect(self.screen, tile_col, rect)
                    detail_color = tuple(
                        max(0, channel - 12) for channel in tile_col
                    )
                    light_color = tuple(
                        min(255, channel + 18) for channel in tile_col
                    )
                    if self.current_map_id == 1:
                        if (x * 7 + y * 3) % 4 == 0:
                            pygame.draw.line(
                                self.screen, light_color,
                                (rect.x + 12, rect.y + 35),
                                (rect.x + 9, rect.y + 29), 2
                            )
                            pygame.draw.line(
                                self.screen, light_color,
                                (rect.x + 12, rect.y + 35),
                                (rect.x + 16, rect.y + 28), 2
                            )
                        if (x * 5 + y * 11) % 13 == 0:
                            flower_x = rect.x + TILE_WIDTH // 2
                            flower_y = rect.y + TILE_HEIGHT // 2
                            pygame.draw.circle(
                                self.screen, (255, 220, 120),
                                (flower_x, flower_y), 3
                            )
                            pygame.draw.circle(
                                self.screen, WHITE,
                                (flower_x, flower_y), 1
                            )
                    elif self.current_map_id == 2:
                        if (x * 3 + y * 5) % 4 == 0:
                            pygame.draw.line(
                                self.screen, detail_color,
                                (rect.x + 10, rect.y + 15),                                
                                (rect.x + 25, rect.y + 25), 2
                                )
                    elif self.current_map_id == 3:
                        if (x * 7 + y * 3) % 5 == 0:
                            pygame.draw.line(
                                self.screen, (180, 65, 25),
                                (rect.x + 10, rect.y + 35), 
                                (rect.x + 22, rect.y + 25), 3
                            )
                    if not self.grid_map.is_obstacle(x, y):
                        if (x, y) != (self.player.x, self.player.y):
                            self.draw_map_decoration(rect, x, y)    
                    
                        
        # Render Units using Sprite Sheet Frames
        tile_sprite_size = (TILE_HEIGHT - 8, TILE_WIDTH - 8)
        for u in self.units:
            rect = pygame.Rect(u.pixel_x + 4, u.pixel_y + 4, tile_sprite_size[0], tile_sprite_size[1])
            bob_offset = int(math.sin(u.walk_frame * math.pi) * 3) if u.is_moving else 0
            char_rect = pygame.Rect(rect.x, rect.y + bob_offset, rect.width, rect.height)

            current_sprite = u.get_current_frame(tile_sprite_size)
            if current_sprite:
                self.screen.blit(current_sprite, char_rect.topleft)
            else:
                pygame.draw.ellipse(self.screen, BLUE if u.is_player else RED, char_rect)

        
        info_panel = pygame.Surface((330, 75), pygame.SRCALPHA)
        info_panel.fill((15, 20, 35, 190))
        self.screen.blit(info_panel, (12, 12))
        map_text = FONT_BOLD.render(theme["name"].upper(), True, YELLOW)
        self.screen.blit(map_text, (25, 20))
        level_text = FONT.render(f"Level: {self.player.level}", True, WHITE)
        self.screen.blit(level_text, (25, 48))
        
        notification_panel = pygame.Surface((420, 105), pygame.SRCALPHA)
        notification_panel.fill((15, 20, 35, 185))
        self.screen.blit(notification_panel, (12, HEIGHT - 117))

        for index, msg in enumerate(self.command_log[-3:]):
            max_width = 390
            display_msg = msg

            while FONT.size(display_msg)[0] > max_width and len(display_msg) > 3:
                display_msg = display_msg[:-4] + "..."

            notification = FONT.render(display_msg, True, WHITE)
            self.screen.blit(
                notification,
                (25, HEIGHT - 105 + index * 28)
            )

        self.draw_character_status()
        if self.show_inventory:
            self.draw_inventory()
        if self.show_stats:
            self.draw_stats()
        if self.show_skill_selection:
            self.draw_skill_selection()
        if self.show_shop:
            self.draw_shop()

        if self.show_pause_menu:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 180))
            self.screen.blit(overlay, (0, 0))

            title = FONT_TITLE.render("PAUSED", True, YELLOW)
            self.screen.blit(title,(WIDTH // 2 - title.get_width() // 2, 200))
            options = [
            "R - Resume",
            "M - Return to Main Hub",
            "ESC - Close Menu"
            ]
            for index, option in enumerate(options):
                text = FONT_BOLD.render(option, True, WHITE)
                self.screen.blit(
                    text,
                    (WIDTH // 2 - text.get_width() // 2, 300 + index * 55)
                )
        pygame.display.flip()

    def get_battle_skill_button(self):
        if not self.equipped_skill:
            return None

        skill_data = self.skill_paths[self.equipped_skill]
        mastery = skill_data["mastery"]
        abilities = skill_data["abilities"]

        for ability, required_mastery in reversed(abilities):
            if mastery >= required_mastery:
                return ability
        return "No Skill Unlocked"

    def get_current_battle_ability(self):
        if not self.equipped_skill:
            return None
        skill_data = self.skill_paths[self.equipped_skill]
        mastery = skill_data["mastery"]

        for ability, required in reversed(skill_data["abilities"]):
            if mastery >= required:
                return ability
        return None
    
    def handle_battle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = pygame.mouse.get_pos()
                if self.winner:
                    continue_btn = pygame.Rect(
                        WIDTH // 2 - 110,
                        HEIGHT - 100,
                        220, 50
                    )

                    if continue_btn.collidepoint(pos):
                        self.leave_battle()
                        return
                else:
                    if (self.current_state == "PLAYER_TURN" 
                        and time.monotonic() >= self.turn_ready_time
                        and not self.player.is_moving):

                        slash_btn = pygame.Rect(145, 480, 280, 40)
                        heavy_btn = pygame.Rect(420, 480, 280, 40)
                        heal_btn = pygame.Rect(695, 480, 280, 40)
                        skill_btn = pygame.Rect(145, 530, 425, 40)
                        run_btn = pygame.Rect(555, 530, 420, 40)

                        if slash_btn.collidepoint(pos):
                            self.execute_battle_attack("Slash")

                        elif heavy_btn.collidepoint(pos):
                            self.execute_battle_attack("Heavy")

                        elif heal_btn.collidepoint(pos):
                            self.execute_battle_attack("Heal")

                        elif skill_btn.collidepoint(pos):
                            ability = self.get_current_battle_ability()

                            if ability:
                                self.execute_battle_attack(ability)
                            else:
                                self.command_log.append("[SKILL] No skill unlocked yet.")

                        elif run_btn.collidepoint(pos):
                            self.leave_battle()

                        if self.equipped_skill:
                            skill_data = self.skill_paths[self.equipped_skill]
                            mastery = skill_data["mastery"]

                            for index, (ability_name, required_mastery) in enumerate(
                                skill_data["abilities"]
                            ):
                                skill_tree_btn = pygame.Rect(
                                    145 + index * 290, 580, 280, 40
                                )

                                if skill_tree_btn.collidepoint(pos):
                                    if mastery < required_mastery:
                                        self.command_log.append(
                                            f"[SKILL] {ability_name} is still locked!"
                                        )
                                    else:
                                        self.execute_battle_attack(ability_name)

    def handle_level_up_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if event.type == pygame.MOUSEBUTTONDOWN:
                mouse_pos = pygame.mouse.get_pos()

                melee_button = pygame.Rect(300, 300, 160, 60)
                skills_button = pygame.Rect(495, 300, 160, 60)
                health_button = pygame.Rect(690, 300, 160, 60)

                if melee_button.collidepoint(mouse_pos):
                    self.upgrade_player("melee")
                elif skills_button.collidepoint(mouse_pos):
                    self.upgrade_player("skills")
                elif health_button.collidepoint(mouse_pos):
                    self.upgrade_player("defense")

    def render_level_up(self):
        self.screen.fill((20, 25, 45))

        title = FONT_TITLE.render("LEVEL UP!", True, (255,215,0))
        self.screen.blit(title, (WIDTH // 2 - title.get_width() // 2, 130))

        level_text = FONT_BOLD.render(f"Current Level: {self.player.level}", True, WHITE)
        self.screen.blit(level_text, (WIDTH // 2 - level_text.get_width() // 2, 210))

        points_text = FONT_BOLD.render(f"Upgrade Points: {self.player.upgrade_points}", True, WHITE)
        self.screen.blit(points_text, (WIDTH // 2 - points_text.get_width() // 2, 250))

        buttons = [
            (pygame.Rect(300, 300, 160, 60), "Melee +5"),
            (pygame.Rect(495, 300, 160, 60), "Skills +5"),
            (pygame.Rect(690, 300, 160, 60), "Health +20")
        ]

        for rect, label in buttons:
            pygame.draw.rect(self.screen, (60, 100, 160), rect, border_radius = 10)
            text = FONT.render(label, True, WHITE)
            self.screen.blit(
                text, 
                (rect.centerx - text.get_width() // 2,
                 rect.centery - text.get_height() //2)
            )
        pygame.display.flip()

    def apply_battle_damage(self, dmg, skill_name):
        self.enemy.hp = max(0, self.enemy.hp - dmg)

        self.floating_texts.append(
            FloatingText(
                f"-{dmg}",
                self.enemy.pixel_x + 20,
                self.enemy.pixel_y,
                RED
            )
        )
        if self.enemy.hp <= 0:
            self.winner = "PLAYER"

            tile_key = (
                self.current_map_id,
                self.player.x,
                self.player.y
            )
            if tile_key in self.tile_encounters:
                self.tile_encounters[tile_key]["defeated"] = True

            self.player.hp = self.player.max_hp
            exp_reward = ENEMY_ROSTER.get(self.enemy.name, {}).get("exp", 50)
            self.gain_exp(exp_reward)
            skill_exp_reward = 25 + max(0, self.enemy.level - 1) * 15
            self.gain_skill_exp(skill_exp_reward)

            drop = get_enemy_drop(self.enemy.name)
            if drop:
                self.inventory.add_item(drop)
                self.command_log.append(f"[ENEMY LOOT] {drop} dropped!")

            self.command_log.append("[VICTORY] You won the battle!")
            self.spawn_random_enemy_tile()
        else:
            self.current_state = "ENEMY_TURN"
            self.turn_ready_time = time.monotonic() + self.turn_delay
            drop = get_enemy_drop(self.enemy.name)

    def execute_battle_attack(self, skill):
        if not self.enemy or self.winner:
            return
        dmg = 0
        heal_amt = 0

        self.screen_flash_timer = 12
        self.player.trigger_attack_animation(skill)

        if skill == "Slash":
            dmg = self.player.attack_power
            self.command_log.append(f"{self.player.name} used Slash! -{dmg} HP")
            self.apply_battle_damage(dmg, skill)
            return
        
        elif skill == "Heavy":
            dmg = int(self.player.attack_power * 1.5)
            self.command_log.append(f"{self.player.name} used Heavy Strike! -{dmg} HP")
            self.apply_battle_damage(dmg, skill)
            return
        
        elif skill == "Heal":
            if self.heal_cooldown > 0:
                self.command_log.append(f"[HEAL] Cooldown: {self.heal_cooldown} turns remaining")
                return

            if self.player.hp >= self.player.max_hp:
                self.command_log.append("[HEAL] Your HP is already full")
                return
            heal_amt = 25
            old_hp = self.player.hp
            self.player.hp = min(
                self.player.max_hp, self.player.hp + heal_amt
            )
            recovered = self.player.hp - old_hp
            self.command_log.append(f"{self.player.name} used Holy Heal! +{recovered} HP")

            self.floating_texts.append(
            FloatingText(
                f"+{recovered} HEAL",
                self.player.pixel_x + 20,
                self.player.pixel_y,
                GREEN
            )
        )
            self.heal_cooldown = self.heal_cooldown_max
            self.current_state = "ENEMY_TURN"
            self.turn_ready_time = time.monotonic() + self.turn_delay
            return
        else:
            if not self.equipped_skill:
                return
            
            skill_data = self.skill_paths[self.equipped_skill]
            required_mastery = None

            for ability, required in skill_data["abilities"]:
                if ability == skill:
                    required_mastery = required
                    break

            if required_mastery is None:
                self.command_log.append("[SKILL] This ability does not belong to your equipped path!")
                return

            if skill_data["mastery"] < required_mastery:
                self.command_log.append("[SKILL] Ability not yet unlocked!")
                return
            self.screen_flash_timer = 12
            self.player.trigger_attack_animation(skill)
            skill_power = self.get_effective_skill_power()
# FIRE 
            if skill == "Fireball":
                dmg = int(self.player.attack_power * 1.8) + skill_power

            elif skill == "Flame Burst":
                dmg = int(self.player.attack_power * 2.5) + skill_power

            elif skill == "Meteor Strike":
                dmg = int(self.player.attack_power * 3.5) + skill_power
# LIGHTNING
            elif skill == "Lightning Strike":
                dmg = int(self.player.attack_power * 2.0) + skill_power

            elif skill == "Chain Lightning":
                dmg = int(self.player.attack_power * 2.8) + skill_power

            elif skill == "Thunderstorm":
                dmg = int(self.player.attack_power * 3.6) + skill_power
# NATURE
            elif skill == "Nature's Blessing":
                heal_amt = 50 + skill_power
                old_hp = self.player.hp

                self.player.hp = min(
                    self.player.max_hp,
                    self.player.hp + heal_amt
                )

                recovered = self.player.hp - old_hp
                self.command_log.append(f"[SKILL] Nature's Blessing restored {recovered} HP!")

                self.floating_texts.append(
                    FloatingText(
                        f"+{recovered} HEAL",
                        self.player.pixel_x + 20,
                        self.player.pixel_y,
                        GREEN
                    )
                )

                self.current_state = "ENEMY_TURN"
                self.turn_ready_time = time.monotonic() + self.turn_delay
                return
            elif skill == "Thorn Prison":
                dmg = int(self.player.attack_power * 2.2) + skill_power

            elif skill == "Wrath of Nature":
                dmg = int(self.player.attack_power * 3.2) + skill_power

            else:
                return

            self.command_log.append(f"[SKILL] {skill} dealt {dmg} damage!")
            self.apply_battle_damage(dmg, skill)
            return

    def update_battle(self):
        for u in self.units:
            u.update_animation()
        if self.screen_flash_timer > 0:
            self.screen_flash_timer -= 1
        for fx in self.floating_texts[:]:
            fx.update()
            if fx.timer <= 0:
                self.floating_texts.remove(fx)

        if (
            self.current_state == "ENEMY_TURN" 
            and not self.winner 
            and time.monotonic() >= self.turn_ready_time):
            enemy_dmg = max(1, self.enemy.attack_power - self.player.defense)
            self.player.hp -= enemy_dmg
            self.screen_flash_timer = 12
            self.enemy.trigger_attack_animation("Slash")
            self.command_log.append(f"{self.enemy.name} umatak! -{enemy_dmg} HP")
            self.floating_texts.append(
                FloatingText(f"💀 -{enemy_dmg}", self.player.pixel_x + 20, self.player.pixel_y, RED))
            if self.player.hp <= 0:
                self.player.hp = 0
                self.winner = "ENEMY"
                self.recovery_start_time = time.monotonic()
                self.is_recovering = True

                self.enemy.hp = self.enemy.max_hp

                self.command_log.append("[DEFEAT] You Lost the Match! Recover for 60 Seconds")
                self.game_state = "OVERWORLD"
                self.enemy = None
                self.units = [self.player]
                self.winner = None
                self.current_state = "PLAYER_TURN"

            else:
                if self.heal_cooldown > 0:
                    self.heal_cooldown -= 1
                self.current_state = "PLAYER_TURN"
                self.turn_ready_time = time.monotonic() + self.turn_delay
    def update_recovery(self):
        if not self.is_recovering:
            return

        elapsed_time = time.monotonic() - self.recovery_start_time

        if elapsed_time >= 60:
            self.player.hp = self.player.max_hp
            self.is_recovering = False
            self.recovery_start_time = None
            self.command_log.append("[RECOVER] Your Hero Finally Recovered. You can now explore again")

    def update_passive_regeneration(self):
        current_time = time.monotonic()

        if not self.is_recovering and self.player.hp < self.player.max_hp:
                elapsed_time = current_time - self.player_last_regen_time
                recovered_hp = int(elapsed_time)
        
                if recovered_hp > 0:
                    self.player.hp = min(
                        self.player.hp + recovered_hp,
                        self.player.max_hp
                    )
                    self.player_last_regen_time += recovered_hp
        
        for encounter in self.tile_encounters.values():
            if encounter["type"] != "enemy":
                continue
        
            if encounter["defeated"]:
                continue
        
            enemy = encounter["enemy"]
            last_time = encounter["last_regen_time"]
        
            if last_time is None:
                continue
        
            elapsed_time = current_time - last_time
            recovered_hp = int(elapsed_time)
        
            if recovered_hp > 0:
                enemy.hp = min(
                    enemy.hp + recovered_hp,
                    enemy.max_hp
                )
                encounter["last_regen_time"] += recovered_hp

    def render_battle(self):
        self.screen.fill(BG_ARENA)
        if self.battle_attack_bg:
            self.screen.blit(self.battle_attack_bg, (0, 0))

            # Dark fade filter
            dark_overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            dark_overlay.fill((0, 0, 0, 130))
            self.screen.blit(dark_overlay, (0, 0))

        theme = MAP_THEMES[self.current_map_id]

        banner = pygame.Rect(
            WIDTH // 2 - 250, 
            15, 500, 50
        )
        pygame.draw.rect(self.screen, (45, 30, 55), banner, border_radius=8)
        pygame.draw.rect(self.screen, YELLOW, banner, 2, border_radius=8)
        title_surf = FONT_BOLD.render(f"🏟️ ARENA: {theme['name'].upper()} 🏟️", True, YELLOW)
        title_rect = title_surf.get_rect(center=banner.center)
        self.screen.blit(title_surf, title_rect)

        # Standing circles based on the current map
        platform_colors = {
            1: ((38, 105, 48), (24, 72, 32)),  # Forest - Green
            2: ((15, 45, 100), (5, 20, 55)),  # Dungeon - Purple
            3: ((180, 65, 25), (100, 25, 10))  # Volcano - Orange-red
        }

        fill_color, border_color = platform_colors.get(
            self.current_map_id,
            ((38, 105, 48), (24, 72, 32))
        )

        # Player standing circle
        p_platform = pygame.Rect(100, 370, 320, 85)
        pygame.draw.ellipse(self.screen, fill_color, p_platform)
        pygame.draw.ellipse(self.screen, border_color, p_platform, 4)

        # Enemy standing circle
        e_platform = pygame.Rect(700, 370, 320, 85)
        pygame.draw.ellipse(self.screen, fill_color, e_platform)
        pygame.draw.ellipse(self.screen, border_color, e_platform, 4)

        battle_sprite_size = (150, 150)
        for u in self.units:
            offset_x = int(math.sin(u.attack_timer * 0.4) * 16) if u.is_attacking else 0
            px = u.pixel_x + (offset_x if u.is_player else -offset_x)
            py = u.pixel_y

            current_sprite = u.get_current_frame(battle_sprite_size)
            if current_sprite:
                self.screen.blit(current_sprite, (px, py))
            else:
                pygame.draw.ellipse(self.screen, BLUE if u.is_player else RED, (px, py, 74, 74))

        e_box = pygame.Rect(735, 65, 380, 125)
        pygame.draw.rect(self.screen, PANEL_BG, e_box, border_radius=10)
        pygame.draw.rect(self.screen, PANEL_BORDER, e_box, 2, border_radius=10)

        self.screen.blit(
            FONT_BOLD.render(self.enemy.name, True, WHITE), (755, 78)
        )
        self.screen.blit(
            FONT.render(f"LVL {self.enemy.level}", True, YELLOW),
            (1030, 78)
        )
        self.screen.blit(
            FONT.render(
                f"HP: {self.enemy.hp} / {self.enemy.max_hp}",
                True, WHITE
            ),
            (755, 105)
        )

        e_hp_w = int(340 * max(0, self.enemy.hp / self.enemy.max_hp))
        e_hp_w = min(340, e_hp_w)

        pygame.draw.rect(
            self.screen, (45, 45, 55),
            (755, 132, 340, 16), border_radius=8
        )

        if e_hp_w > 0:
            pygame.draw.rect(
                self.screen,
                GREEN if e_hp_w > 100 else RED,
                (755, 132, e_hp_w, 16),
                border_radius=8
            )
        
        p_box = pygame.Rect(35, 65, 380, 125)
        pygame.draw.rect(self.screen, PANEL_BG, p_box, border_radius=10)
        pygame.draw.rect(self.screen, PANEL_BORDER, p_box, 2, border_radius=10)
        self.screen.blit(FONT_BOLD.render(self.player.name, True, WHITE), (55, 78))
        self.screen.blit(FONT.render(f"LVL {self.player.level}", True, YELLOW),(320, 78))
        self.screen.blit(FONT.render(f"HP: {self.player.hp} / {self.player.max_hp}",
                True,
                WHITE
            ),
            (55, 105)
        )
        p_hp_w = int(340 * max(0, self.player.hp / self.player.max_hp))
        p_hp_w = min(340, p_hp_w)

        pygame.draw.rect(
            self.screen, (45, 45, 55),
            (55, 132, 340, 16), border_radius=8
        )
        if p_hp_w > 0:
            pygame.draw.rect(
                self.screen,
                GREEN if p_hp_w > 100 else RED,
                (55, 132, p_hp_w, 16),
                border_radius=8
            )
        if self.skill_boost_bonus > 0:
            remaining = self.get_skill_boost_remaining()
            minutes = int(remaining // 60)
            seconds = int(remaining % 60)
            boost_text = FONT.render(
                f"SKILL BOOST: +{self.skill_boost_bonus} ({minutes}:{seconds:02d})",
                True,
                YELLOW
            )
            self.screen.blit(boost_text, (55, 155))

        for fx in self.floating_texts:
            text_surf = FONT_FX.render(fx.text, True, fx.color)
            self.screen.blit(text_surf, (fx.x, fx.y))

        if self.screen_flash_timer > 0:
            flash = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            flash.fill((255, 50, 50, 80))
            self.screen.blit(flash, (0, 0))
        if not self.winner:
            if self.current_state == "PLAYER_TURN":
                turn_text = "YOUR TURN"
                turn_color = GREEN
            else:
                turn_text = "ENEMY TURN"
                turn_color = RED
            turn_surface = FONT_BOLD.render(turn_text, True, turn_color)
            turn_surface = pygame.transform.scale(
                turn_surface,
            (
                int(turn_surface.get_width() * 1.8),
                int(turn_surface.get_height() * 1.8)
            )
        )
            self.screen.blit(
                turn_surface,
                ( WIDTH // 2 - turn_surface.get_width() // 2,
                HEIGHT // 2 - turn_surface.get_height() //2

                )
            )

        menu_box = pygame.Rect(120, 460, 910, 240)
        pygame.draw.rect(self.screen, PANEL_BG, menu_box, border_radius=10)
        pygame.draw.rect(self.screen, PANEL_BORDER, menu_box, 2, border_radius=10)

        if self.winner:
            if self.enemy.hp <= 0:
                result_text = "VICTORY"
                result_color = (50, 220, 80)

            else: 
                result_text = "DEFEAT"
                result_color = (230, 65, 65)
            
            result_surface = FONT_BOLD.render(result_text, True, result_color)
            result_surface = pygame.transform.scale(
                result_surface,
                (result_surface.get_width() * 2,
                 result_surface.get_height() * 2)
            )
            result_rect = result_surface.get_rect(
                center=(WIDTH // 2, HEIGHT //2)
            )
            self.screen.blit(result_surface, result_rect)

            continue_btn = pygame.Rect(
                WIDTH // 2 - 110,
                HEIGHT - 100, 
                220, 50
            )

            pygame.draw.rect(
                self.screen, (50, 100, 140), continue_btn, border_radius=8
            )
            pygame.draw.rect(
                self.screen, YELLOW, continue_btn, 2, border_radius=8
            )

            continue_text = FONT_BOLD.render("CONTINUE", True, WHITE)
            self.screen.blit(
                continue_text, continue_text.get_rect(center=continue_btn.center)
            )

        else:
            skills = [
                ("Slash", "Basic Slash", 145, 480, 260),
                ("Heavy", "Heavy Strike", 435, 480, 260),
                ("Heal", "Holy Heal", 725, 480, 260),
            ]

            for s_key, s_name, bx, by, bw in skills:
                btn = pygame.Rect(bx, by, bw, 40)
                if s_key == "Heal" and self.heal_cooldown > 0:
                    button_color = (65, 65, 65)
                    border_color = (120, 120, 120)
                    button_label = f"LOCKED ({self.heal_cooldown})"
                    text_color = (170, 170, 170)
                else:
                    button_color = (40, 50, 75)
                    border_color = PANEL_BORDER
                    button_label = s_name
                    text_color = WHITE

                pygame.draw.rect(self.screen, button_color, btn, border_radius=8)
                pygame.draw.rect(self.screen, border_color, btn, 2, border_radius=8)

                button_text = FONT_BOLD.render(button_label, True, text_color)
                self.screen.blit(
                    button_text,
                    (btn.centerx - button_text.get_width() // 2,
                    btn.centery - button_text.get_height() // 2)
                )

                skill_btn = pygame.Rect(145, 530, 420, 40)
                if self.equipped_skill:
                    pygame.draw.rect(
                    self.screen, (100, 65, 150),
                    skill_btn, border_radius=8
                )
                    pygame.draw.rect(
                    self.screen, YELLOW,
                    skill_btn, 2, border_radius=8
                )
                    skill_label = self.get_battle_skill_button()
                    skill_text = FONT_BOLD.render(skill_label, True, WHITE)
                    self.screen.blit(
                        skill_text,
                        (
                            skill_btn.centerx - skill_text.get_width() // 2,
                            skill_btn.y + 5
                        )
                    )  
                else:
                    pygame.draw.rect(
                        self.screen, (65, 65, 65),
                        skill_btn, border_radius=8
                    )
                    pygame.draw.rect(
                        self.screen, PANEL_BORDER,
                        skill_btn, 2, border_radius=8
                    )
                    no_skill_text = FONT_BOLD.render("No Equipped Skill", True, WHITE)
                    self.screen.blit(
                        no_skill_text,
                        (
                            skill_btn.centerx - no_skill_text.get_width() // 2,
                            skill_btn.centery - no_skill_text.get_height() // 2
                        )
                    )
                run_btn = pygame.Rect(585, 530, 420, 40)

                pygame.draw.rect(self.screen, (120, 55, 55), run_btn, border_radius=8)
                pygame.draw.rect(self.screen, PANEL_BORDER,run_btn, 2, border_radius=8)
                run_text = FONT_BOLD.render("Run / Retreat", True, WHITE)
                self.screen.blit(
                    run_text,
                    (
                        run_btn.centerx - run_text.get_width() // 2,
                        run_btn.centery - run_text.get_height() // 2
                    )
                )
            # Equipped Skill Path Preview
            if self.equipped_skill:
                skill_data = self.skill_paths[self.equipped_skill]
                mastery = skill_data["mastery"]

                for index, (ability_name, required_mastery) in enumerate(
                    skill_data["abilities"]
                ):
                    bx = 145 + index * 290

                    skill_tree_btn = pygame.Rect(bx, 580, 280, 40)

                    if mastery >= required_mastery:
                        button_color = (45, 90, 65)
                        status = "AVAILABLE"
                    else:
                        button_color = (65, 65, 65)
                        status = "LOCKED"

                    pygame.draw.rect(
                        self.screen, button_color,
                        skill_tree_btn, border_radius=8
                    )
                    pygame.draw.rect(
                        self.screen, PANEL_BORDER,
                        skill_tree_btn, 2, border_radius=8
                    )

                    button_text = FONT.render(
                        f"{ability_name} - {status}", True, WHITE
                    )

                    self.screen.blit(
                        button_text,
                        button_text.get_rect(center=skill_tree_btn.center)
                    )
        pygame.display.flip()