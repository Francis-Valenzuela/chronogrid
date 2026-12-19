
import pygame
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

ASSETS_DIR = os.path.join(BASE_DIR, "assets")

BACKGROUNDS_DIR = os.path.join(ASSETS_DIR, "backgrounds")

CHARACTERS_DIR = os.path.join(ASSETS_DIR, "characters")

# Initialize Pygame
pygame.init()


# ==========================================
# GAME WINDOW SETTINGS
# ==========================================

WIDTH, HEIGHT = 1150, 720

GRID_SIZE = 10
TILE_SIZE = 72
TILE_WIDTH = TILE_SIZE
TILE_HEIGHT = TILE_SIZE

STATUS_PANEL_WIDTH = 300
MAP_AREA_WIDTH = WIDTH - STATUS_PANEL_WIDTH
GRID_OFFSET_X = (MAP_AREA_WIDTH - (GRID_SIZE * TILE_SIZE)) // 2
GRID_OFFSET_Y = 0


# ==========================================
# RPG COLOR PALETTE & ARENA THEME
# ==========================================

BG_ARENA = (55, 40, 65)
PANEL_BG = (24, 32, 48)
PANEL_BORDER = (200, 200, 220)

WHITE = (255, 255, 255)
RED = (220, 50, 50)
GREEN = (50, 200, 50)
YELLOW = (255, 215, 0)
ORANGE = (255, 140, 0)
BLUE = (64, 142, 255)
PINK = (255, 105, 180)

BG_DARK = (23, 29, 41)
PANEL_DARK = (36, 45, 61)
GOLD_BORDER = (142, 121, 83)

TEXT_NORMAL = (230, 230, 230)
TEXT_GOLD = (232, 212, 157)

DAMAGE_COLOR = (230, 91, 91)
HEAL_COLOR = (118, 214, 154)
RARE_COLOR = (80, 150, 255)
EPIC_COLOR = (182, 138, 255)
LEGENDARY_COLOR = (255, 190, 70)

# ==========================================
# OVERWORLD MAP THEMES
# ==========================================

MAP_THEMES = {
    1: {
        "name": "Enchanted Forest",
        "required_level": 1,
        "bg_grass": (45, 110, 65),
        "bg_alt": (40, 98, 58),
        "obstacle_type": "tree",
        "obstacle_color": (24, 64, 38),
        "trunk_color": (102, 51, 14),
        "enemy_name": "Wild Skeleton",
        "enemy_level": 1,
        "enemy_hp": 60,
        "enemy_atk": 7,
        "portal": (8,8),
        "obstacles": [
            (3, 3), (3, 4), (5, 2), (6, 7),
            (2, 7), (7, 2), (1, 5), (8, 5)
        ]
    },

    2: {
        "name": "Shadow Dungeons",
        "required_level": 6,
        "bg_grass": (50, 50, 70),
        "bg_alt": (40, 40, 55),
        "obstacle_type": "mountain",
        "obstacle_color": (70, 70, 95),
        "mountain_shadow": (35, 35, 50),
        "enemy_name": "Dark Phantom",
        "enemy_level": 6,
        "enemy_hp": 130,
        "enemy_atk": 15,
        "portal": (8,8),
        "obstacles": [
            (2, 2), (2, 3), (2, 4), (7, 5),
            (7, 6), (4, 7), (5, 7), (5, 2)
        ]
    },

    3: {
        "name": "Volcanic Realm",
        "required_level": 8,
        "bg_grass": (90, 40, 30),
        "bg_alt": (75, 30, 20),
        "obstacle_type": "volcano",
        "obstacle_color": (50, 20, 15),
        "lava_color": (255, 100, 0),
        "enemy_name": "Inferno Dragon",
        "enemy_level": 8,
        "enemy_hp": 200,
        "enemy_atk": 20,
        "portal": (8,8),
        "obstacles": [
            (4, 4), (4, 5), (5, 4), (5, 5),
            (1, 8), (8, 1), (2, 2), (7, 7)
        ]
    }
}

