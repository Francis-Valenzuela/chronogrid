import pygame
import os

from settings import GRID_OFFSET_X, GRID_OFFSET_Y, TILE_WIDTH, TILE_HEIGHT, CHARACTERS_DIR


# 3. Unit Class (Integrated Sprite Sheet Slicer + Single Image Fallback)
class Unit:
    def __init__(self, name, x, y, is_player=True, gender="Male", level=1, max_hp= 100, attack=10):
        self.name = name
        self.x = x
        self.y = y
        self.pixel_x = GRID_OFFSET_X + x * TILE_WIDTH
        self.pixel_y = GRID_OFFSET_Y + y * TILE_HEIGHT

        self.is_player = is_player
        self.gender = gender

        self.level = level
        self.exp = 0
        self.exp_to_next_level = 100

        self.max_hp = max_hp
        self.hp = self.max_hp
        self.attack_power = attack
        self.skill_power = 0
        self.defense = 0

        self.upgrade_points = 0

        self.weapon = None
        self.armor = None

        self.weapon_bonus = 0
        self.armor_bonus = 0

        self.is_moving = False
        self.is_attacking = False
        self.attack_timer = 0
        self.skill_type = "Slash"
        self.target_pixel_x = self.pixel_x
        self.target_pixel_y = self.pixel_y
        self.move_speed = 4

        # Animation & Sprite Sheet Settings
        self.facing_row = 2  # Default: facing down
        self.walk_frame = 0
        self.animation_timer = 0
        self.sprite_sheet = None
        self.static_image = None
        self.frame_width = 64  # Adjust to match your sprite sheet cell width
        self.frame_height = 64  # Adjust to match your sprite sheet cell height

        script_dir = os.path.dirname(os.path.abspath(__file__))

        if is_player:
            sheet_name = "male_knight_sheet.png" if gender == "Male" else "female_knight_sheet.png"
            fallback_name = "male_knight.png" if gender == "Male" else "female_knight.png"
        else:
            sheet_name = "skeleton_sheet.png"
            fallback_name = "skeleton.png"

        sheet_path = os.path.join(CHARACTERS_DIR, sheet_name)
        fallback_path = os.path.join(CHARACTERS_DIR, fallback_name)

        # 1st Priority: Load animated sprite sheet if available
        if os.path.exists(sheet_path):
            try:
                self.sprite_sheet = pygame.image.load(sheet_path).convert_alpha()
            except Exception as e:
                print(f"[ERROR Loading Sheet] {e}")
        # 2nd Priority: Load single static image if sprite sheet isn't present
        elif os.path.exists(fallback_path):
            try:
                self.static_image = pygame.image.load(fallback_path).convert_alpha()
            except Exception as e:
                print(f"[ERROR Loading Image] {e}")

    def get_current_frame(self, size):
        """Returns a scaled sprite frame from the sheet, or scales the static image."""
        if self.sprite_sheet:
            row = self.facing_row

            if self.is_moving:
                col = 1 + self.walk_frame
            else:
                col = 0

            rect = pygame.Rect(
                col * self.frame_width,
                row * self.frame_height,
                self.frame_width,
                self.frame_height
            )

            frame_image = self.sprite_sheet.subsurface(rect)
            return pygame.transform.scale(frame_image, size)

        elif self.static_image:
            return pygame.transform.scale(self.static_image, size)

        return None

    def update_facing(self, dx, dy):
        if abs(dx) > abs(dy):
            if dx < 0:
                self.facing_row = 1  # Left
            else:
                self.facing_row = 3  # Right
        elif dy < 0:
            self.facing_row = 0  # Up
        elif dy > 0:
            self.facing_row = 2  # Down

    def set_position(self, x, y):
        self.x = x
        self.y = y
        self.pixel_x = GRID_OFFSET_X + x * TILE_WIDTH
        self.pixel_y = GRID_OFFSET_Y + y * TILE_HEIGHT
        self.target_pixel_x = self.pixel_x
        self.target_pixel_y = self.pixel_y

    def start_moving_to(self, x, y):
        dx = x - self.x
        dy = y - self.y

        self.update_facing(dx, dy)

        self.x = x
        self.y = y
        self.target_pixel_x = GRID_OFFSET_X + x * TILE_WIDTH
        self.target_pixel_y = GRID_OFFSET_Y + y * TILE_HEIGHT
        self.is_moving = True

    def trigger_attack_animation(self, skill="Slash"):
        self.is_attacking = True
        self.attack_timer = 20
        self.skill_type = skill

    def update_animation(self):
        if self.is_attacking:
            self.attack_timer -= 1
            if self.attack_timer <= 0:
                self.is_attacking = False

        if self.is_moving:
            self.animation_timer += 1
            if self.animation_timer >= 6:
                self.walk_frame = (self.walk_frame + 1) % 8
                self.animation_timer = 0

            if self.pixel_x < self.target_pixel_x:
                self.pixel_x = min(self.pixel_x + self.move_speed, self.target_pixel_x)
            elif self.pixel_x > self.target_pixel_x:
                self.pixel_x = max(self.pixel_x - self.move_speed, self.target_pixel_x)
            if self.pixel_y < self.target_pixel_y:
                self.pixel_y = min(self.pixel_y + self.move_speed, self.target_pixel_y)
            elif self.pixel_y > self.target_pixel_y:
                self.pixel_y = max(self.pixel_y - self.move_speed, self.target_pixel_y)

            if self.pixel_x == self.target_pixel_x and self.pixel_y == self.target_pixel_y:
                self.is_moving = False
                self.walk_frame = 0

    def equip_weapon(self, weapon_name, attack_bonus):
        self.attack_power = self.weapon_bonus
        self.weapon = weapon_name
        self.weapon_bonus = attack_bonus
        self.attack_power += self.weapon_bonus

    def equip_armor(self, armor_name, defense_bonus):
        self.defense -= self.armor_bonus
        self.armor = armor_name
        self.armor_bonus = defense_bonus
        self.defense += self.armor_bonus