ENEMY_ROSTER = {
    "Wild Skeleton" : {
        "level": 1, 
        "hp": 60,
        "attack": 7, 
        "exp": 25
    },
    "Forest Wolf": {
        "level": 2,
        "hp": 75,
        "attack": 9,
        "exp": 35
    }, 
    "Cave Goblin": {
        "level": 3,
        "hp": 100,
        "attack": 12,
        "exp": 45
    },
    "Dark Phantom":{
        "level": 6,
        "hp": 130,
        "attack": 15,
        "exp": 65
    },
    "Inferno Dragon": {
        "level": 8,
        "hp": 200,
        "attack": 20,
        "exp": 100
    },
    "Ancient Treant": {
        "level": 4,
        "hp" : 200,
        "attack": 15,
        "exp": 150
    },
    "Shadow Warlord": {
        "level": 10,
        "hp": 400,
        "attack": 25,
        "exp": 200
    }
}
MAP_ENEMY_POOLS = {
    1: ["Wild Skeleton", "Forest Wolf", "Cave Goblin"],
    2: ["Dark Phantom"],
    3: ["Inferno Dragon"]
}
MAP_BOSSES = {
    1: "Ancient Treant",
    2: "Shadow Warlord"
}

# ==========================================
# BATTLE FIELD MAP BG
# ==========================================

BATTLE_BACKGROUND_FILES = {
    1: "enchanted_forest.png",
    2: "shadow_dungeons.png",
    3: "volcanic_realm.png"
}

# ==========================================
# GAME FONTS
# ==========================================

# FONT = pygame.font.SysFont("georgia", 14)
# FONT_BOLD = pygame.font.SysFont("georgia", 15, bold=True)
# FONT_TITLE = pygame.font.SysFont("georgia", 20, bold=True)
# FONT_FX = pygame.font.SysFont("georgia", 24, bold=True)

# ==========================================
# GAME FONTS
# ==========================================

class BitmapFont:
    def __init__(self, image_path, scale=2):
        sheet = pygame.image.load(image_path)
        self.scale = scale

        sheet_w, sheet_h = sheet.get_size()
        cols, rows = 26, 7
        cell_w = sheet_w / cols
        cell_h = sheet_h / rows

        chars = [
            "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
            "abcdefghijklmnopqrstuvwxyz",
            "0123456789!\"#$%&'()*+,-./:",
            ";<=>?[\\]^_`{|}~@■ÄÁÀÂÅÃäáà",
            "âåãÏÍÌÎïíìîÜÚÙÛüúùûÖÓÒÔÕöó",
            "òôõËÉÈÊëéèêŸÝỲŶÿýỳŷÇçÑñÆæŒœß",
            "ðÐÞþ¿¡",
        ]

        self.glyphs = {}
        self.space_width = int(cell_w * 0.6 * scale)

        for r, row_str in enumerate(chars):
            for c, ch in enumerate(row_str):
                x = int(round(c * cell_w))
                y = int(round(r * cell_h))
                w = min(int(round(cell_w)), sheet_w - x)
                h = min(int(round(cell_h)), sheet_h - y)

                if w <= 0 or h <= 0:
                    continue

                glyph = sheet.subsurface(pygame.Rect(x, y, w, h)).copy()

                bounds = glyph.get_bounding_rect()
                if bounds.width > 0:
                    glyph = glyph.subsurface(pygame.Rect(bounds.x, 0, bounds.width, h))

                scaled_w = max(1, int(glyph.get_width() * scale))
                scaled_h = max(1, int(h * scale))
                self.glyphs[ch] = pygame.transform.scale(glyph, (scaled_w, scaled_h))

    def render(self, text, antialias, color, spacing=2):
        surfaces = []
        total_w = 0
        max_h = 0

        for ch in text:
            if ch == " ":
                surfaces.append(None)
                total_w += self.space_width + spacing
            elif ch in self.glyphs:
                tinted = self.glyphs[ch].copy()
                tinted.fill(color, special_flags=pygame.BLEND_RGBA_MULT)
                surfaces.append(tinted)
                total_w += tinted.get_width() + spacing
                max_h = max(max_h, tinted.get_height())

        if total_w > 0:
            total_w -= spacing

        result = pygame.Surface((max(1, total_w), max(1, max_h)), pygame.SRCALPHA)
        x = 0
        for surf in surfaces:
            if surf is None:
                x += self.space_width + spacing
            else:
                result.blit(surf, (x, 0))
                x += surf.get_width() + spacing

        return result


FONT = pygame.font.SysFont("georgia", 15)
FONT_BOLD = pygame.font.SysFont("georgia", 15, bold=True)
FONT_TITLE = BitmapFont(
    os.path.join(ASSETS_DIR, "fonts", "20240412fineFantasyStrategiesFont.png"),
    scale=3.5,
)
FONT_FX = pygame.font.SysFont("georgia", 24, bold=True)