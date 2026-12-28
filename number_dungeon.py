#!/usr/bin/env python3
"""
SPIREBREAKER
============
A real-time action game. Climb ten floors, fight room by room, dodge ten
bosses and claim the star at the top. The game saves by itself.

Install once:   pip install pygame-ce
Start:          python number_dungeon.py
Make an .exe:   double-click build_exe.bat (keep it next to this file)

Controls:       WASD move, SPACE dash, mouse aim, left click attack (or J),
                Q / right click and E skills, R potion, F use, Esc pause,
                F11 full screen
"""

import array
import json
import math
import os
import random
import struct
import sys
from collections import deque
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

try:
    import pygame
except ImportError:
    HELP = ("This game needs pygame.\n\nOpen Command Prompt or Terminal and "
            "run:\n\n    python -m pip install pygame-ce")
    try:
        import tkinter
        from tkinter import messagebox
        tkinter.Tk().withdraw()
        messagebox.showinfo("One more step", HELP)
    except Exception:
        print(HELP)
        input("\nPress Enter to close.")
    sys.exit(1)

W, H = 1280, 720
INK = (238, 236, 245)
MUTED = (150, 148, 172)
GOLD = (255, 205, 92)
RED = (232, 78, 86)
GREEN = (96, 214, 132)
BLUE = (86, 156, 255)
PURPLE = (176, 112, 240)
ORANGE = (255, 140, 60)
CYAN = (90, 220, 225)
WHITE = (255, 255, 255)
DARK = (16, 14, 26)

# wall color, floor color, light tint for each floor

# ===========================================================================
# The world: heroes, floors, enemies, bosses and boons
# ===========================================================================

FINAL_FLOOR = 10
TILE = 48
COLS, ROWS = 24, 13
ROOM_X, ROOM_Y = 64, 72
INNER = pygame.Rect(ROOM_X + TILE, ROOM_Y + TILE,
                    (COLS - 2) * TILE, (ROWS - 2) * TILE)
SAVE_DIR = Path.home()
SLOTS = 3

# melee heroes swing an arc; ranged heroes shoot
HEROES = {
    "Knight": dict(hp=150, speed=235, damage=26, rate=0.40, reach=96,
                   shot=0, color=(92, 148, 232), skills=("whirl", "bulwark"),
                   about="Sword and shield. Hard to kill."),
    "Mage": dict(hp=95, speed=235, damage=24, rate=0.36, reach=0, shot=600,
                 color=(166, 96, 232), skills=("meteor", "nova"),
                 about="Fireballs from a safe distance."),
    "Rogue": dict(hp=105, speed=290, damage=16, rate=0.20, reach=76, shot=0,
                  color=(70, 188, 124), skills=("knives", "vanish"),
                  about="Very fast daggers and faster feet."),
    "Ranger": dict(hp=105, speed=262, damage=20, rate=0.30, reach=0, shot=860,
                   color=(214, 160, 66), skills=("volley", "mines"),
                   about="Long range arrows and traps."),
    "Paladin": dict(hp=165, speed=222, damage=30, rate=0.48, reach=102,
                    shot=0, color=(240, 214, 120), skills=("smite", "mend"),
                    about="Heavy hammer, holy healing."),
    "Necromancer": dict(hp=100, speed=236, damage=20, rate=0.34, reach=0,
                        shot=470, color=(92, 214, 190),
                        skills=("spirits", "drain"),
                        about="Seeking bolts and loyal ghosts."),
    "Berserker": dict(hp=170, speed=248, damage=34, rate=0.50, reach=104,
                      shot=0, color=(232, 92, 70), skills=("leap", "rage"),
                      about="Huge axe. Jumps into trouble."),
}

# name, cooldown in seconds, description
SKILLS = {
    "whirl": ("Whirlwind", 5, "Spin and hit all around you"),
    "bulwark": ("Bulwark", 11, "Nothing can hurt you for 3 seconds"),
    "meteor": ("Meteor", 6, "A huge blast where you aim"),
    "nova": ("Frost Nova", 9, "Freeze everything near you"),
    "knives": ("Knife Fan", 4, "Throw nine knives"),
    "vanish": ("Vanish", 10, "Vanish, speed up, always crit"),
    "volley": ("Volley", 4, "Seven arrows that pierce"),
    "mines": ("Fire Traps", 7, "Drop traps that explode"),
    "smite": ("Smite", 7, "Holy light where you aim"),
    "mend": ("Mend", 14, "Restore a third of your health"),
    "spirits": ("Spirits", 12, "Summon three hunting ghosts"),
    "drain": ("Drain", 8, "Pull life from enemies nearby"),
    "leap": ("Leap", 5, "Jump to your aim and slam"),
    "rage": ("Rage", 12, "Attack much faster for 5 seconds"),
}

DIFFICULTY = {"Story": (0.55, 0.8), "Normal": (1.0, 1.0), "Hard": (1.7, 1.4)}

# name, hazard, ground, ground2, wall, accent, drifting particle, about
BIOMES = [
    ("Verdant Gate", None, (104, 164, 92), (94, 152, 84), (126, 112, 96),
     (180, 240, 120), "leaf", "Where the climb begins."),
    ("Cinder Forge", "lava", (112, 82, 76), (100, 72, 68), (74, 52, 56),
     (255, 140, 50), "ember", "Mind the molten pools."),
    ("Frostglass Hall", "ice", (168, 208, 232), (154, 196, 224),
     (96, 134, 180), (230, 250, 255), "snow", "The floor is slippery."),
    ("Clockwork Loft", "saws", (168, 138, 96), (154, 126, 88), (108, 86, 66),
     (255, 204, 90), "spark", "Keep clear of the blades."),
    ("Blight Gardens", "gas", (118, 140, 86), (108, 128, 80), (82, 76, 104),
     (172, 240, 70), "spore", "The vents breathe poison."),
    ("Gale Terraces", "wind", (196, 186, 164), (184, 174, 152),
     (128, 140, 168), (200, 236, 255), "leaf", "The wind will push you."),
    ("Hollow Dark", "dark", (84, 80, 112), (76, 72, 102), (48, 44, 72),
     (170, 140, 255), "spore", "Your light is all you have."),
    ("Storm Crown", "storm", (108, 124, 150), (98, 114, 140), (60, 72, 104),
     (255, 244, 120), "rain", "Lightning seeks you out."),
    ("The Rift", "wells", (96, 66, 128), (88, 60, 118), (52, 34, 84),
     (255, 110, 230), "star", "Gravity is broken here."),
    ("Astral Summit", "stars", (58, 62, 112), (52, 56, 102), (168, 138, 78),
     (255, 220, 130), "star", "The stars are falling."),
]

# behaviour, health, speed, touch damage, size, color
ENEMIES = {
    "blob": (44, 92, 10, 22, (120, 214, 96)),
    "spitter": (34, 80, 9, 20, (232, 96, 168)),
    "charger": (64, 70, 16, 25, (222, 142, 72)),
    "bomber": (26, 150, 22, 17, (236, 76, 72)),
    "splitter": (58, 78, 11, 27, (84, 196, 214)),
    "mini": (18, 130, 7, 13, (120, 224, 232)),
    "turret": (72, 0, 9, 24, (166, 134, 232)),
    "wisp": (24, 175, 9, 15, (250, 226, 110)),
    "brute": (130, 58, 20, 34, (170, 110, 100)),
}
FLOOR_ENEMIES = [
    ["blob", "blob", "spitter"],
    ["blob", "spitter", "bomber"],
    ["blob", "charger", "spitter", "wisp"],
    ["turret", "charger", "bomber", "blob"],
    ["splitter", "spitter", "bomber", "wisp"],
    ["wisp", "charger", "spitter", "brute"],
    ["wisp", "bomber", "splitter", "brute"],
    ["turret", "brute", "charger", "spitter"],
    ["splitter", "brute", "turret", "wisp", "bomber"],
    ["brute", "turret", "charger", "splitter", "spitter", "wisp"],
]

# name, title, color, look, health, attack patterns
BOSSES = [
    ("Thornmaw", "Keeper of the Gate", (108, 170, 76), "horns", 650,
     ["burst", "charge"]),
    ("Pyra", "Mother of the Forge", (236, 110, 56), "flame", 1000,
     ["rain", "ring"]),
    ("Glacius", "The Glass Tyrant", (132, 204, 244), "crystal", 1350,
     ["ring", "wall"]),
    ("Gearhart", "The Iron Hour", (196, 156, 92), "gear", 1750,
     ["spiral", "charge"]),
    ("Mireille", "The Blight Bloom", (180, 96, 190), "petals", 2150,
     ["rain", "summon", "burst"]),
    ("Zephyra", "Empress of Gales", (190, 224, 240), "wings", 2550,
     ["spiral", "blink", "burst"]),
    ("Noctis", "The Hollow Shade", (112, 92, 168), "hood", 3000,
     ["blink", "ring", "summon"]),
    ("Voltaris", "Herald of Storms", (250, 216, 80), "bolts", 3500,
     ["laser", "rain", "charge"]),
    ("Umbra", "Eye of the Rift", (216, 76, 196), "eye", 4100,
     ["laser", "spiral", "summon"]),
    ("Aurelion", "The Crown Star", (255, 196, 84), "crown", 6000,
     ["ring", "laser", "rain", "charge", "spiral", "wall"]),
]

# title, description, color
BOONS = {
    "power": ("Titan's Might", "+20% damage", (232, 92, 80)),
    "haste": ("Quickened Hands", "+15% attack speed", (250, 196, 70)),
    "swift": ("Windrunner", "+9% movement speed", (120, 220, 200)),
    "heart": ("Great Heart", "+30 max health, heal 40", (240, 90, 130)),
    "crit": ("Keen Edge", "+12% critical chance", (255, 150, 60)),
    "leech": ("Soul Thirst", "Heal 3 for every kill", (170, 80, 200)),
    "dash": ("Blink Boots", "Dash recharges 25% faster", (90, 170, 255)),
    "multi": ("Split Strike", "Extra shot, or a wider swing", (130, 210, 90)),
    "focus": ("Clear Mind", "Skills recharge 15% faster", (110, 140, 240)),
    "burn": ("Kindling", "Your hits set enemies alight", (255, 120, 40)),
    "frost": ("Winter's Bite", "Hits may freeze enemies", (150, 220, 255)),
    "greed": ("Lucky Coin", "+40% gold", (255, 210, 80)),
}


# ===========================================================================
# Saving. Three slots, written automatically, safe against crashes.
# ===========================================================================

def slot_path(slot):
    return SAVE_DIR / f".spirebreaker_slot{slot}.json"


def records_path():
    return SAVE_DIR / ".spirebreaker_records.json"


def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return default


def write_json(path, data):
    """Write to a spare file first so a crash never damages the old save."""
    spare = Path(str(path) + ".tmp")
    try:
        with open(spare, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        os.replace(spare, path)
        return True
    except OSError:
        return False


def read_slot(slot):
    data = read_json(slot_path(slot), None)
    if isinstance(data, dict) and {"run", "checkpoint"} <= set(data):
        return data
    return None


def latest_slot():
    used = [s for s in range(1, SLOTS + 1) if read_slot(s)]
    if not used:
        return None
    return max(used, key=lambda s: slot_path(s).stat().st_mtime)


def new_run(hero, difficulty):
    return {"hero": hero, "difficulty": difficulty, "floor": 1,
            "seed": random.randrange(10 ** 9), "room": None, "cleared": [],
            "used": [], "hp": HEROES[hero]["hp"], "boons": [], "gold": 30,
            "potions": 2, "kills": 0, "time": 0.0, "boss_dead": False}


def clock_text(seconds):
    minutes, seconds = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return (f"{hours}:{minutes:02}:{seconds:02}" if hours
            else f"{minutes}:{seconds:02}")


def floor_plan(seed, floor):
    """The rooms of one floor as {(x, y): kind}. Same seed, same floor."""
    rng = random.Random(seed * 31 + floor)
    wanted = 7 + floor // 2
    rooms = [(2, 2)]
    while len(rooms) < wanted:
        # mostly grow from the newest rooms, but never get boxed in there
        x, y = rng.choice(rooms[-3:] if rng.random() < 0.75 else rooms)
        dx, dy = rng.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        spot = (x + dx, y + dy)
        if 0 <= spot[0] < 6 and 0 <= spot[1] < 5 and spot not in rooms:
            rooms.append(spot)
    distance = {(2, 2): 0}
    queue = deque([(2, 2)])
    while queue:
        x, y = queue.popleft()
        for spot in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if spot in rooms and spot not in distance:
                distance[spot] = distance[(x, y)] + 1
                queue.append(spot)
    plan = {spot: "fight" for spot in rooms}
    plan[(2, 2)] = "start"
    far = max(rooms, key=lambda s: distance[s])
    plan[far] = "boss"
    others = [s for s in rooms if plan[s] == "fight"]
    rng.shuffle(others)
    for kind, spot in zip(("treasure", "shop", "shrine"), others):
        plan[spot] = kind
    return plan


# ===========================================================================
# Sound (made from scratch, so no sound files are needed)
# ===========================================================================

class Sounds:
    def __init__(self):
        self.on = True
        self.bank = {}
        try:
            pygame.mixer.init(22050, -16, 1, 512)
            rate, _, channels = pygame.mixer.get_init()
        except (pygame.error, TypeError):
            return
        recipes = {
            # start pitch, end pitch, seconds, noise amount, volume
            "click": (700, 900, 0.05, 0.0, 0.18),
            "step": (120, 80, 0.05, 0.6, 0.08),
            "coin": (900, 1500, 0.14, 0.0, 0.22),
            "hit": (220, 60, 0.16, 0.7, 0.35),
            "fire": (500, 90, 0.45, 0.8, 0.28),
            "hurt": (200, 90, 0.22, 0.3, 0.35),
            "heal": (400, 1000, 0.35, 0.0, 0.2),
            "boom": (120, 30, 0.6, 0.85, 0.45),
            "win": (500, 1000, 0.5, 0.0, 0.25),
            "lose": (300, 70, 0.9, 0.1, 0.3),
            "r0": (392, 392, 0.3, 0.0, 0.25),
            "r1": (494, 494, 0.3, 0.0, 0.25),
            "r2": (587, 587, 0.3, 0.0, 0.25),
            "r3": (784, 784, 0.3, 0.0, 0.25),
        }
        rng = random.Random(1)
        for name, (start, end, length, noise, volume) in recipes.items():
            samples = array.array("h")
            count, phase = int(rate * length), 0.0
            for i in range(count):
                t = i / count
                phase += 2 * math.pi * (start + (end - start) * t) / rate
                wave = (math.sin(phase) * (1 - noise)
                        + rng.uniform(-1, 1) * noise)
                envelope = min(1.0, i / 100) * (1 - t) ** 1.5
                value = int(wave * envelope * volume * 32000)
                samples.extend([value] * channels)
            self.bank[name] = pygame.mixer.Sound(buffer=samples.tobytes())

    def play(self, name):
        if self.on and name in self.bank:
            self.bank[name].play()


# ===========================================================================
# Drawing tools
# ===========================================================================

def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def lighter(color, t=0.35):
    return mix(color, WHITE, t)


def darker(color, t=0.4):
    return mix(color, (0, 0, 0), t)


FONTS, TEXTS, CACHE = {}, {}, {}


def font(size, bold=False, serif=False):
    key = (size, bold, serif)
    if key not in FONTS:
        names = ("georgia,palatinolinotype,dejavuserif" if serif
                 else "segoeui,helveticaneue,arial,dejavusans")
        FONTS[key] = pygame.font.SysFont(names, size, bold=bold)
    return FONTS[key]


def text(surf, message, size, color, pos, anchor="center", bold=False,
         serif=False, shadow=True):
    key = (message, size, color, bold, serif)
    if key not in TEXTS:
        if len(TEXTS) > 600:
            TEXTS.clear()
        f = font(size, bold, serif)
        TEXTS[key] = (f.render(message, True, color),
                      f.render(message, True, (0, 0, 0)))
    image, dark = TEXTS[key]
    rect = image.get_rect(**{anchor: (int(pos[0]), int(pos[1]))})
    if shadow:
        dark.set_alpha(150)
        surf.blit(dark, rect.move(2, 2))
    surf.blit(image, rect)
    return rect


def gradient(size, top, bottom):
    key = ("gradient", size, top, bottom)
    if key not in CACHE:
        strip = pygame.Surface((1, 64))
        for y in range(64):
            strip.set_at((0, y), mix(top, bottom, y / 63))
        CACHE[key] = pygame.transform.smoothscale(strip, size)
    return CACHE[key]


def glow(radius, color):
    """A soft round light, meant to be blitted with BLEND_RGB_ADD."""
    key = ("glow", radius, color)
    if key not in CACHE:
        surf = pygame.Surface((radius * 2, radius * 2))
        for r in range(radius, 0, -2):
            strength = (1 - r / radius) ** 1.4
            pygame.draw.circle(surf, mix((0, 0, 0), color, strength),
                               (radius, radius), r)
        CACHE[key] = surf
    return CACHE[key]


def add_glow(surf, pos, radius, color):
    surf.blit(glow(radius, color), (pos[0] - radius, pos[1] - radius),
              special_flags=pygame.BLEND_RGB_ADD)


def box(surf, rect, color, alpha=255, radius=14, border=None, width=2):
    layer = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(layer, (*color, alpha), layer.get_rect(),
                     border_radius=radius)
    if border:
        pygame.draw.rect(layer, border, layer.get_rect(), width,
                         border_radius=radius)
    surf.blit(layer, rect)


TRIM = (178, 140, 78)


def panel(surf, rect, border=TRIM, alpha=240):
    """An obsidian plate with a gold frame and little corner gems."""
    box(surf, rect.move(0, 8), (0, 0, 0), 100, 14)
    face = gradient(rect.size, (40, 30, 52), (14, 11, 22)).convert_alpha()
    mask = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, alpha), mask.get_rect(),
                     border_radius=12)
    face.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    surf.blit(face, rect)
    pygame.draw.rect(surf, darker(border, 0.25), rect, 2, border_radius=12)
    pygame.draw.rect(surf, darker(border, 0.65), rect.inflate(-10, -10), 1,
                     border_radius=8)
    for x, y in (rect.topleft, rect.topright, rect.bottomleft,
                 rect.bottomright):
        cx = x + (7 if x == rect.left else -7)
        cy = y + (7 if y == rect.top else -7)
        pygame.draw.polygon(surf, border, [(cx, cy - 6), (cx + 6, cy),
                                           (cx, cy + 6), (cx - 6, cy)])
        pygame.draw.circle(surf, lighter(border, 0.6), (cx - 1, cy - 1), 2)


def meter(surf, rect, ratio, color, label=""):
    ratio = max(0.0, min(1.0, ratio))
    box(surf, rect, (8, 6, 14), 235, 5)
    fill = rect.inflate(-4, -4)
    fill.w = int(fill.w * ratio)
    if fill.w > 1:
        surf.blit(gradient(fill.size, lighter(color, 0.35),
                           darker(color, 0.35)), fill)
        pygame.draw.line(surf, lighter(color, 0.65), fill.topleft,
                         (fill.right - 1, fill.top))
    pygame.draw.rect(surf, darker(TRIM, 0.2), rect, 1, border_radius=5)
    if label:
        text(surf, label, max(12, rect.h - 6), WHITE, rect.center, bold=True)


def orb(surf, center, radius, ratio, color, age, label):
    """A glass globe of liquid, like in action role playing games."""
    ratio = max(0.0, min(1.0, ratio))
    size = radius * 2
    layer = pygame.Surface((size, size), pygame.SRCALPHA)
    layer.fill((14, 10, 22, 255))
    if ratio > 0:
        level = size * (1 - ratio)
        wave = [(x, level + math.sin(x * 0.07 + age * 2.4) * 4)
                for x in range(0, size + 8, 8)]
        liquid = gradient((size, size), lighter(color, 0.25),
                          darker(color, 0.55)).convert_alpha()
        cut = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.polygon(cut, WHITE, wave + [(size, size), (0, size)])
        liquid.blit(cut, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        layer.blit(liquid, (0, 0))
    mask = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.circle(mask, WHITE, (radius, radius), radius)
    layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    shine = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.ellipse(shine, (255, 255, 255, 55),
                        (radius * 0.45, radius * 0.18, radius * 0.95,
                         radius * 0.55))
    layer.blit(shine, (0, 0))
    add_glow(surf, center, int(radius * 1.45), darker(color, 0.72))
    surf.blit(layer, layer.get_rect(center=center))
    pygame.draw.circle(surf, darker(TRIM, 0.35), center, radius + 6, 7)
    pygame.draw.circle(surf, TRIM, center, radius + 3, 3)
    for i in range(4):
        a = i * math.pi / 2 + math.pi / 4
        pygame.draw.circle(surf, lighter(TRIM, 0.4),
                           (center[0] + math.cos(a) * (radius + 3),
                            center[1] + math.sin(a) * (radius + 3)), 5)
    text(surf, label, 17, WHITE, center, bold=True)


def shadow(surf, x, y, width, alpha=110):
    layer = pygame.Surface((width, max(4, width // 3)), pygame.SRCALPHA)
    pygame.draw.ellipse(layer, (0, 0, 0, alpha), layer.get_rect())
    surf.blit(layer, layer.get_rect(center=(int(x), int(y))))


# ===========================================================================
# Particles and floating numbers
# ===========================================================================

class Effects:
    def __init__(self):
        self.sparks = []
        self.words = []

    def burst(self, pos, color, count=24, speed=220, gravity=300, size=10):
        for _ in range(count):
            angle = random.uniform(0, math.tau)
            power = random.uniform(0.2, 1) * speed
            life = random.uniform(0.3, 0.9)
            self.sparks.append([pos[0], pos[1], math.cos(angle) * power,
                                math.sin(angle) * power, life, life, color,
                                random.randint(size // 2, size), gravity])

    def float_text(self, pos, message, color, size=30):
        self.words.append([pos[0], pos[1], message, color, 1.3, size])

    def update(self, dt):
        for p in self.sparks:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] += p[8] * dt
            p[4] -= dt
        self.sparks = [p for p in self.sparks if p[4] > 0]
        for w in self.words:
            w[1] -= 40 * dt
            w[4] -= dt
        self.words = [w for w in self.words if w[4] > 0]

    def draw(self, surf):
        for x, y, _, _, life, full, color, size, _ in self.sparks:
            radius = max(2, int(size * (life / full)))
            add_glow(surf, (int(x), int(y)), radius, color)
        for x, y, message, color, _, size in self.words:
            text(surf, message, size, color, (x, y), bold=True)

    def clear(self):
        self.sparks, self.words = [], []


# ===========================================================================
# Interface building blocks
# ===========================================================================

class Button:
    def __init__(self, rect, label, action, keys=(), color=(92, 76, 160),
                 enabled=True, size=22, tag=None):
        self.rect = pygame.Rect(rect)
        self.label = label
        self.action = action
        self.keys = keys
        self.color = color
        self.enabled = enabled
        self.size = size
        self.tag = tag
        self.hover = 0.0

    def draw(self, surf, mouse, dt, selected=False):
        over = self.enabled and self.rect.collidepoint(mouse)
        self.hover += ((1 if over or selected else 0) - self.hover) * min(
            1, dt * 14)
        color = self.color if self.enabled else (66, 62, 82)
        rect = self.rect.move(0, -int(3 * self.hover))
        box(surf, self.rect.move(0, 5), (0, 0, 0), 110, 12)
        image = gradient(rect.size, lighter(color, 0.12 + 0.2 * self.hover),
                         darker(color, 0.25)).convert_alpha()
        mask = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(mask, WHITE, mask.get_rect(), border_radius=12)
        image.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        surf.blit(image, rect)
        edge = GOLD if selected else lighter(color, 0.45)
        pygame.draw.rect(surf, edge, rect, 3 if selected else 1,
                         border_radius=12)
        if self.label:
            text(surf, self.label, self.size,
                 INK if self.enabled else MUTED, rect.center, bold=True)


class Scene:
    overlay = False

    def __init__(self, app):
        self.app = app
        self.buttons = []
        self.timers = []
        self.dt = 1 / 60
        self.age = 0.0

    def after(self, seconds, function):
        self.timers.append([seconds, function])

    @property
    def busy(self):
        return bool(self.timers)

    def update(self, dt):
        self.dt = dt
        self.age += dt
        due = []
        for timer in self.timers:
            timer[0] -= dt
            if timer[0] <= 0:
                due.append(timer)
        for timer in due:
            self.timers.remove(timer)
            timer[1]()

    def handle(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for button in self.buttons:
                if button.enabled and button.rect.collidepoint(event.pos):
                    self.app.sounds.play("click")
                    button.action()
                    return True
        elif event.type == pygame.KEYDOWN:
            for button in self.buttons:
                if button.enabled and event.key in button.keys:
                    self.app.sounds.play("click")
                    button.action()
                    return True
        return False

    def draw_buttons(self, surf):
        for button in self.buttons:
            button.draw(surf, self.app.mouse, self.dt)

    def draw(self, surf):
        self.draw_buttons(surf)


class Popup(Scene):
    """A dialog box over the current screen."""
    overlay = True

    def __init__(self, app, title, lines, choices, icon=None, color=GOLD):
        super().__init__(app)
        self.title, self.lines, self.icon, self.color = title, lines, icon, color
        height = 230 + 30 * len(lines) + (110 if icon else 0)
        self.rect = pygame.Rect(0, 0, 580, height)
        self.rect.center = (W // 2, H // 2)
        width = 230
        total = len(choices) * (width + 20) - 20
        for i, (label, action) in enumerate(choices):
            keys = [pygame.K_1 + i]
            if i == 0:
                keys += [pygame.K_RETURN, pygame.K_SPACE]
            if i == len(choices) - 1:
                keys.append(pygame.K_ESCAPE)
            self.buttons.append(Button(
                (W // 2 - total // 2 + i * (width + 20),
                 self.rect.bottom - 80, width, 52), label,
                lambda a=action: self.choose(a), keys))

    def choose(self, action):
        if self.age < 0.25:  # ignore keys still held from walking
            return
        self.app.pop()
        if action:
            action()

    def draw(self, surf):
        panel(surf, self.rect)
        y = self.rect.y + 44
        text(surf, self.title, 34, self.color, (W // 2, y), serif=True,
             bold=True)
        y += 46
        if self.icon:
            add_glow(surf, (W // 2, y + 45), 90, (70, 55, 30))
            bob = math.sin(self.age * 3) * 4
            draw_sprite(surf, self.icon, W // 2, y + 45 + bob, 110)
            y += 110
        for line in self.lines:
            text(surf, line, 20, INK, (W // 2, y + 8))
            y += 30
        self.draw_buttons(surf)


# ===========================================================================
# Art. Every character is drawn large, outlined and shrunk for smooth edges,
# as a set of animation frames.
# ===========================================================================

FRAMES = 12
EDGE = (30, 22, 40)


def disc(s, color, x, y, rx, ry=None, shine=True):
    ry = ry or rx
    pygame.draw.ellipse(s, color, (x - rx, y - ry, rx * 2, ry * 2))
    if shine:
        pygame.draw.ellipse(s, lighter(color, 0.28),
                            (x - rx * 0.62, y - ry * 0.72, rx * 0.9,
                             ry * 0.62))


def shape(s, color, points):
    pygame.draw.polygon(s, color, points)


def outlined(s, width=5):
    """Give a finished drawing a dark outline all round."""
    mask = pygame.mask.from_surface(s, 120)
    edge = mask.to_surface(setcolor=EDGE, unsetcolor=(0, 0, 0, 0))
    out = pygame.Surface(s.get_size(), pygame.SRCALPHA)
    for i in range(12):
        angle = i * math.tau / 12
        out.blit(edge, (math.cos(angle) * width, math.sin(angle) * width))
    out.blit(s, (0, 0))
    return out


def face(s, x, y, gap=16, size=9, angry=False, color=(30, 20, 40)):
    for side in (-1, 1):
        cx = x + side * gap
        disc(s, WHITE, cx, y, size, size * 1.2, False)
        disc(s, color, cx + 3, y + 2, size * 0.58, size * 0.75, False)
        disc(s, WHITE, cx + 1, y - 2, size * 0.22, None, False)
        if angry:
            pygame.draw.line(s, EDGE, (cx + side * 13, y - 19),
                             (cx - side * 9, y - 9), 6)


def draw_hero_frame(s, name, step):
    """A 192 x 192 drawing of a hero. `step` runs 0..1 through a walk."""
    color = HEROES[name]["color"]
    swing = math.sin(step * math.tau)
    bob = abs(math.cos(step * math.tau)) * 6
    for side in (-1, 1):
        lift = max(0, swing * side) * 14
        disc(s, (82, 60, 52), 96 + side * 22 + swing * side * 6,
             162 - lift, 17, 12)
    cape_sway = swing * 7
    shape(s, darker(color, 0.35), [(66, 92 - bob), (126, 92 - bob),
                                   (144 + cape_sway, 160),
                                   (48 + cape_sway, 160)])
    disc(s, color, 96, 122 - bob, 34, 36)
    pygame.draw.rect(s, (96, 66, 46), (64, 130 - bob, 64, 11))
    pygame.draw.rect(s, (255, 208, 96), (88, 128 - bob, 16, 15))
    top = 68 - bob
    skin = (192, 226, 208) if name == "Necromancer" else (250, 206, 166)
    disc(s, skin, 96, top, 40, 37)
    face(s, 98, top + 4)
    if name == "Knight":
        disc(s, (196, 208, 228), 96, top - 24, 43, 23)
        pygame.draw.rect(s, (196, 208, 228), (53, top - 24, 86, 12))
        shape(s, (232, 76, 80), [(92, top - 46), (120, top - 57),
                                 (150, top - 46), (108, top - 40)])
    elif name == "Mage":
        shape(s, color, [(40, top - 18), (152, top - 18), (120, top - 34),
                         (132, top - 56), (80, top - 40)])
        pygame.draw.rect(s, (255, 208, 96), (68, top - 30, 56, 9))
    elif name == "Rogue":
        shape(s, darker(color, 0.15), [(52, top + 6), (58, top - 34),
                                       (96, top - 52), (138, top - 34),
                                       (142, top + 6), (124, top - 20),
                                       (70, top - 20)])
        pygame.draw.rect(s, (46, 60, 62), (60, top + 16, 74, 18),
                         border_radius=8)
    elif name == "Ranger":
        shape(s, (96, 140, 78), [(52, top - 14), (100, top - 54),
                                 (150, top - 30), (140, top - 14)])
        shape(s, (232, 90, 70), [(112, top - 40), (150, top - 57),
                                 (130, top - 34)])
    elif name == "Paladin":
        disc(s, (244, 232, 186), 96, top - 24, 42, 21)
        pygame.draw.ellipse(s, (255, 236, 120), (56, top - 56, 80, 22), 8)
    elif name == "Necromancer":
        shape(s, (66, 56, 96), [(50, top + 24), (50, top - 22),
                                (96, top - 56), (142, top - 22),
                                (142, top + 24), (126, top - 16),
                                (66, top - 16)])
    else:
        for side in (-1, 1):
            shape(s, (240, 228, 206), [(96 + side * 28, top - 28),
                  (96 + side * 66, top - 56), (96 + side * 48, top - 8)])
        disc(s, (134, 134, 150), 96, top - 24, 40, 19)
        shape(s, (228, 112, 46), [(66, top + 16), (130, top + 16),
                                  (112, top + 48), (96, top + 58),
                                  (80, top + 48)])


def draw_enemy_frame(s, kind, step, color):
    swing = math.sin(step * math.tau)
    if kind in ("blob", "splitter", "mini"):
        wide, tall = 58 + swing * 8, 50 - swing * 8
        disc(s, color, 96, 150 - tall, wide, tall)
        face(s, 98, 144 - tall, 18, 11, angry=True)
        if kind == "splitter":
            pygame.draw.line(s, darker(color, 0.4), (96, 108 - tall),
                             (96, 132 - tall), 6)
    elif kind == "spitter":
        for i in range(5):
            x = 52 + i * 22
            pygame.draw.line(s, darker(color, 0.3), (96, 110),
                             (x + math.sin(step * math.tau + i) * 10, 168), 11)
        disc(s, color, 96, 92 + swing * 6, 50, 48)
        disc(s, WHITE, 100, 86 + swing * 6, 26, 28, False)
        disc(s, (60, 10, 60), 106, 90 + swing * 6, 13, 15, False)
        disc(s, darker(color, 0.55), 98, 126 + swing * 6, 15, 8, False)
    elif kind == "charger":
        for i, x in enumerate((56, 82, 112, 138)):
            disc(s, darker(color, 0.45), x, 154 - max(0, math.sin(
                step * math.tau + i * 1.7)) * 16, 12, 16)
        disc(s, color, 96, 108, 62, 46)
        for side in (-1, 1):
            shape(s, (248, 236, 214), [(96 + side * 30, 126),
                  (96 + side * 66, 104), (96 + side * 46, 140)])
        face(s, 100, 94, 20, 10, angry=True)
        disc(s, darker(color, 0.25), 98, 126, 20, 14)
    elif kind == "bomber":
        for side in (-1, 1):
            disc(s, (70, 40, 46), 96 + side * 24,
                 162 - max(0, swing * side) * 18, 14, 10)
        disc(s, color, 96, 108, 46 + swing * 3, 46)
        pygame.draw.line(s, (230, 200, 130), (108, 66), (128, 38), 9)
        disc(s, (255, 230, 90), 130, 34, 12 + swing * 5, None, False)
        face(s, 98, 108, 17, 11, angry=True)
    elif kind == "turret":
        disc(s, (112, 104, 128), 96, 152, 54, 24)
        lift = swing * 8
        shape(s, color, [(96, 32 + lift), (136, 88 + lift), (96, 144 + lift),
                         (56, 88 + lift)])
        shape(s, lighter(color, 0.35), [(96, 32 + lift), (96, 144 + lift),
                                        (56, 88 + lift)])
        disc(s, WHITE, 96, 88 + lift, 15, 19, False)
        disc(s, (80, 20, 120), 96, 90 + lift, 8, 12, False)
    elif kind == "wisp":
        for i in range(4, 0, -1):
            disc(s, mix(color, (255, 120, 60), i / 5),
                 96 - i * 14 + math.sin(step * math.tau + i) * 8,
                 110 + i * 8, 34 - i * 6, None, False)
        disc(s, color, 100, 96 + swing * 10, 36)
        face(s, 104, 96 + swing * 10, 13, 8)
    else:  # brute
        for side in (-1, 1):
            disc(s, darker(color, 0.3), 96 + side * 30,
                 164 - max(0, swing * side) * 10, 22, 16)
        disc(s, color, 96, 108, 62, 60)
        for side in (-1, 1):
            disc(s, lighter(color, 0.12), 96 + side * 64,
                 118 + swing * side * 16, 24, 28)
        disc(s, darker(color, 0.15), 96, 66, 30, 24)
        face(s, 98, 66, 12, 8, angry=True, color=(200, 30, 20))


def draw_boss_frame(s, index, step):
    """A 320 x 320 drawing of one of the ten bosses."""
    _, _, color, look, _, _ = BOSSES[index]
    swing = math.sin(step * math.tau)
    bob = swing * 8
    y = 172 + bob
    low = darker(color, 0.35)
    if look == "wings":
        for side in (-1, 1):
            shape(s, lighter(color, 0.3), [(160 + side * 50, y - 20),
                  (160 + side * 154, y - 100 - swing * 30),
                  (160 + side * 128, y - 20), (160 + side * 146, y + 30),
                  (160 + side * 56, y + 36)])
    if look == "petals":
        for i in range(9):
            a = i * math.tau / 9 + step * 0.7
            disc(s, lighter(color, 0.2), 160 + math.cos(a) * 100,
                 y + math.sin(a) * 92, 40)
    if look == "gear":
        for i in range(10):
            a = i * math.tau / 10 + step * math.tau / 10
            disc(s, low, 160 + math.cos(a) * 108, y + math.sin(a) * 100, 24)
    if look == "bolts":
        for side in (-1, 1):
            shape(s, (255, 250, 180), [(160 + side * 80, y - 70),
                  (160 + side * 140, y - 120), (160 + side * 112, y - 56),
                  (160 + side * 150, y - 40), (160 + side * 84, y - 10)])
    if look == "flame":
        for i in range(7):
            x = 70 + i * 30
            peak = 70 + (i % 2) * 34 + math.sin(step * math.tau + i) * 16
            shape(s, (255, 196, 60), [(x - 24, y - 50), (x, y - 50 - peak),
                                      (x + 24, y - 50)])
    for side in (-1, 1):
        disc(s, low, 160 + side * 100, y + 34 + math.sin(
            step * math.tau + side) * 16, 30, 34)
        disc(s, low, 160 + side * 46, 276 - max(0, swing * side) * 14, 34, 22)
    disc(s, color, 160, y, 96, 92)
    disc(s, lighter(color, 0.3), 160, y + 40, 52, 34, False)
    if look == "horns":
        for side in (-1, 1):
            shape(s, (240, 228, 200), [(160 + side * 40, y - 72),
                  (160 + side * 130, y - 130), (160 + side * 84, y - 36)])
    elif look == "crystal":
        for x, h in ((100, 50), (132, 88), (172, 66), (210, 96)):
            shape(s, (232, 250, 255), [(x - 18, y - 70), (x, y - 70 - h),
                                       (x + 18, y - 70)])
    elif look == "hood":
        shape(s, (58, 44, 92), [(56, y + 40), (62, y - 60), (160, y - 132),
                                (258, y - 60), (264, y + 40), (226, y - 50),
                                (94, y - 50)])
    elif look == "crown":
        shape(s, (255, 226, 90), [(90, y - 70), (80, y - 146), (124, y - 108),
                                  (160, y - 162), (196, y - 108),
                                  (240, y - 146), (230, y - 70)])
        disc(s, (232, 70, 90), 160, y - 96, 16)
    if look == "eye":
        disc(s, WHITE, 160, y - 8, 58, 54, False)
        disc(s, (190, 40, 210), 160 + swing * 10, y - 6, 34, 36, False)
        disc(s, EDGE, 162 + swing * 12, y - 4, 13, 28, False)
        disc(s, WHITE, 146 + swing * 8, y - 24, 10, None, False)
    else:
        face(s, 162, y - 14, 34, 19, angry=True)
        pygame.draw.arc(s, EDGE, (124, y + 8, 74, 40), 3.35, 6.05, 9)
        for x in (142, 176):
            shape(s, WHITE, [(x - 8, y + 16), (x + 8, y + 16), (x, y + 34)])


def frames(key):
    """All animation frames of a hero, enemy ('e:blob') or boss ('b:0')."""
    if ("frames", key) not in CACHE:
        made = []
        for i in range(FRAMES):
            if key.startswith("b:"):
                s = pygame.Surface((320, 320), pygame.SRCALPHA)
                draw_boss_frame(s, int(key[2:]), i / FRAMES)
                size = 168
            else:
                s = pygame.Surface((192, 192), pygame.SRCALPHA)
                if key.startswith("e:"):
                    kind = key[2:]
                    draw_enemy_frame(s, kind, i / FRAMES, ENEMIES[kind][4])
                    size = int(ENEMIES[kind][3] * 3.5)
                else:
                    draw_hero_frame(s, key, i / FRAMES)
                    size = 76
            made.append(pygame.transform.smoothscale(outlined(s),
                                                     (size, size)))
        CACHE["frames", key] = made
    return CACHE["frames", key]


def weapon_image(hero):
    if ("weapon", hero) not in CACHE:
        s = pygame.Surface((192, 64), pygame.SRCALPHA)
        steel, wood = (226, 234, 248), (140, 96, 60)
        if hero == "Knight":
            shape(s, steel, [(56, 22), (158, 22), (180, 32), (158, 42),
                             (56, 42)])
            pygame.draw.rect(s, (255, 208, 96), (44, 10, 14, 44))
            pygame.draw.rect(s, wood, (16, 25, 30, 14))
        elif hero == "Rogue":
            shape(s, steel, [(66, 24), (136, 28), (156, 36), (66, 42)])
            pygame.draw.rect(s, wood, (36, 25, 30, 14))
        elif hero in ("Mage", "Necromancer"):
            pygame.draw.rect(s, wood, (20, 26, 122, 12), border_radius=6)
            orb_color = (255, 150, 60) if hero == "Mage" else (110, 255, 190)
            disc(s, orb_color, 154, 32, 24)
        elif hero == "Ranger":
            pygame.draw.arc(s, wood, (60, 2, 56, 60), -1.6, 1.6, 10)
            pygame.draw.line(s, WHITE, (88, 4), (88, 60), 3)
            pygame.draw.line(s, steel, (50, 32), (140, 32), 6)
        elif hero == "Paladin":
            pygame.draw.rect(s, wood, (20, 26, 112, 12))
            pygame.draw.rect(s, (246, 224, 140), (122, 6, 48, 52),
                             border_radius=9)
        else:
            pygame.draw.rect(s, wood, (16, 26, 140, 13))
            shape(s, steel, [(120, 26), (112, 2), (162, 6), (182, 32),
                             (162, 58), (112, 62), (120, 40)])
        CACHE["weapon", hero] = pygame.transform.smoothscale(outlined(s, 4),
                                                             (84, 28))
    return CACHE["weapon", hero]


def icon(key, color, size):
    """A round badge with a simple symbol, for skills and boons."""
    if ("icon", key, size) not in CACHE:
        s = pygame.Surface((128, 128), pygame.SRCALPHA)
        disc(s, darker(color, 0.25), 64, 64, 60, None, False)
        disc(s, color, 64, 60, 52)
        w = WHITE
        if key in ("whirl", "drain", "nova", "focus"):
            for i in range(3):
                a = i * math.tau / 3
                pygame.draw.arc(s, w, (28, 28, 72, 72), a, a + 1.5, 11)
            disc(s, w, 64, 64, 12, None, False)
        elif key in ("bulwark", "heart", "mend"):
            shape(s, w, [(34, 38), (64, 52), (94, 38), (100, 66), (64, 100),
                         (28, 66)])
        elif key in ("meteor", "smite", "burn", "rage", "power"):
            shape(s, w, [(64, 20), (84, 54), (100, 48), (90, 92), (64, 104),
                         (38, 92), (30, 56), (50, 62)])
        elif key in ("knives", "volley", "multi", "crit"):
            for dx in (-28, 0, 28):
                shape(s, w, [(64 + dx, 24), (76 + dx, 50), (52 + dx, 50)])
                pygame.draw.line(s, w, (64 + dx, 46), (64 + dx // 2, 100), 9)
        elif key in ("vanish", "swift", "dash", "leap"):
            for dx in (-22, 10):
                shape(s, w, [(40 + dx, 30), (84 + dx, 64), (40 + dx, 98),
                             (56 + dx, 64)])
        elif key in ("mines", "greed", "leech"):
            disc(s, w, 64, 68, 30)
            pygame.draw.line(s, w, (72, 44), (88, 24), 10)
        else:  # spirits, frost
            for i in range(6):
                a = i * math.tau / 6
                pygame.draw.line(s, w, (64, 64), (64 + math.cos(a) * 40,
                                                  64 + math.sin(a) * 40), 10)
        CACHE["icon", key, size] = pygame.transform.smoothscale(outlined(s, 3),
                                                                (size, size))
    return CACHE["icon", key, size]


def draw_sprite(surf, key, x, y, size, flash=False):
    """Used by popups: show a character standing still."""
    image = pygame.transform.smoothscale(frames(key)[0], (size, size))
    surf.blit(image, image.get_rect(center=(int(x), int(y))))


def blit_center(surf, image, x, y):
    surf.blit(image, image.get_rect(center=(int(x), int(y))))


def room_art(floor, spot, blocks, doors):
    """Paint the still parts of a room once."""
    _, _, ground, ground2, wall, accent, _, _ = BIOMES[floor - 1]
    rng = random.Random(floor * 1000 + spot[0] * 37 + spot[1])
    art = pygame.Surface((W, H))
    art.fill(darker(wall, 0.72))
    for row in range(ROWS):
        for col in range(COLS):
            rect = pygame.Rect(ROOM_X + col * TILE, ROOM_Y + row * TILE,
                               TILE, TILE)
            base = ground if (row + col) % 2 else ground2
            base = mix(base, rng.choice((WHITE, DARK)), rng.random() * 0.05)
            pygame.draw.rect(art, base, rect)
    for _ in range(150):  # tufts, cracks and pebbles
        x = rng.randrange(INNER.left, INNER.right)
        y = rng.randrange(INNER.top, INNER.bottom)
        if floor in (1, 5):
            for dx in (-5, 0, 5):
                pygame.draw.line(art, lighter(ground, 0.22), (x, y + 6),
                                 (x + dx, y - 3), 2)
        elif floor in (9, 10):
            pygame.draw.circle(art, lighter(accent, rng.random() * 0.5),
                               (x, y), rng.choice((1, 1, 2)))
        else:
            pygame.draw.line(art, darker(ground, 0.16), (x, y),
                             (x + rng.randint(-14, 14),
                              y + rng.randint(-9, 9)), 2)

    def block(rect, height=14):
        pygame.draw.rect(art, darker(wall, 0.45), rect.move(0, 7),
                         border_radius=8)
        pygame.draw.rect(art, darker(wall, 0.2), rect, border_radius=8)
        top = pygame.Rect(rect.x + 2, rect.y + 2, rect.w - 4,
                          rect.h - height)
        pygame.draw.rect(art, wall, top, border_radius=7)
        pygame.draw.line(art, lighter(wall, 0.35), (top.x + 7, top.y + 2),
                         (top.right - 7, top.y + 2), 3)

    for row in range(ROWS):
        for col in range(COLS):
            if row in (0, ROWS - 1) or col in (0, COLS - 1):
                block(pygame.Rect(ROOM_X + col * TILE, ROOM_Y + row * TILE,
                                  TILE, TILE))
    for rect in blocks:
        shade = pygame.Surface((rect.w + 16, rect.h + 16), pygame.SRCALPHA)
        pygame.draw.rect(shade, (0, 0, 0, 60), shade.get_rect(),
                         border_radius=16)
        art.blit(shade, (rect.x - 2, rect.y + 6))
        block(rect, 18)
    for side in doors:
        pygame.draw.rect(art, darker(ground, 0.35), DOORS[side])
    return art


DOORS = {
    "n": pygame.Rect(ROOM_X + COLS * TILE // 2 - TILE, ROOM_Y, TILE * 2, TILE),
    "s": pygame.Rect(ROOM_X + COLS * TILE // 2 - TILE,
                     ROOM_Y + (ROWS - 1) * TILE, TILE * 2, TILE),
    "w": pygame.Rect(ROOM_X, ROOM_Y + ROWS * TILE // 2 - TILE, TILE, TILE * 2),
    "e": pygame.Rect(ROOM_X + (COLS - 1) * TILE,
                     ROOM_Y + ROWS * TILE // 2 - TILE, TILE, TILE * 2),
}
SIDES = {"n": (0, -1), "s": (0, 1), "w": (-1, 0), "e": (1, 0)}


# ===========================================================================
# Things that move
# ===========================================================================

class Body:
    def __init__(self, x, y, radius):
        self.x, self.y, self.r = x, y, radius

    def near(self, x, y, reach):
        return (self.x - x) ** 2 + (self.y - y) ** 2 <= (reach + self.r) ** 2

    def move(self, dx, dy, blocks):
        """Move, sliding along walls and pillars."""
        r = self.r
        for axis, delta in (("x", dx), ("y", dy)):
            if not delta:
                continue
            old = getattr(self, axis)
            setattr(self, axis, old + delta)
            self.x = max(INNER.left + r, min(INNER.right - r, self.x))
            self.y = max(INNER.top + r, min(INNER.bottom - r, self.y))
            box_ = pygame.Rect(self.x - r * 0.8, self.y - r * 0.7,
                               r * 1.6, r * 1.4)
            if box_.collidelist(blocks) >= 0:
                setattr(self, axis, old)


class Shot(Body):
    def __init__(self, x, y, angle, speed, damage, color, friendly,
                 radius=8, pierce=False, homing=False, life=3.0):
        super().__init__(x, y, radius)
        self.vx, self.vy = math.cos(angle) * speed, math.sin(angle) * speed
        self.damage, self.color, self.friendly = damage, color, friendly
        self.pierce, self.homing, self.life = pierce, homing, life
        self.hit = set()


class Zone:
    """A marked circle that strikes after a short warning."""

    def __init__(self, x, y, radius, delay, damage, color, friendly,
                 stun=0.0, heal=0.0, sound="boom"):
        self.x, self.y, self.r = x, y, radius
        self.delay = self.total = delay
        self.damage, self.color, self.friendly = damage, color, friendly
        self.stun, self.heal, self.sound = stun, heal, sound


class Enemy(Body):
    def __init__(self, kind, x, y, floor, toughness):
        hp, speed, touch, radius, color = ENEMIES[kind]
        super().__init__(x, y, radius)
        self.kind, self.color, self.speed = kind, color, speed
        self.hp = self.max_hp = hp * (1 + 0.34 * (floor - 1)) * toughness
        self.touch = touch * (1 + 0.14 * (floor - 1))
        self.timer = random.uniform(0.6, 2.0)
        self.spawning = 0.8
        self.state, self.aim = "idle", 0.0
        self.flash = self.stun = self.burn = 0.0
        self.anim = random.random()
        self.key = "e:" + kind
        self.boss = False


class Boss(Body):
    def __init__(self, floor, toughness):
        name, title, color, _, hp, patterns = BOSSES[floor - 1]
        super().__init__(INNER.centerx, INNER.top + 130, 58)
        self.name, self.title, self.color = name, title, color
        self.hp = self.max_hp = hp * toughness
        self.patterns = patterns
        self.touch = 14 * (1 + 0.16 * (floor - 1))
        self.damage = 11 * (1 + 0.16 * (floor - 1))
        self.timer, self.turn = 1.6, 0
        self.state, self.aim, self.clock = "idle", 0.0, 0.0
        self.spawning = 2.2
        self.flash = self.stun = self.burn = 0.0
        self.anim = 0.0
        self.key = f"b:{floor - 1}"
        self.kind = "boss"
        self.boss = True

    @property
    def angry(self):
        return self.hp < self.max_hp * 0.5


# ===========================================================================
# The game screen
# ===========================================================================

class World(Scene):
    def __init__(self, app, slot, data):
        super().__init__(app)
        self.slot = slot
        self.run = data["run"]
        self.checkpoint = data["checkpoint"]
        self.hero = HEROES[self.run["hero"]]
        self.cool = [0.0, 0.0]
        self.attack_cool = self.dash_cool = self.dash_time = 0.0
        self.invulnerable = self.shield = self.hidden = self.rage = 0.0
        self.hurt_flash = self.swing = self.saved_flash = 0.0
        self.swing_side = 1
        self.anim, self.moving = 0.0, False
        self.vx = self.vy = self.dx = self.dy = 0.0
        self.aim = 0.0
        self.banner = ["", "", 0.0]
        self.slide = None
        self.drops = []
        self.load_floor()
        self.enter(self.here, None)
        if self.run.get("pending"):  # a reward was waiting when we quit
            self.after(0.6, self.show_boons)
        if self.run["boss_dead"] and self.run["floor"] >= FINAL_FLOOR:
            self.after(1.0, self.win)  # quit just after the last boss

    # ---- numbers that come from boons ------------------------------------

    def count(self, boon):
        return self.run["boons"].count(boon)

    @property
    def max_hp(self):
        return self.hero["hp"] + 30 * self.count("heart")

    @property
    def power(self):
        """Damage of one normal hit."""
        return (self.hero["damage"] * (1 + 0.14 * (self.run["floor"] - 1))
                * (1 + 0.2 * self.count("power")))

    # ---- floors and rooms ------------------------------------------------

    def load_floor(self):
        self.plan = floor_plan(self.run["seed"], self.run["floor"])
        room = self.run["room"]
        self.here = tuple(room) if room else (2, 2)
        if self.here not in self.plan:
            self.here = (2, 2)
        self.seen = {self.here} | {tuple(r) for r in self.run["cleared"]}

    def neighbours(self):
        x, y = self.here
        return {side: (x + dx, y + dy) for side, (dx, dy) in SIDES.items()
                if (x + dx, y + dy) in self.plan}

    def cleared(self, spot=None):
        spot = spot or self.here
        kind = self.plan[spot]
        if kind == "boss":
            return self.run["boss_dead"]
        return kind != "fight" or list(spot) in self.run["cleared"]

    def make_blocks(self):
        rng = random.Random(self.run["seed"] + self.run["floor"] * 101
                            + self.here[0] * 7 + self.here[1] * 13)
        if self.plan[self.here] != "fight":
            return []
        layouts = [
            [(5, 3, 2, 2), (17, 3, 2, 2), (5, 8, 2, 2), (17, 8, 2, 2)],
            [(8, 4, 1, 5), (15, 4, 1, 5)],
            [(10, 5, 4, 3)],
            [(4, 4, 4, 1), (16, 4, 4, 1), (4, 8, 4, 1), (16, 8, 4, 1)],
            [(6, 3, 1, 1), (17, 3, 1, 1), (9, 6, 1, 1), (14, 6, 1, 1),
             (6, 9, 1, 1), (17, 9, 1, 1)],
            [],
        ]
        return [pygame.Rect(ROOM_X + c * TILE, ROOM_Y + r * TILE,
                            w * TILE, h * TILE)
                for c, r, w, h in rng.choice(layouts)]

    def enter(self, spot, came_from):
        floor = self.run["floor"]
        for drop in self.drops:  # coins still flying are not lost
            if drop[4] == "gold":
                self.run["gold"] += drop[5]
        self.here = spot
        self.seen.add(spot)
        self.banner = ["", "", 0.0]
        self.run["room"] = list(spot)
        self.blocks = self.make_blocks()
        self.background = room_art(floor, spot, self.blocks,
                                   self.neighbours())
        where = {"n": (INNER.centerx, INNER.top + 40),
                 "s": (INNER.centerx, INNER.bottom - 40),
                 "w": (INNER.left + 40, INNER.centery),
                 "e": (INNER.right - 40, INNER.centery),
                 None: (INNER.centerx, INNER.centery + 120)}[came_from]
        self.player = Body(*where, 18)
        self.vx = self.vy = 0.0
        self.enemies, self.shots, self.zones = [], [], []
        self.drops, self.mines, self.spirits, self.lasers = [], [], [], []
        self.hazards = []
        self.field, self.field_goal = {}, None
        self.waves = 0
        self.boss = None
        self.invulnerable = 0.8
        kind = self.plan[spot]
        if kind == "fight" and not self.cleared():
            self.waves = 2 if floor > 2 else 1
            self.spawn_wave()
            self.make_hazards()
        elif kind == "boss" and not self.run["boss_dead"]:
            self.boss = Boss(floor, DIFFICULTY[self.run["difficulty"]][1])
            self.enemies.append(self.boss)
            self.make_hazards()
            self.banner = [self.boss.name.upper(), self.boss.title, 2.6]
            self.app.sounds.play("boom")
        elif kind == "start":
            name, *_, about = BIOMES[floor - 1]
            self.banner = [name, f"Floor {floor}.  {about}", 3.0]
        self.save()

    def free_spot(self, margin=60):
        for _ in range(80):
            x = random.randint(INNER.left + margin, INNER.right - margin)
            y = random.randint(INNER.top + margin, INNER.bottom - margin)
            if (math.dist((x, y), (self.player.x, self.player.y)) > 260
                    and pygame.Rect(x - 40, y - 40, 80, 80).collidelist(
                        self.blocks) < 0):
                return x, y
        return INNER.center

    def spawn_wave(self):
        self.waves -= 1
        floor = self.run["floor"]
        toughness = DIFFICULTY[self.run["difficulty"]][1]
        for _ in range(3 + min(4, floor // 2) + random.randint(0, 1)):
            kind = random.choice(FLOOR_ENEMIES[floor - 1])
            self.enemies.append(Enemy(kind, *self.free_spot(), floor,
                                      toughness))

    def make_hazards(self):
        hazard = BIOMES[self.run["floor"] - 1][1]
        if hazard in ("lava", "gas", "wells", "saws"):
            for i in range(4 if hazard != "wells" else 2):
                x, y = self.free_spot(90)
                self.hazards.append([x, y, random.random() * 5,
                                     random.choice((-1, 1))])
        self.hazard_clock = 2.0

    # ---- saving ----------------------------------------------------------

    def snapshot(self):
        return {"run": self.run, "checkpoint": self.checkpoint}

    def save(self):
        if self.run["hp"] <= 0:
            return
        if write_json(slot_path(self.slot), self.snapshot()):
            self.saved_flash = 1.6

    def new_floor(self):
        run = self.run
        run["floor"] += 1
        run.update(room=None, cleared=[], used=[], boss_dead=False,
                   seed=random.randrange(10 ** 9))
        run["hp"] = min(self.max_hp, run["hp"] + self.max_hp * 0.4)
        run["potions"] = max(run["potions"], 1)
        self.checkpoint = json.loads(json.dumps(run))
        self.load_floor()
        self.enter(self.here, None)
        self.app.fade = 1.0
        self.app.sounds.play("win")

    # ---- input -----------------------------------------------------------

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            code = event.scancode
            if event.key == pygame.K_ESCAPE:
                self.pause_menu()
            elif code in (pygame.KSCAN_SPACE, pygame.KSCAN_LSHIFT):
                self.dash()
            elif code in (pygame.KSCAN_Q, pygame.KSCAN_K):
                self.use_skill(0)
            elif code in (pygame.KSCAN_E, pygame.KSCAN_L):
                self.use_skill(1)
            elif code == pygame.KSCAN_R:
                self.drink()
            elif code == pygame.KSCAN_F:
                self.interact()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
            self.use_skill(0)
        return True

    def pause_menu(self):
        app = self.app
        self.save()
        app.push(Menu(app, "Paused  -  game saved", [
            ("Resume", None),
            ("Sound: " + ("on" if app.sounds.on else "off"),
             lambda: (app.toggle_sound(), self.pause_menu())),
            ("Full screen", pygame.display.toggle_fullscreen),
            ("Controls", lambda: app.push(help_popup(app))),
            ("Save and quit to title", lambda: app.go(Title(app))),
            ("Save and close game", app.quit),
        ]))

    def nearest(self, x, y, limit=10000):
        live = [e for e in self.enemies if e.spawning <= 0]
        best = min(live, key=lambda e: math.dist((x, y), (e.x, e.y)),
                   default=None)
        if best and math.dist((x, y), (best.x, best.y)) <= limit:
            return best
        return None

    def aim_point(self, reach=420):
        """Where a targeted skill lands: the mouse, or the nearest foe."""
        if self.app.mouse_aim:
            return self.app.mouse
        foe = self.nearest(self.player.x, self.player.y)
        if foe:
            return foe.x, foe.y
        return (self.player.x + math.cos(self.aim) * reach / 2,
                self.player.y + math.sin(self.aim) * reach / 2)

    # ---- the hero's actions ----------------------------------------------

    def dash(self):
        if self.dash_cool > 0 or self.dash_time > 0:
            return
        length = math.hypot(self.dx, self.dy)
        angle = math.atan2(self.dy, self.dx) if length else self.aim
        self.dash_dir = math.cos(angle), math.sin(angle)
        self.dash_time = 0.16
        self.invulnerable = max(self.invulnerable, 0.3)
        self.dash_cool = 0.9 * 0.75 ** self.count("dash")
        self.app.sounds.play("step")

    def attack(self):
        hero, p = self.hero, self.player
        haste = (1 + 0.15 * self.count("haste")) * (1.8 if self.rage > 0
                                                    else 1)
        self.attack_cool = hero["rate"] / haste
        extra = self.count("multi")
        if hero["shot"]:
            for i in range(1 + extra):
                offset = (i - extra / 2) * 0.16
                self.shots.append(Shot(
                    p.x, p.y - 6, self.aim + offset, hero["shot"], self.power,
                    hero["color"], True, 9,
                    homing=self.run["hero"] == "Necromancer"))
            return
        self.swing, self.swing_side = 0.18, -self.swing_side
        arc = math.radians(65 + 25 * extra)
        for foe in list(self.enemies):
            if foe.spawning > 0 or not foe.near(p.x, p.y, hero["reach"]):
                continue
            turn = math.atan2(foe.y - p.y, foe.x - p.x) - self.aim
            turn = (turn + math.pi) % math.tau - math.pi
            if abs(turn) <= arc or foe.near(p.x, p.y, 30):
                self.hit(foe, self.power, knock=14)
        self.shots = [s for s in self.shots  # a swing destroys bullets
                      if s.friendly or not s.near(p.x, p.y, hero["reach"])
                      or abs((math.atan2(s.y - p.y, s.x - p.x) - self.aim
                              + math.pi) % math.tau - math.pi) > arc]

    def use_skill(self, index):
        if self.cool[index] > 0 or self.run["hp"] <= 0:
            return
        key = self.hero["skills"][index]
        self.cool[index] = SKILLS[key][1] * 0.85 ** self.count("focus")
        p, power, color = self.player, self.power, self.hero["color"]
        fx = self.app.effects
        if key == "whirl":
            self.blast(p.x, p.y, 150, power * 2.6, color)
            self.swing = 0.3
        elif key == "bulwark":
            self.shield = 3.0
        elif key == "meteor":
            self.zones.append(Zone(*self.aim_point(), 120, 0.5, power * 5,
                                   ORANGE, True))
        elif key == "nova":
            self.blast(p.x, p.y, 200, power * 1.8, CYAN, stun=2.2)
        elif key in ("knives", "volley"):
            count = 9 if key == "knives" else 7
            for i in range(count):
                offset = (i - count // 2) * (0.17 if key == "knives"
                                             else 0.09)
                self.shots.append(Shot(p.x, p.y, self.aim + offset, 800,
                                       power * 1.5, color, True, 8,
                                       pierce=key == "volley"))
        elif key == "vanish":
            self.hidden = 3.0
        elif key == "mines":
            for i in range(4):
                a = i * math.tau / 4 + self.aim
                self.mines.append([p.x + math.cos(a) * 70,
                                   p.y + math.sin(a) * 70, 0.4])
        elif key == "smite":
            self.zones.append(Zone(*self.aim_point(), 105, 0.35, power * 4,
                                   GOLD, True, stun=1.0, heal=0.12))
        elif key == "mend":
            self.heal(self.max_hp * 0.33)
            fx.burst((p.x, p.y), GREEN, 50, 200, -120, 16)
        elif key == "spirits":
            self.spirits = [[p.x, p.y, 10.0, i * 0.2, i] for i in range(3)]
        elif key == "drain":
            hits = self.blast(p.x, p.y, 210, power * 2.2, (120, 255, 190))
            self.heal(self.max_hp * 0.06 * min(5, hits))
        elif key == "leap":
            tx, ty = self.aim_point(280)
            dx, dy = tx - p.x, ty - p.y
            length = math.hypot(dx, dy) or 1
            for _ in range(int(min(length, 320) // 10)):
                p.move(dx / length * 10, dy / length * 10, self.blocks)
            self.invulnerable = 0.5
            self.blast(p.x, p.y, 140, power * 3, color, stun=0.8)
        elif key == "rage":
            self.rage = 5.0
        self.app.sounds.play("fire")

    def blast(self, x, y, radius, damage, color, stun=0.0):
        """Damage everything in a circle. Returns how many were hit."""
        self.app.effects.burst((x, y), color, 70, radius * 2.6, 0, 20)
        self.zones.append(Zone(x, y, radius, 0.001, 0, color, True,
                               sound="hit"))
        hits = 0
        for foe in list(self.enemies):
            if foe.spawning <= 0 and foe.near(x, y, radius):
                self.hit(foe, damage, knock=26)
                foe.stun = max(foe.stun, stun * (0.35 if foe.boss else 1))
                hits += 1
        self.shots = [s for s in self.shots
                      if s.friendly or not s.near(x, y, radius)]
        return hits

    def hit(self, foe, damage, knock=0, show=True):
        if foe not in self.enemies:
            return
        crit = self.hidden > 0 or random.random() < 0.05 + 0.12 * self.count(
            "crit")
        damage *= 1.8 if crit else 1
        damage *= random.uniform(0.92, 1.08)
        foe.hp -= damage
        foe.flash = 0.1
        if show:
            self.app.effects.float_text(
                (foe.x + random.randint(-14, 14), foe.y - foe.r - 8),
                str(int(damage)), GOLD if crit else WHITE, 30 if crit else 22)
            self.app.effects.burst((foe.x, foe.y), foe.color, 6, 180, 0, 9)
            self.app.sounds.play("hit")
            if self.count("burn"):
                foe.burn = 2.5
            if self.count("frost") and random.random() < 0.12:
                foe.stun = max(foe.stun, 0.4 if foe.boss else 1.4)
        if knock and not foe.boss and foe.kind != "turret":
            angle = math.atan2(foe.y - self.player.y, foe.x - self.player.x)
            foe.move(math.cos(angle) * knock, math.sin(angle) * knock,
                     self.blocks)
        if foe.hp <= 0:
            self.kill(foe)

    def kill(self, foe):
        self.enemies.remove(foe)
        run = self.run
        run["kills"] += 1
        self.app.effects.burst((foe.x, foe.y), foe.color,
                               120 if foe.boss else 26, 420, 200, 18)
        if self.count("leech"):
            self.heal(3 * self.count("leech"))
        greed = 1 + 0.4 * self.count("greed")
        coins = 20 if foe.boss else random.randint(1, 3)
        for _ in range(coins):
            value = int((4 if foe.boss else 2) * greed)
            self.drops.append([foe.x, foe.y, random.uniform(-160, 160),
                               random.uniform(-160, 160), "gold", value])
        if not foe.boss and random.random() < 0.06:
            self.drops.append([foe.x, foe.y, 0, 0, "heart", 15])
        if foe.kind == "splitter":
            for side in (-1, 1):
                mini = Enemy("mini", foe.x + side * 24, foe.y,
                             run["floor"], DIFFICULTY[run["difficulty"]][1])
                mini.spawning = 0.25
                self.enemies.append(mini)
        if foe.boss:
            self.boss_down(foe)

    def boss_down(self, foe):
        run = self.run
        run["boss_dead"] = True
        self.boss = None
        for other in list(self.enemies):
            self.enemies.remove(other)
        self.shots, self.lasers, self.zones, self.hazards = [], [], [], []
        self.app.shake = 0.8
        self.app.sounds.play("win")
        self.banner = [f"{foe.name} has fallen", "The way up is open", 2.5]
        if run["floor"] >= FINAL_FLOOR:
            self.after(2.5, self.win)
        else:
            run["pending"] = "Boss Reward"
            self.after(1.6, self.show_boons)
        self.save()

    def offer_boon(self, title):
        """Remember the reward in the save, then show it."""
        self.run["pending"] = title
        self.save()
        self.show_boons()

    def show_boons(self):
        if self.run.get("pending"):
            self.app.push(Boons(self.app, self, self.run["pending"]))

    def heal(self, amount):
        amount = min(int(amount), self.max_hp - self.run["hp"])
        if amount > 0:
            self.run["hp"] += amount
            self.app.effects.float_text(
                (self.player.x, self.player.y - 40), f"+{amount}", GREEN, 24)

    def drink(self):
        if self.run["potions"] and self.run["hp"] < self.max_hp:
            self.run["potions"] -= 1
            self.heal(self.max_hp * 0.4)
            self.app.sounds.play("heal")

    def damage_player(self, amount):
        if (self.invulnerable > 0 or self.shield > 0 or self.hidden > 0
                or self.run["hp"] <= 0):
            return
        amount = max(1, int(amount * DIFFICULTY[self.run["difficulty"]][0]))
        self.run["hp"] -= amount
        self.invulnerable = 0.65
        self.hurt_flash = 0.35
        self.app.shake = 0.22
        self.app.sounds.play("hurt")
        self.app.effects.float_text((self.player.x, self.player.y - 40),
                                    f"-{amount}", RED, 30)
        if self.run["hp"] <= 0:
            self.run["hp"] = 0
            self.app.effects.burst((self.player.x, self.player.y),
                                   self.hero["color"], 90, 380, 300, 18)
            self.after(1.2, self.die)

    def die(self):
        self.app.go(Ending(self.app, False, self.run, self.slot,
                           self.checkpoint))

    def win(self):
        self.app.go(Ending(self.app, True, self.run, self.slot,
                           self.checkpoint))

    # ---- special rooms ---------------------------------------------------

    def pedestals(self):
        floor = self.run["floor"]
        rng = random.Random(self.run["seed"] + 5)
        boons = rng.sample(list(BOONS), 2)
        goods = [("potion", 35 + floor * 5), (boons[0], 70 + floor * 14),
                 (boons[1], 70 + floor * 14)]
        return [(INNER.centerx - 220 + i * 220, INNER.centery, key, price, i)
                for i, (key, price) in enumerate(goods)
                if f"shop{i}" not in self.run["used"]]

    def near_thing(self):
        """What the F key would use right now, if anything."""
        if self.run.get("pending"):
            return None
        p, kind = self.player, self.plan[self.here]
        middle = (INNER.centerx, INNER.centery)
        if kind == "boss" and self.run["boss_dead"]:
            if self.run["floor"] < FINAL_FLOOR and p.near(*middle, 40):
                return ("portal", "Climb to the next floor")
        elif kind == "treasure" and "chest" not in self.run["used"]:
            if p.near(*middle, 60):
                return ("chest", "Open the chest")
        elif kind == "shrine" and "shrine" not in self.run["used"]:
            if p.near(*middle, 70):
                return ("shrine", "Pray: restore health and a potion")
        elif kind == "shop":
            for x, y, key, price, i in self.pedestals():
                if p.near(x, y, 50):
                    name = "Potion" if key == "potion" else BOONS[key][0]
                    about = ("heals 40%" if key == "potion"
                             else BOONS[key][1])
                    return (("buy", key, price, i),
                            f"Buy {name} ({about}) for {price} gold")
        return None

    def interact(self):
        found = self.near_thing()
        if not found:
            return
        what, run = found[0], self.run
        if what == "portal":
            self.new_floor()
            return
        if what == "chest":
            run["used"].append("chest")
            self.offer_boon("Treasure")
        elif what == "shrine":
            run["used"].append("shrine")
            self.heal(self.max_hp * 0.6)
            run["potions"] += 1
            self.app.sounds.play("heal")
        else:
            _, key, price, i = what
            if run["gold"] < price:
                self.app.effects.float_text(
                    (self.player.x, self.player.y - 50), "Not enough gold",
                    RED, 22)
                return
            run["gold"] -= price
            run["used"].append(f"shop{i}")
            if key == "potion":
                run["potions"] += 1
            else:
                self.take_boon(key)
            self.app.sounds.play("coin")
        self.save()

    def take_boon(self, key):
        self.run["boons"].append(key)
        self.run.pop("pending", None)
        if key == "heart":
            self.run["hp"] = min(self.max_hp, self.run["hp"] + 40)
        self.save()

    # ---- every frame -----------------------------------------------------

    def update(self, dt):
        super().update(dt)
        run = self.run
        if self.slide:
            self.slide[2] += dt / 0.3
            if self.slide[2] >= 1:
                self.slide = None
            return
        self.banner[2] -= dt
        self.saved_flash -= dt
        for name in ("attack_cool", "dash_cool", "invulnerable", "shield",
                     "hidden", "rage", "hurt_flash", "swing"):
            setattr(self, name, max(0.0, getattr(self, name) - dt))
        self.cool = [max(0.0, c - dt) for c in self.cool]
        if run["hp"] <= 0:
            return
        run["time"] += dt
        self.update_player(dt)
        if self.boss and self.boss.spawning > 0:
            self.boss.spawning -= dt
        self.update_enemies(dt)
        self.update_shots(dt)
        self.update_zones(dt)
        self.update_things(dt)
        if self.plan[self.here] == "fight" and not self.cleared():
            if not self.enemies:
                if self.waves:
                    self.spawn_wave()
                else:
                    self.room_clear()
        if self.cleared():
            self.check_doors()

    def room_clear(self):
        self.run["cleared"].append(list(self.here))
        self.hazards = []
        self.shots = [s for s in self.shots if s.friendly]
        self.banner = ["Room Clear", "", 1.2]
        self.app.sounds.play("coin")
        self.save()

    def check_doors(self):
        p = self.player
        reach = 26
        edges = {"n": p.y - p.r <= INNER.top + 2 and abs(
                     p.x - INNER.centerx) < TILE - reach / 2 and self.dy < 0,
                 "s": p.y + p.r >= INNER.bottom - 2 and abs(
                     p.x - INNER.centerx) < TILE - reach / 2 and self.dy > 0,
                 "w": p.x - p.r <= INNER.left + 2 and abs(
                     p.y - INNER.centery) < TILE - reach / 2 and self.dx < 0,
                 "e": p.x + p.r >= INNER.right - 2 and abs(
                     p.y - INNER.centery) < TILE - reach / 2 and self.dx > 0}
        for side, spot in self.neighbours().items():
            if edges[side] and not self.timers:
                old = pygame.Surface((W, H))
                self.draw_room(old)
                back = {"n": "s", "s": "n", "w": "e", "e": "w"}[side]
                self.enter(spot, back)
                self.slide = [old, SIDES[side], 0.0]
                return

    def update_player(self, dt):
        app, p = self.app, self.player
        held = app.held
        self.dx = (bool(held & {pygame.KSCAN_D, pygame.KSCAN_RIGHT})
                   - bool(held & {pygame.KSCAN_A, pygame.KSCAN_LEFT}))
        self.dy = (bool(held & {pygame.KSCAN_S, pygame.KSCAN_DOWN})
                   - bool(held & {pygame.KSCAN_W, pygame.KSCAN_UP}))
        self.moving = bool(self.dx or self.dy)
        length = math.hypot(self.dx, self.dy) or 1
        speed = self.hero["speed"] * (1 + 0.09 * self.count("swift"))
        if self.hidden > 0:
            speed *= 1.35
        wanted = self.dx / length * speed, self.dy / length * speed
        hazard = BIOMES[self.run["floor"] - 1][1]
        grip = 3.2 if hazard == "ice" and not self.cleared() else 18
        self.vx += (wanted[0] - self.vx) * min(1, grip * dt)
        self.vy += (wanted[1] - self.vy) * min(1, grip * dt)
        if self.dash_time > 0:
            self.dash_time -= dt
            p.move(self.dash_dir[0] * 900 * dt, self.dash_dir[1] * 900 * dt,
                   self.blocks)
            self.app.effects.burst((p.x, p.y + 6), self.hero["color"], 2, 30,
                                   0, 14)
        else:
            p.move(self.vx * dt, self.vy * dt, self.blocks)
        self.anim = (self.anim + dt * (2.4 if self.moving else 0.0)) % 1
        firing = 1 in app.mouse_held or pygame.KSCAN_J in held
        if app.mouse_aim:
            self.aim = math.atan2(app.mouse[1] - p.y, app.mouse[0] - p.x)
        else:
            foe = self.nearest(p.x, p.y)
            if foe:
                self.aim = math.atan2(foe.y - p.y, foe.x - p.x)
            elif self.moving:
                self.aim = math.atan2(self.dy, self.dx)
        if firing and self.attack_cool <= 0:
            self.attack()

    def cell_of(self, x, y):
        return (min(COLS - 3, max(0, int((x - INNER.left) // TILE))),
                min(ROWS - 3, max(0, int((y - INNER.top) // TILE))))

    def route(self, e, ux, uy):
        """Which way an enemy should walk to get round the pillars."""
        p = self.player
        if not any(b.inflate(e.r, e.r).clipline((e.x, e.y), (p.x, p.y))
                   for b in self.blocks):
            return ux, uy
        goal = self.cell_of(p.x, p.y)
        if goal != self.field_goal:
            self.field_goal, self.field = goal, {goal: 0}
            solid = {(c, r) for c in range(COLS - 2) for r in range(ROWS - 2)
                     if any(b.collidepoint(INNER.left + c * TILE + TILE // 2,
                                           INNER.top + r * TILE + TILE // 2)
                            for b in self.blocks)}
            queue = deque([goal])
            while queue:
                c, r = queue.popleft()
                for n in ((c + 1, r), (c - 1, r), (c, r + 1), (c, r - 1)):
                    if (0 <= n[0] < COLS - 2 and 0 <= n[1] < ROWS - 2
                            and n not in self.field and n not in solid):
                        self.field[n] = self.field[(c, r)] + 1
                        queue.append(n)
        c, r = self.cell_of(e.x, e.y)
        step = min(((c + 1, r), (c - 1, r), (c, r + 1), (c, r - 1), (c, r)),
                   key=lambda n: self.field.get(n, 9999))
        dx = INNER.left + step[0] * TILE + TILE / 2 - e.x
        dy = INNER.top + step[1] * TILE + TILE / 2 - e.y
        length = math.hypot(dx, dy) or 1
        return dx / length, dy / length

    def update_enemies(self, dt):
        p = self.player
        for e in list(self.enemies):
            if e not in self.enemies:  # a falling boss clears the room
                continue
            e.flash = max(0.0, e.flash - dt)
            if not e.boss and e.spawning > 0:
                e.spawning -= dt
                continue
            if e.spawning > 0:
                continue
            e.anim = (e.anim + dt * 1.5) % 1
            if e.burn > 0:
                e.burn -= dt
                e.hp -= self.power * 0.45 * self.count("burn") * dt
                if random.random() < dt * 12:
                    self.app.effects.burst((e.x, e.y), ORANGE, 1, 60, -200, 9)
                if e.hp <= 0:
                    self.kill(e)
                    continue
            if e.stun > 0:
                e.stun -= dt
                continue
            if e.boss:
                self.boss_brain(e, dt)
            else:
                self.enemy_brain(e, dt)
            if e in self.enemies and e.near(p.x, p.y, p.r - 6):
                self.damage_player(e.touch)

    def enemy_brain(self, e, dt):
        p = self.player
        dx, dy = p.x - e.x, p.y - e.y
        dist = math.hypot(dx, dy) or 1
        ux, uy = dx / dist, dy / dist
        hidden_by_pillar = False
        if self.blocks:
            direct = ux, uy
            ux, uy = self.route(e, ux, uy)
            hidden_by_pillar = (ux, uy) != direct
        angle = math.atan2(dy, dx)
        if self.hidden > 0:
            ux, uy = math.cos(e.anim * math.tau), math.sin(e.anim * math.tau)
        e.timer -= dt
        step = e.speed * dt
        shot_damage = e.touch * 0.9
        if e.kind in ("blob", "splitter", "mini", "brute"):
            e.move(ux * step, uy * step, self.blocks)
            if e.kind == "brute" and e.timer <= 0 and dist < 190:
                e.timer = 2.8
                self.zones.append(Zone(e.x, e.y, 130, 0.75, e.touch, RED,
                                       False))
        elif e.kind == "spitter":
            away = -1 if dist < 220 else 1 if dist > 340 else 0
            strafe = 0.5
            if hidden_by_pillar:  # come out to get a clear shot
                away, strafe = 1, 0.0
            e.move(ux * step * away - uy * step * strafe,
                   uy * step * away + ux * step * strafe, self.blocks)
            if e.timer <= 0 and self.hidden <= 0:
                e.timer = 2.1
                self.shots.append(Shot(e.x, e.y, angle, 270, shot_damage,
                                       e.color, False, 9))
        elif e.kind == "charger":
            if e.state == "idle":
                e.move(ux * step, uy * step, self.blocks)
                if e.timer <= 0:
                    e.state, e.timer, e.aim = "wind", 0.65, angle
            elif e.state == "wind":
                if e.timer <= 0:
                    e.state, e.timer = "rush", 0.6
            else:
                e.move(math.cos(e.aim) * 600 * dt, math.sin(e.aim) * 600 * dt,
                       self.blocks)
                if e.timer <= 0:
                    e.state, e.timer = "idle", random.uniform(1.4, 2.4)
        elif e.kind == "bomber":
            if e.state == "idle":
                e.move(ux * step, uy * step, self.blocks)
                if dist < 80:
                    e.state, e.timer = "fuse", 0.7
                    self.zones.append(Zone(e.x, e.y, 110, 0.7, e.touch,
                                           ORANGE, False))
            elif e.timer <= 0:
                self.enemies.remove(e)
                self.app.effects.burst((e.x, e.y), ORANGE, 50, 360, 0, 20)
        elif e.kind == "turret":
            if e.timer <= 0:
                e.timer = 2.6
                e.aim += 0.4
                for i in range(6):
                    self.shots.append(Shot(e.x, e.y, e.aim + i * math.tau / 6,
                                           210, shot_damage, e.color, False,
                                           8))
        else:  # wisp: fast and weaving
            wave = math.sin(e.anim * math.tau) * 1.4
            e.move((ux - uy * wave) * step, (uy + ux * wave) * step,
                   self.blocks)

    def volley(self, x, y, start, count, spread, speed, color, damage,
               radius=10):
        for i in range(count):
            angle = start + (i - (count - 1) / 2) * spread
            self.shots.append(Shot(x, y, angle, speed, damage, color, False,
                                   radius, life=6))

    def boss_brain(self, b, dt):
        p = self.player
        angle = math.atan2(p.y - b.y, p.x - b.x)
        hurry = 1.35 if b.angry else 1.0
        b.timer -= dt * hurry
        if b.state == "idle":
            b.move(math.cos(angle) * 62 * dt, math.sin(angle) * 62 * dt, [])
            if b.timer <= 0:
                b.state = b.patterns[b.turn % len(b.patterns)]
                b.turn += 1
                b.clock, b.aim = 0.0, angle
                if b.state == "charge":
                    b.timer = 0.8
                else:
                    self.boss_start(b, angle)
            return
        b.clock -= dt
        if b.state == "spiral":
            if b.clock <= 0:
                b.clock = 0.11 / hurry
                b.aim += 0.33
                arms = 3 if b.angry else 2
                for i in range(arms):
                    self.volley(b.x, b.y, b.aim + i * math.tau / arms, 1, 0,
                                235, b.color, b.damage)
        elif b.state == "burst":
            if b.clock <= 0:
                b.clock = 0.42
                self.volley(b.x, b.y, angle, 7 if b.angry else 5, 0.17, 340,
                            b.color, b.damage)
        elif b.state == "charge":
            if b.timer > 0.0:
                return  # winding up, direction already fixed
            b.move(math.cos(b.aim) * 640 * dt, math.sin(b.aim) * 640 * dt, [])
            if (b.x - b.r <= INNER.left + 1 or b.x + b.r >= INNER.right - 1
                    or b.y - b.r <= INNER.top + 1
                    or b.y + b.r >= INNER.bottom - 1 or b.timer < -0.9):
                self.app.shake = 0.4
                self.volley(b.x, b.y, 0, 14, math.tau / 14, 210, b.color,
                            b.damage)
                b.state, b.timer = "idle", 1.3
            return
        if b.timer <= 0:
            b.state, b.timer = "idle", 1.2

    def boss_start(self, b, angle):
        """Attacks that happen at once, and how long the boss then waits."""
        p, hurry = self.player, b.angry
        b.timer = 2.0
        if b.state == "ring":
            count = 24 if hurry else 18
            for wave, speed in enumerate((250, 180)):
                self.volley(b.x, b.y, wave * math.pi / count, count,
                            math.tau / count, speed, b.color, b.damage)
            b.timer = 1.2
        elif b.state == "rain":
            for i in range(9 if hurry else 6):
                x = p.x if i == 0 else random.randint(INNER.left + 60,
                                                      INNER.right - 60)
                y = p.y if i == 0 else random.randint(INNER.top + 60,
                                                      INNER.bottom - 60)
                self.zones.append(Zone(x, y, 78, 0.9 + i * 0.1,
                                       b.damage * 1.5, b.color, False))
        elif b.state == "summon":
            floor = self.run["floor"]
            if len(self.enemies) < 6:
                for _ in range(3 if hurry else 2):
                    self.enemies.append(Enemy(
                        random.choice(FLOOR_ENEMIES[floor - 1]),
                        *self.free_spot(), floor, 0.7))
            b.timer = 1.0
        elif b.state == "blink":
            self.app.effects.burst((b.x, b.y), b.color, 60, 300, 0, 20)
            b.x, b.y = self.free_spot(110)
            self.app.effects.burst((b.x, b.y), b.color, 60, 300, 0, 20)
            self.volley(b.x, b.y, math.atan2(p.y - b.y, p.x - b.x), 9, 0.2,
                        290, b.color, b.damage)
            b.timer = 0.9
        elif b.state == "wall":
            # a curtain of bullets with a gap to slip through
            left = random.random() < 0.5
            gap = random.randint(2, 8)
            for i in range(12):
                if abs(i - gap) <= 1:
                    continue
                y = INNER.top + 22 + i * (INNER.h - 44) / 11
                self.shots.append(Shot(
                    INNER.left + 10 if left else INNER.right - 10, y,
                    0 if left else math.pi, 260, b.damage, b.color, False, 12,
                    life=6))
            b.timer = 2.2
        elif b.state == "laser":
            count = 4 if hurry else 2
            turn = random.choice((-1, 1)) * (0.55 if hurry else 0.45)
            self.lasers = [[b, angle + 0.6 + i * math.tau / count, turn,
                            1.0, 2.4] for i in range(count)]
            b.timer = 3.4

    def update_shots(self, dt):
        p = self.player
        keep = []
        for s in self.shots:
            if s.homing:
                foe = self.nearest(s.x, s.y, 320)
                if foe:
                    want = math.atan2(foe.y - s.y, foe.x - s.x)
                    now = math.atan2(s.vy, s.vx)
                    turn = (want - now + math.pi) % math.tau - math.pi
                    now += max(-5 * dt, min(5 * dt, turn))
                    speed = math.hypot(s.vx, s.vy)
                    s.vx, s.vy = (math.cos(now) * speed,
                                  math.sin(now) * speed)
            s.x += s.vx * dt
            s.y += s.vy * dt
            s.life -= dt
            if (s.life <= 0 or not INNER.inflate(20, 20).collidepoint(s.x, s.y)
                    or any(b.collidepoint(s.x, s.y) for b in self.blocks)):
                continue
            alive = True
            if s.friendly:
                for foe in list(self.enemies):
                    if (foe.spawning <= 0 and foe not in s.hit
                            and foe.near(s.x, s.y, s.r)):
                        s.hit.add(foe)
                        self.hit(foe, s.damage, knock=8)
                        if not s.pierce:
                            alive = False
                            break
            elif p.near(s.x, s.y, s.r - 5):
                if self.invulnerable <= 0:
                    self.damage_player(s.damage)
                    alive = False
            if alive:
                keep.append(s)
        # a boss that just died has already emptied the list
        if not (self.run["boss_dead"] and self.plan[self.here] == "boss"):
            self.shots = keep
        else:
            self.shots = []

    def update_zones(self, dt):
        p = self.player
        for z in list(self.zones):
            z.delay -= dt
            if z.delay > 0 or z not in self.zones:
                continue
            self.zones.remove(z)
            if z.total < 0.01:
                continue
            self.app.effects.burst((z.x, z.y), z.color, 34, z.r * 2.4, 0, 18)
            self.app.sounds.play(z.sound)
            self.app.shake = max(self.app.shake, 0.15)
            if z.friendly:
                for foe in list(self.enemies):
                    if foe.spawning <= 0 and foe.near(z.x, z.y, z.r):
                        self.hit(foe, z.damage, knock=20)
                        foe.stun = max(foe.stun, z.stun * (
                            0.3 if foe.boss else 1))
                if z.heal:
                    self.heal(self.max_hp * z.heal)
            elif p.near(z.x, z.y, z.r - 8):
                self.damage_player(z.damage)
        for laser in list(self.lasers):
            boss, angle, turn, warm, live = laser
            if boss not in self.enemies:
                self.lasers = []
                break
            if warm > 0:
                laser[3] -= dt
                continue
            laser[1] += turn * dt
            laser[4] -= dt
            dx, dy = p.x - boss.x, p.y - boss.y
            along = dx * math.cos(angle) + dy * math.sin(angle)
            off = abs(dy * math.cos(angle) - dx * math.sin(angle))
            if along > 0 and off < 14 + p.r * 0.6:
                self.damage_player(boss.damage * 1.3)
            if laser[4] <= 0:
                self.lasers.remove(laser)

    def update_things(self, dt):
        """Coins, traps, ghosts and the hazards of each floor."""
        p, run = self.player, self.run
        for d in list(self.drops):
            x, y, vx, vy, kind, value = d
            dist = math.dist((x, y), (p.x, p.y))
            if dist < 170 or self.cleared():
                vx += (p.x - x) / (dist or 1) * 1800 * dt
                vy += (p.y - y) / (dist or 1) * 1800 * dt
            d[0], d[1] = x + vx * dt, y + vy * dt
            d[2], d[3] = vx * (1 - 3 * dt), vy * (1 - 3 * dt)
            if p.near(d[0], d[1], 10):
                self.drops.remove(d)
                if kind == "gold":
                    run["gold"] += value
                    self.app.sounds.play("coin")
                else:
                    self.heal(value)
        for mine in list(self.mines):
            mine[2] -= dt
            if mine[2] <= 0 and any(e.spawning <= 0
                                    and e.near(mine[0], mine[1], 30)
                                    for e in self.enemies):
                self.mines.remove(mine)
                self.blast(mine[0], mine[1], 100, self.power * 3, ORANGE)
        for ghost in list(self.spirits):
            x, y, life, cool, i = ghost
            foe = self.nearest(x, y)
            if foe:
                tx, ty = foe.x, foe.y
            else:
                a = run["time"] * 2 + i * math.tau / 3
                tx, ty = p.x + math.cos(a) * 60, p.y + math.sin(a) * 60
            ghost[0] += (tx - x) * min(1, 3.5 * dt)
            ghost[1] += (ty - y) * min(1, 3.5 * dt)
            ghost[2], ghost[3] = life - dt, cool - dt
            if foe and ghost[3] <= 0 and foe.near(ghost[0], ghost[1], 20):
                ghost[3] = 0.6
                self.hit(foe, self.power * 0.8)
            if ghost[2] <= 0:
                self.spirits.remove(ghost)
        self.update_hazards(dt)

    def update_hazards(self, dt):
        hazard = BIOMES[self.run["floor"] - 1][1]
        if self.cleared() or not hazard:
            return
        p, damage = self.player, 8 * (1 + 0.12 * (self.run["floor"] - 1))
        self.hazard_clock -= dt
        for h in self.hazards:
            h[2] += dt
            x, y = h[0], h[1]
            if hazard == "lava" and p.near(x, y, 34) and self.dash_time <= 0:
                self.damage_player(damage)
            elif hazard == "saws":
                h[0] += h[3] * 130 * dt
                if not INNER.left + 40 < h[0] < INNER.right - 40:
                    h[3] *= -1
                    h[0] = max(INNER.left + 40, min(INNER.right - 40, h[0]))
                if p.near(h[0], y, 24):
                    self.damage_player(damage * 1.3)
            elif hazard == "gas" and h[2] % 4 > 2.4 and p.near(x, y, 70):
                self.damage_player(damage * 0.8)
            elif hazard == "wells":
                dist = math.dist((x, y), (p.x, p.y)) or 1
                if dist < 240:
                    p.move((x - p.x) / dist * 85 * dt,
                           (y - p.y) / dist * 85 * dt, self.blocks)
                if dist < 30:
                    self.damage_player(damage)
        if hazard == "wind":
            gust = math.sin(self.run["time"] * 0.7)
            p.move(gust * 90 * dt, 0, self.blocks)
        elif hazard in ("storm", "stars") and self.hazard_clock <= 0:
            self.hazard_clock = 1.9
            color = (255, 244, 120) if hazard == "storm" else (255, 200, 110)
            x, y = p.x, p.y
            if hazard == "stars":
                x += random.randint(-200, 200)
                y += random.randint(-140, 140)
            self.zones.append(Zone(x, y, 62, 0.95, damage * 1.6, color,
                                   False, sound="hit"))

    # ---- drawing ---------------------------------------------------------

    def draw(self, surf):
        if self.slide:
            old, (dx, dy), t = self.slide
            t = t * t * (3 - 2 * t)
            new = pygame.Surface((W, H))
            self.draw_room(new)
            surf.blit(old, (-dx * W * t, -dy * H * t))
            surf.blit(new, (dx * W * (1 - t), dy * H * (1 - t)))
        else:
            self.draw_room(surf)
        self.draw_hud(surf)

    def draw_room(self, surf):
        floor, now = self.run["floor"], self.age
        _, hazard, ground, _, wall, accent, drift, _ = BIOMES[floor - 1]
        surf.blit(self.background, (0, 0))
        self.draw_doors(surf, wall, accent)
        self.draw_hazards(surf, hazard, ground)
        self.draw_features(surf, accent)
        for z in self.zones:
            if z.total < 0.01:
                continue
            ratio = 1 - max(0, z.delay) / z.total
            mark = pygame.Surface((z.r * 2, z.r * 2), pygame.SRCALPHA)
            pygame.draw.circle(mark, (*z.color, 50), (z.r, z.r), z.r)
            pygame.draw.circle(mark, (*z.color, 110), (z.r, z.r),
                               max(2, int(z.r * ratio)))
            pygame.draw.circle(mark, (*lighter(z.color, 0.4), 230),
                               (z.r, z.r), z.r, 3)
            surf.blit(mark, (z.x - z.r, z.y - z.r))
        for x, y, arm in self.mines:
            pygame.draw.circle(surf, EDGE, (x, y), 13)
            pygame.draw.circle(surf, ORANGE if arm <= 0 and now % 0.5 < 0.25
                               else (120, 80, 60), (x, y), 9)
        for x, y, _, _, kind, _ in self.drops:
            if kind == "gold":
                width = abs(math.sin(now * 7 + x * 0.05)) * 7 + 2
                pygame.draw.ellipse(surf, EDGE, (x - width - 2, y - 11,
                                                 width * 2 + 4, 22))
                pygame.draw.ellipse(surf, GOLD, (x - width, y - 9,
                                                 width * 2, 18))
            else:
                blit_center(surf, icon("heart", (240, 90, 130), 30), x, y)
        self.draw_bodies(surf)
        for s in self.shots:
            add_glow(surf, (int(s.x), int(s.y)), s.r * 3, darker(s.color, 0.3))
            if s.friendly:
                tail = (s.x - s.vx * 0.03, s.y - s.vy * 0.03)
                pygame.draw.line(surf, s.color, tail, (s.x, s.y), s.r)
                pygame.draw.circle(surf, lighter(s.color, 0.6), (s.x, s.y),
                                   s.r * 0.7)
            else:
                pygame.draw.circle(surf, EDGE, (s.x, s.y), s.r + 3)
                pygame.draw.circle(surf, (255, 70, 90), (s.x, s.y), s.r)
                pygame.draw.circle(surf, WHITE, (s.x, s.y), s.r * 0.5)
        self.draw_lasers(surf)
        self.draw_drift(surf, drift, accent)
        if hazard == "dark" and not self.cleared():
            layer = CACHE.setdefault("night", pygame.Surface((W, H)))
            layer.fill((34, 28, 54))
            add_glow(layer, (int(self.player.x), int(self.player.y)), 330,
                     (245, 230, 215))
            for s in self.shots:
                add_glow(layer, (int(s.x), int(s.y)), 56, (170, 130, 150))
            for e in self.enemies:
                add_glow(layer, (int(e.x), int(e.y)), int(e.r * 2),
                         (120, 100, 130))
            surf.blit(layer, (0, 0), special_flags=pygame.BLEND_RGB_MULT)

    def draw_doors(self, surf, wall, accent):
        shut = not self.cleared()
        for side, spot in self.neighbours().items():
            rect = DOORS[side]
            if shut:
                pygame.draw.rect(surf, darker(wall, 0.6), rect)
                flat = side in "ns"
                for i in range(5):
                    if flat:
                        x = rect.x + 10 + i * 19
                        pygame.draw.line(surf, (190, 190, 205), (x, rect.y),
                                         (x, rect.bottom), 7)
                    else:
                        y = rect.y + 10 + i * 19
                        pygame.draw.line(surf, (190, 190, 205), (rect.x, y),
                                         (rect.right, y), 7)
            else:
                kind = self.plan[spot]
                color = {"boss": RED, "shop": GOLD, "treasure": GOLD,
                         "shrine": CYAN}.get(kind, accent)
                add_glow(surf, rect.center,
                         60 + int(math.sin(self.age * 4) * 6),
                         darker(color, 0.45))
                pygame.draw.rect(surf, color, rect, 3, border_radius=8)

    def draw_hazards(self, surf, hazard, ground):
        if self.cleared():
            return
        now = self.age
        for x, y, t, direction in self.hazards:
            if hazard == "lava":
                for radius, color in ((46, (90, 34, 28)), (38, (236, 90, 30)),
                                      (24, (255, 170, 50))):
                    wob = math.sin(now * 3 + x + radius) * 3
                    pygame.draw.ellipse(surf, color,
                                        (x - radius - wob, y - radius * 0.75,
                                         (radius + wob) * 2, radius * 1.5))
                pygame.draw.circle(surf, (255, 230, 120),
                                   (x + math.sin(now * 2 + y) * 14,
                                    y + math.cos(now * 3) * 8),
                                   3 + abs(math.sin(now * 4 + x)) * 4)
            elif hazard == "saws":
                pygame.draw.line(surf, darker(ground, 0.3), (INNER.left, y),
                                 (INNER.right, y), 5)
                points = []
                for i in range(24):
                    a = i * math.tau / 24 + now * 14 * direction
                    radius = 32 if i % 2 else 23
                    points.append((x + math.cos(a) * radius,
                                   y + math.sin(a) * radius))
                pygame.draw.polygon(surf, (214, 220, 232), points)
                pygame.draw.polygon(surf, EDGE, points, 3)
                pygame.draw.circle(surf, (120, 100, 90), (x, y), 8)
            elif hazard == "gas":
                pygame.draw.circle(surf, (70, 80, 60), (x, y), 22)
                pygame.draw.circle(surf, EDGE, (x, y), 12)
                if t % 4 > 1.7:
                    live = t % 4 > 2.4
                    cloud = pygame.Surface((160, 160), pygame.SRCALPHA)
                    for i in range(7):
                        a = i + now * 1.5
                        pygame.draw.circle(
                            cloud, (150, 220, 50, 110 if live else 40),
                            (80 + math.cos(a) * 36, 80 + math.sin(a) * 36),
                            30 if live else 18)
                    surf.blit(cloud, (x - 80, y - 80))
            elif hazard == "wells":
                for i in range(5):
                    radius = 70 - ((now * 40 + i * 14) % 70)
                    pygame.draw.circle(surf, (210, 90, 220), (x, y),
                                       radius + 6, 2)
                pygame.draw.circle(surf, (20, 4, 30), (x, y), 24)

    def draw_features(self, surf, accent):
        kind, used = self.plan[self.here], self.run["used"]
        x, y = INNER.center
        now = self.age
        if kind == "boss" and self.run["boss_dead"]:
            add_glow(surf, (x, y), 110, darker(accent, 0.3))
            for i in range(5):
                radius = 12 + i * 10
                pygame.draw.arc(surf, lighter(accent, 0.3),
                                (x - radius, y - radius, radius * 2,
                                 radius * 2), now * (5 - i) + i,
                                now * (5 - i) + i + 4, 4)
        elif kind == "treasure":
            opened = "chest" in used
            add_glow(surf, (x, y), 90, (70, 50, 10))
            lid = 26 if opened else math.sin(now * 3) * 2
            pygame.draw.rect(surf, EDGE, (x - 38, y - 16, 76, 46),
                             border_radius=8)
            pygame.draw.rect(surf, (160, 100, 54), (x - 34, y - 12, 68, 38),
                             border_radius=6)
            pygame.draw.rect(surf, EDGE, (x - 38, y - 34 - lid, 76, 24),
                             border_radius=10)
            pygame.draw.rect(surf, (190, 124, 66), (x - 34, y - 30 - lid, 68,
                                                    16), border_radius=8)
            pygame.draw.rect(surf, GOLD, (x - 8, y - 16, 16, 20))
        elif kind == "shrine":
            lit = "shrine" not in used
            add_glow(surf, (x, y - 30), 100, (20, 90, 100) if lit
                     else (20, 20, 30))
            pygame.draw.polygon(surf, (170, 176, 196), [
                (x - 34, y + 34), (x - 16, y - 20), (x + 16, y - 20),
                (x + 34, y + 34)])
            float_y = y - 48 + math.sin(now * 2.5) * 7
            pygame.draw.polygon(surf, CYAN if lit else (90, 90, 110), [
                (x, float_y - 22), (x + 15, float_y), (x, float_y + 22),
                (x - 15, float_y)])
        elif kind == "shop":
            for px, py, key, price, _ in self.pedestals():
                pygame.draw.ellipse(surf, EDGE, (px - 36, py + 12, 72, 30))
                pygame.draw.ellipse(surf, (170, 150, 130),
                                    (px - 32, py + 10, 64, 26))
                color = RED if key == "potion" else BOONS[key][2]
                name = "heart" if key == "potion" else key
                blit_center(surf, icon(name, color, 52), px,
                            py - 14 + math.sin(now * 3 + px) * 5)
                text(surf, str(price), 20, GOLD, (px, py + 56), bold=True)

    def draw_bodies(self, surf):
        p = self.player
        things = sorted([*self.enemies, p], key=lambda b: b.y)
        for body in things:
            if body is p:
                self.draw_hero(surf)
                continue
            e = body
            if e.spawning > 0 and not e.boss:
                ratio = 1 - e.spawning / 0.8
                pygame.draw.circle(surf, e.color, (e.x, e.y),
                                   int(e.r * 1.6 * (1 - ratio)) + 6, 3)
                pygame.draw.circle(surf, e.color, (e.x, e.y),
                                   int(e.r * ratio), 0)
                continue
            frame = frames(e.key)[int(e.anim * FRAMES) % FRAMES]
            shadow(surf, e.x, e.y + e.r * 0.85, int(e.r * 2.1), 90)
            if e.boss and e.spawning > 0:
                size = int(frame.get_width() * max(0.1, 1 - e.spawning / 2.2))
                frame = pygame.transform.smoothscale(frame, (size, size))
            if e.x > p.x:
                frame = pygame.transform.flip(frame, True, False)
            if e.kind == "charger" and e.state == "wind":
                end = (e.x + math.cos(e.aim) * 340,
                       e.y + math.sin(e.aim) * 340)
                pygame.draw.line(surf, (255, 90, 90), (e.x, e.y), end, 4)
            if e.boss and e.state == "charge" and e.timer > 0:
                end = (e.x + math.cos(e.aim) * 700,
                       e.y + math.sin(e.aim) * 700)
                pygame.draw.line(surf, (255, 90, 90), (e.x, e.y), end, 10)
            if e.flash > 0:
                frame = frame.copy()
                frame.fill((190, 190, 190), special_flags=pygame.BLEND_RGB_ADD)
            elif e.stun > 0:
                frame = frame.copy()
                frame.fill((150, 200, 255),
                           special_flags=pygame.BLEND_RGB_MULT)
            blit_center(surf, frame, e.x, e.y - e.r * 0.25)
            if not e.boss and e.hp < e.max_hp:
                meter(surf, pygame.Rect(e.x - 24, e.y - e.r - 22, 48, 8),
                      e.hp / e.max_hp, RED)
        for x, y, *_ in self.spirits:
            add_glow(surf, (int(x), int(y)), 34, (30, 120, 90))
            pygame.draw.circle(surf, (170, 255, 220), (x, y), 11)
            for side in (-4, 4):
                pygame.draw.circle(surf, EDGE, (x + side, y - 2), 3)

    def draw_hero(self, surf):
        p, name = self.player, self.run["hero"]
        if self.run["hp"] <= 0:
            return
        frame = frames(name)[int(self.anim * FRAMES) % FRAMES
                             if self.moving else 3]
        if math.cos(self.aim) < 0:
            frame = pygame.transform.flip(frame, True, False)
        if not self.moving:  # breathe while standing still
            tall = int(frame.get_height() * (1 + math.sin(self.age * 3)
                                             * 0.025))
            frame = pygame.transform.smoothscale(
                frame, (frame.get_width(), tall))
        shadow(surf, p.x, p.y + 20, 40, 100)
        if self.hidden > 0:
            frame = frame.copy()
            frame.set_alpha(90)
        blink = self.invulnerable > 0 and self.hurt_flash > 0
        angle = self.aim
        if self.swing > 0:
            sweep = (self.swing / 0.18 - 0.5) * 2.4 * self.swing_side
            angle += sweep
            reach = self.hero["reach"] or 90
            points = [(p.x, p.y)]
            for i in range(11):
                a = self.aim + (i / 10 - 0.5) * 2.2
                points.append((p.x + math.cos(a) * reach,
                               p.y + math.sin(a) * reach))
            arc = pygame.Surface((W, H), pygame.SRCALPHA)
            pygame.draw.polygon(arc, (255, 255, 255,
                                      int(min(1, self.swing / 0.18) * 90)),
                                points)
            surf.blit(arc, (0, 0))
        weapon = pygame.transform.rotozoom(weapon_image(name),
                                           -math.degrees(angle), 1)
        wx = p.x + math.cos(angle) * 30
        wy = p.y + math.sin(angle) * 22
        behind = math.sin(angle) < -0.3
        if behind:
            blit_center(surf, weapon, wx, wy)
        if not blink or int(self.age * 16) % 2:
            blit_center(surf, frame, p.x, p.y - 14)
        if not behind:
            blit_center(surf, weapon, wx, wy + 2)
        if self.shield > 0:
            add_glow(surf, (int(p.x), int(p.y - 8)), 60, (30, 90, 130))
            pygame.draw.circle(surf, CYAN, (p.x, p.y - 8), 44, 3)
        if self.rage > 0:
            add_glow(surf, (int(p.x), int(p.y)), 70, (130, 20, 10))

    def draw_lasers(self, surf):
        for boss, angle, _, warm, _ in self.lasers:
            end = (boss.x + math.cos(angle) * 1400,
                   boss.y + math.sin(angle) * 1400)
            if warm > 0:
                pygame.draw.line(surf, lighter(boss.color, 0.3),
                                 (boss.x, boss.y), end, 2)
            else:
                wide = 26 + int(math.sin(self.age * 40) * 4)
                pygame.draw.line(surf, boss.color, (boss.x, boss.y), end,
                                 wide)
                pygame.draw.line(surf, WHITE, (boss.x, boss.y), end,
                                 wide // 3)

    def draw_drift(self, surf, kind, accent):
        """Leaves, snow, rain, stars and so on, floating over the room."""
        now = self.age
        for i in range(36):
            seed = i * 97.3
            speed = 20 + (i * 13) % 40
            x = (seed * 7 + now * speed * (1.6 if kind == "leaf" else 0.3)) % W
            if kind in ("ember", "spore", "spark"):
                y = H - (seed * 3 + now * speed) % H
            elif kind == "rain":
                y = (seed * 3 + now * 640) % H
                pygame.draw.line(surf, (170, 200, 240), (x, y), (x - 4, y + 16))
                continue
            elif kind == "star":
                y = (seed * 3) % H
                if math.sin(now * 2 + i) > 0.6:
                    pygame.draw.circle(surf, lighter(accent, 0.5), (x, y), 2)
                continue
            else:
                y = (seed * 3 + now * speed) % H
            x += math.sin(now + i) * 20
            if kind == "leaf":
                pygame.draw.ellipse(surf, accent, (x, y, 9, 5))
            elif kind == "snow":
                pygame.draw.circle(surf, WHITE, (x, y), 2 + i % 2)
            else:
                add_glow(surf, (int(x), int(y)), 6, darker(accent, 0.2))

    def draw_hud(self, surf):
        run = self.run
        panel(surf, pygame.Rect(12, 8, 390, 58))
        blit_center(surf, frames(run["hero"])[3], 44, 36)
        meter(surf, pygame.Rect(78, 17, 308, 22), run["hp"] / self.max_hp,
              (222, 60, 76), f"{run['hp']} / {self.max_hp}")
        coin = pygame.Rect(80, 46, 12, 12)
        pygame.draw.ellipse(surf, GOLD, coin)
        text(surf, str(run["gold"]), 17, GOLD, (98, 52), "midleft", True)
        text(surf, f"Potions {run['potions']}  [R]", 15, INK, (180, 52),
             "midleft")
        text(surf, clock_text(run["time"]), 15, MUTED, (386, 52), "midright")
        name = BIOMES[run["floor"] - 1][0]
        text(surf, f"Floor {run['floor']}  ·  {name}", 22, INK, (W // 2, 26),
             serif=True, bold=True)
        left = sum(1 for e in self.enemies if not e.boss)
        if left and not self.boss:
            text(surf, f"{left} enemies", 16, MUTED, (W // 2, 52))
        self.draw_map(surf)
        for i, key in enumerate(self.hero["skills"]):
            x = W // 2 - 110 + i * 76
            self.draw_slot(surf, x, key, icon(key, self.hero["color"], 54),
                           self.cool[i] / SKILLS[key][1], "QE"[i])
        self.draw_slot(surf, W // 2 + 62, "dash", icon("dash", (90, 140, 200),
                       54), self.dash_cool / 0.9, "SPACE")
        boons = run["boons"]
        for i, key in enumerate(dict.fromkeys(boons)):
            x = 30 + i * 36
            blit_center(surf, icon(key, BOONS[key][2], 30), x, H - 22)
            if boons.count(key) > 1:
                text(surf, str(boons.count(key)), 13, WHITE, (x + 10, H - 12),
                     bold=True)
        if self.boss and self.boss.spawning <= 0:
            b = self.boss
            meter(surf, pygame.Rect(W // 2 - 360, 84, 720, 20),
                  b.hp / b.max_hp, b.color, f"{b.name}, {b.title}")
        prompt = self.near_thing()
        if prompt:
            rect = pygame.Rect(W // 2 - 270, H - 140, 540, 40)
            panel(surf, rect, GOLD)
            text(surf, f"[F]  {prompt[1]}", 18, INK, rect.center, bold=True)
        if self.banner[2] > 0:
            fade = min(1.0, self.banner[2] * 2)
            strip = pygame.Surface((W, 118), pygame.SRCALPHA)
            strip.fill((10, 6, 20, int(170 * fade)))
            surf.blit(strip, (0, 196))
            text(surf, self.banner[0], 52, mix(DARK, GOLD, fade),
                 (W // 2, 238), serif=True, bold=True)
            if self.banner[1]:
                text(surf, self.banner[1], 22, mix(DARK, INK, fade),
                     (W // 2, 290))
        if self.saved_flash > 0:
            x, y = W - 92, H - 24
            pygame.draw.arc(surf, GOLD, (x - 62, y - 9, 18, 18),
                            self.age * 8, self.age * 8 + 4.5, 3)
            text(surf, "Saved", 18, GOLD, (x - 36, y), "midleft", True)
        if self.hurt_flash > 0 or run["hp"] < self.max_hp * 0.25:
            strength = max(self.hurt_flash * 2, 0.35)
            edge = pygame.Surface((W, H), pygame.SRCALPHA)
            for i in range(8):
                pygame.draw.rect(edge, (220, 30, 50,
                                        int(strength * (90 - i * 11))),
                                 (i * 9, i * 9, W - i * 18, H - i * 18), 9)
            surf.blit(edge, (0, 0))

    def draw_slot(self, surf, x, key, image, ratio, label):
        y = H - 40
        blit_center(surf, image, x, y)
        if ratio > 0:
            veil = pygame.Surface((54, 54), pygame.SRCALPHA)
            points = [(27, 27)]
            steps = max(2, int(ratio * 30))
            for i in range(steps + 1):
                a = -math.pi / 2 + math.tau * ratio * i / steps
                points.append((27 + math.cos(a) * 40, 27 + math.sin(a) * 40))
            pygame.draw.polygon(veil, (10, 8, 20, 180), points)
            mask = pygame.Surface((54, 54), pygame.SRCALPHA)
            pygame.draw.circle(mask, WHITE, (27, 27), 26)
            veil.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
            surf.blit(veil, (x - 27, y - 27))
        text(surf, label, 13, WHITE, (x, y + 30), bold=True)

    def draw_map(self, surf):
        rect = pygame.Rect(W - 190, 6, 178, 66)
        panel(surf, rect, alpha=220)
        colors = {"boss": RED, "shop": GOLD, "treasure": ORANGE,
                  "shrine": CYAN}
        known = set(self.seen)
        for x, y in self.seen:
            known |= {(x + dx, y + dy) for dx, dy in SIDES.values()
                      if (x + dx, y + dy) in self.plan}
        for spot in known:
            cell = pygame.Rect(rect.x + 10 + spot[0] * 27,
                               rect.y + 7 + spot[1] * 11, 23, 9)
            color = (150, 140, 180) if spot in self.seen else (74, 68, 96)
            color = colors.get(self.plan[spot], color)
            pygame.draw.rect(surf, color, cell, border_radius=3)
            if spot == self.here:
                pygame.draw.rect(surf, WHITE, cell.inflate(4, 4), 2,
                                 border_radius=4)


# ===========================================================================
# Menus and screens
# ===========================================================================

def big_title(surf, message, size, pos, top=(255, 250, 210),
              bottom=(255, 132, 70)):
    key = ("title", message, size)
    if key not in CACHE:
        f = font(size, True, True)
        inside = f.render(message, True, WHITE).convert_alpha()
        inside.blit(gradient(inside.get_size(), top, bottom), (0, 0),
                    special_flags=pygame.BLEND_RGB_MULT)
        edge = f.render(message, True, (44, 18, 50))
        image = pygame.Surface((inside.get_width() + 14,
                                inside.get_height() + 20), pygame.SRCALPHA)
        for dx in (-4, 0, 4):
            for dy in (-4, 0, 4, 9):
                image.blit(edge, (7 + dx, 7 + dy))
        image.blit(inside, (7, 7))
        CACHE[key] = image
    blit_center(surf, CACHE[key], *pos)


class Sky(Scene):
    """The menu backdrop: a tower above drifting clouds."""

    def draw_sky(self, surf, tower=True):
        surf.blit(gradient((W, H), (38, 34, 96), (244, 150, 120)), (0, 0))
        for i in range(70):
            x, y = (i * 193) % W, (i * 89) % 380
            if math.sin(self.age * 1.7 + i) > -0.3:
                pygame.draw.circle(surf, (255, 244, 220), (x, y), 1 + i % 2)
        add_glow(surf, (1040, 190), 190, (110, 70, 60))
        pygame.draw.circle(surf, (255, 228, 180), (1040, 190), 62)
        self.clouds(surf, 500, (196, 120, 150), 12, 0)
        if tower:
            for i in range(11):
                width = 170 - i * 12
                top = 620 - i * 50
                body = pygame.Rect(116 - width // 2, top, width, 52)
                pygame.draw.rect(surf, mix((62, 44, 92), (110, 76, 128),
                                           i / 11), body)
                pygame.draw.rect(surf, (36, 24, 62), (body.x - 9, top,
                                                      width + 18, 9))
                if math.sin(self.age * 2 + i * 2) > -0.6:
                    pygame.draw.rect(surf, (255, 214, 120),
                                     (110, top + 20, 12, 20),
                                     border_radius=6)
            add_glow(surf, (116, 90), 90, (130, 100, 40))
            blit_center(surf, icon("frost", (255, 196, 84), 56), 116,
                        90 + math.sin(self.age * 2) * 8)
        self.clouds(surf, 640, (236, 166, 150), 26, 300)
        self.clouds(surf, 706, (255, 206, 176), 46, 100)

    def clouds(self, surf, y, color, speed, offset):
        for i in range(12):
            x = (i * 160 + offset + self.age * speed) % (W + 320) - 160
            pygame.draw.circle(surf, color, (x, y + (i * 37) % 40),
                               66 + (i * 23) % 36)
        pygame.draw.rect(surf, color, (0, y + 56, W, H - y))


def help_popup(app):
    return Popup(app, "Controls", [
        "WASD or arrows to move.  SPACE to dash through danger.",
        "Mouse to aim, hold left click to attack (or hold J).",
        "Q / right click and E use your two skills.",
        "R drinks a potion.  F opens, buys and climbs.",
        "Clear a room to open its doors. Find the boss to climb.",
        "The game saves by itself. Esc to pause.",
    ], [("Got it", None)])


class Title(Sky):
    def __init__(self, app):
        super().__init__(app)
        entries = []
        slot = latest_slot()
        if slot:
            run = read_slot(slot)["run"]
            entries.append((f"Continue  ·  {run['hero']}, floor "
                            f"{run['floor']}", lambda: app.play(slot),
                            (176, 84, 66)))
        entries += [
            ("New Game", lambda: app.go(Slots(app, True)), (112, 72, 150)),
            ("Load Game", lambda: app.go(Slots(app, False)), (112, 72, 150)),
            ("Records", lambda: app.go(Records(app)), (112, 72, 150)),
            ("Controls", lambda: app.push(help_popup(app)), (112, 72, 150)),
            ("Quit", app.quit, (92, 66, 120))]
        for i, (label, action, color) in enumerate(entries):
            keys = (pygame.K_RETURN,) if i == 0 else ()
            self.buttons.append(Button((W // 2 - 170, 260 + i * 62, 340, 50),
                                       label, action, keys, color))

    def draw(self, surf):
        self.draw_sky(surf)
        big_title(surf, "SPIREBREAKER", 108,
                  (W // 2, 122 + math.sin(self.age * 1.6) * 6))
        text(surf, "Ten floors up. One star at the top.", 24, (255, 232, 214),
             (W // 2, 204), serif=True)
        for i, name in enumerate(("Knight", "Mage", "Rogue", "Ranger")):
            frame = frames(name)[int((self.age * 1.6 + i / 4) * FRAMES)
                                 % FRAMES]
            image = pygame.transform.smoothscale(frame, (130, 130))
            x = 880 + i * 96
            shadow(surf, x, 660, 70)
            blit_center(surf, image, x, 610)
        self.draw_buttons(surf)


class Slots(Sky):
    """Three save slots, used both to start and to load a game."""

    def __init__(self, app, starting):
        super().__init__(app)
        self.starting = starting
        self.data = {s: read_slot(s) for s in range(1, SLOTS + 1)}
        for i, slot in enumerate(self.data):
            x = 140 + i * 350
            used = self.data[slot]
            label = ("Start here" if starting else
                     "Play" if used else "Empty")
            self.buttons.append(Button(
                (x + 30, 470, 240, 52), label,
                lambda s=slot: self.choose(s), (pygame.K_1 + i,),
                (176, 84, 66), starting or bool(used)))
            if used:
                self.buttons.append(Button(
                    (x + 80, 536, 140, 38), "Delete",
                    lambda s=slot: self.delete(s), (), (100, 60, 90),
                    size=17))
        self.buttons.append(Button((W // 2 - 110, 632, 220, 48), "Back",
                                   lambda: app.go(Title(app)),
                                   (pygame.K_ESCAPE,), (92, 66, 120)))

    def choose(self, slot):
        app = self.app
        if not self.starting:
            app.play(slot)
        elif self.data[slot]:
            app.push(Popup(app, "Replace this save?",
                           [f"Slot {slot} already has a climb in it."],
                           [("Replace", lambda: app.go(HeroSelect(app, slot))),
                            ("Keep it", None)]))
        else:
            app.go(HeroSelect(app, slot))

    def delete(self, slot):
        def really():
            slot_path(slot).unlink(missing_ok=True)
            self.app.go(Slots(self.app, self.starting))

        self.app.push(Popup(self.app, "Delete this save?",
                            ["This cannot be undone."],
                            [("Delete", really), ("Keep it", None)]))

    def draw(self, surf):
        self.draw_sky(surf, tower=False)
        big_title(surf, "Choose a Slot" if self.starting else "Load Game", 58,
                  (W // 2, 90))
        for i, (slot, data) in enumerate(self.data.items()):
            card = pygame.Rect(140 + i * 350, 170, 300, 420)
            panel(surf, card)
            text(surf, f"Slot {slot}", 28, GOLD, (card.centerx, 206),
                 serif=True, bold=True)
            if not data:
                text(surf, "Empty", 24, MUTED, (card.centerx, 330))
                continue
            run = data["run"]
            frame = frames(run["hero"])[int(self.age * 14) % FRAMES]
            blit_center(surf, pygame.transform.smoothscale(frame, (130, 130)),
                        card.centerx, 290)
            text(surf, run["hero"], 24, INK, (card.centerx, 370), bold=True)
            text(surf, f"Floor {run['floor']}  ·  {run['difficulty']}", 19,
                 INK, (card.centerx, 402))
            text(surf, f"Time {clock_text(run['time'])}  ·  "
                 f"{run['kills']} defeated", 17, MUTED, (card.centerx, 432))
        self.draw_buttons(surf)


class HeroSelect(Sky):
    def __init__(self, app, slot):
        super().__init__(app)
        self.slot, self.hero, self.difficulty = slot, "Knight", "Normal"
        self.cards = {}
        for i, hero in enumerate(HEROES):
            card = Button((90 + i * 158, 430, 146, 150), "",
                          lambda h=hero: setattr(self, "hero", h),
                          (pygame.K_1 + i,), (84, 62, 130))
            self.cards[hero] = card
            self.buttons.append(card)
        self.levels = {}
        for i, level in enumerate(DIFFICULTY):
            button = Button((380 + i * 180, 600, 160, 42), level,
                            lambda v=level: setattr(self, "difficulty", v),
                            (), (84, 62, 130), size=19)
            self.levels[level] = button
            self.buttons.append(button)
        self.start_button = Button(
            (W // 2 - 160, 656, 320, 54), "START THE CLIMB", self.start,
            (pygame.K_RETURN,), (176, 84, 66))
        self.back_button = Button(
            (30, 24, 110, 42), "Back", lambda: app.go(Title(app)),
            (pygame.K_ESCAPE,), (92, 66, 120), size=18)
        self.buttons += [self.start_button, self.back_button]

    def start(self):
        run = new_run(self.hero, self.difficulty)
        data = {"run": run, "checkpoint": json.loads(json.dumps(run))}
        write_json(slot_path(self.slot), data)
        self.app.play(self.slot)

    def draw(self, surf):
        self.draw_sky(surf, tower=False)
        hero = HEROES[self.hero]
        big_title(surf, "Who Will Climb?", 54, (W // 2, 54))
        stage = pygame.Rect(90, 104, 420, 306)
        panel(surf, stage)
        add_glow(surf, (300, 260), 170, darker(hero["color"], 0.55))
        frame = frames(self.hero)[int(self.age * 18) % FRAMES]
        shadow(surf, 300, 372, 150)
        blit_center(surf, pygame.transform.smoothscale(frame, (260, 260)),
                    300, 260)
        info = pygame.Rect(534, 104, 656, 306)
        panel(surf, info)
        text(surf, self.hero, 40, GOLD, (562, 142), "midleft", True, True)
        text(surf, hero["about"], 20, INK, (562, 182), "midleft")
        for i, (label, ratio, color) in enumerate((
                ("Health", hero["hp"] / 170, (232, 80, 90)),
                ("Power", hero["damage"] / hero["rate"] / 90, ORANGE),
                ("Speed", (hero["speed"] - 180) / 110, CYAN))):
            y = 216 + i * 26
            text(surf, label, 17, MUTED, (562, y), "midleft", True)
            meter(surf, pygame.Rect(646, y - 8, 220, 15), ratio, color)
        kind = "Ranged" if hero["shot"] else "Close combat"
        text(surf, kind, 18, GOLD, (900, 242), "midleft", True)
        for i, key in enumerate(hero["skills"]):
            x = 562 + i * 310
            blit_center(surf, icon(key, hero["color"], 60), x + 26, 336)
            text(surf, f"{'QE'[i]}  {SKILLS[key][0]}", 19, GOLD, (x + 66, 320),
                 "midleft", True)
            text(surf, SKILLS[key][2], 13, INK, (x + 66, 348), "midleft")
        for name, card in self.cards.items():
            card.draw(surf, self.app.mouse, self.dt, name == self.hero)
            x, y = card.rect.center
            index = int(self.age * 18) % FRAMES if name == self.hero else 3
            blit_center(surf, pygame.transform.smoothscale(
                frames(name)[index], (96, 96)), x, y - 16 - 4 * card.hover)
            text(surf, name, 17, GOLD if name == self.hero else INK,
                 (x, y + 52), bold=True)
        for level, button in self.levels.items():
            button.draw(surf, self.app.mouse, self.dt,
                        level == self.difficulty)
        self.start_button.draw(surf, self.app.mouse, self.dt)
        self.back_button.draw(surf, self.app.mouse, self.dt)


class Records(Sky):
    def __init__(self, app):
        super().__init__(app)
        self.records = read_json(records_path(), [])
        self.buttons.append(Button((W // 2 - 110, 640, 220, 48), "Back",
                                   lambda: app.go(Title(app)),
                                   (pygame.K_ESCAPE,), (92, 66, 120)))

    def draw(self, surf):
        self.draw_sky(surf, tower=False)
        big_title(surf, "Hall of Climbers", 56, (W // 2, 84))
        rect = pygame.Rect(W // 2 - 360, 150, 720, 460)
        panel(surf, rect)
        if not self.records:
            text(surf, "Nobody has finished a climb yet.", 24, MUTED,
                 rect.center)
        for i, r in enumerate(self.records[:8]):
            y = rect.y + 48 + i * 52
            color = GOLD if i == 0 else INK
            blit_center(surf, pygame.transform.smoothscale(
                frames(r["hero"])[3], (52, 52)), rect.x + 60, y)
            text(surf, r["hero"], 23, color, (rect.x + 110, y), "midleft")
            result = "Reached the star" if r["won"] else f"Floor {r['floor']}"
            text(surf, result, 20, INK, (rect.x + 400, y))
            text(surf, f"{r['difficulty']}  {clock_text(r['time'])}", 20,
                 MUTED, (rect.right - 30, y), "midright")
        self.draw_buttons(surf)


class Ending(Sky):
    def __init__(self, app, won, run, slot, checkpoint):
        super().__init__(app)
        self.won, self.run, self.slot = won, run, slot
        records = read_json(records_path(), [])
        records.append({k: run[k] for k in ("hero", "floor", "difficulty",
                                            "time")} | {"won": won})
        records.sort(key=lambda r: (not r["won"], -r["floor"], r["time"]))
        write_json(records_path(), records[:8])
        app.sounds.play("win" if won else "lose")
        if won:
            slot_path(slot).unlink(missing_ok=True)
        else:
            # keep the floor's checkpoint so the climb is never lost
            retry = json.loads(json.dumps(checkpoint))
            retry["time"] = run["time"]
            write_json(slot_path(slot), {"run": retry,
                                         "checkpoint": checkpoint})
            self.buttons.append(Button(
                (W // 2 - 320, 560, 300, 56), f"Retry Floor {run['floor']}",
                lambda: app.play(slot), (pygame.K_RETURN,), (176, 84, 66)))
        self.buttons.append(Button(
            (W // 2 - 150 if won else W // 2 + 20, 560, 300, 56), "Title",
            lambda: app.go(Title(app)), (pygame.K_ESCAPE,), (92, 66, 120)))

    def draw(self, surf):
        self.draw_sky(surf, tower=False)
        run = self.run
        big_title(surf, "THE STAR IS YOURS" if self.won else "You Fell", 76,
                  (W // 2, 150))
        frame = frames(run["hero"])[int(self.age * 16) % FRAMES
                                    if self.won else 3]
        image = pygame.transform.smoothscale(frame, (200, 200))
        if not self.won:
            image = pygame.transform.rotate(image, 90)
        blit_center(surf, image, W // 2,
                    330 + (math.sin(self.age * 3) * 10 if self.won else 40))
        text(surf, f"{run['hero']}  ·  floor {run['floor']}  ·  "
             f"{run['kills']} defeated  ·  {clock_text(run['time'])}", 24,
             INK, (W // 2, 480), bold=True)
        self.draw_buttons(surf)


class Boons(Scene):
    """Choose one of three rewards."""
    overlay = True

    def __init__(self, app, world, title):
        super().__init__(app)
        self.world, self.title = world, title
        run = world.run  # same choices if the game is reopened
        rng = random.Random(run["seed"] + run["floor"] * 7
                            + len(run["boons"]))
        self.choices = rng.sample(list(BOONS), 3)
        for i, key in enumerate(self.choices):
            self.buttons.append(Button(
                (222 + i * 300, 488, 236, 52), f"Choose  [{i + 1}]",
                lambda k=key: self.take(k), (pygame.K_1 + i,), (176, 84, 66)))

    def take(self, key):
        if self.age < 0.5:
            return
        self.world.take_boon(key)
        self.app.sounds.play("win")
        self.app.pop()

    def draw(self, surf):
        big_title(surf, self.title, 58, (W // 2, 122))
        for i, key in enumerate(self.choices):
            name, about, color = BOONS[key]
            rise = max(0, 1 - self.age * 3 + i * 0.25)
            rect = pygame.Rect(200 + i * 300, 200 + rise * 300, 280, 362)
            panel(surf, rect, GOLD)
            add_glow(surf, (rect.centerx, rect.y + 100), 100,
                     darker(color, 0.55))
            blit_center(surf, icon(key, color, 120), rect.centerx,
                        rect.y + 100 + math.sin(self.age * 2.6 + i) * 6)
            text(surf, name, 25, GOLD, (rect.centerx, rect.y + 202),
                 serif=True, bold=True)
            text(surf, about, 16, INK, (rect.centerx, rect.y + 242))
        if self.age > 0.5:
            self.draw_buttons(surf)


class Menu(Scene):
    overlay = True

    def __init__(self, app, title, entries):
        super().__init__(app)
        self.title = title
        self.rect = pygame.Rect(W // 2 - 220, 110, 440, 96 + 66 * len(entries))
        for i, (label, action) in enumerate(entries):
            keys = (pygame.K_ESCAPE,) if i == 0 else ()
            self.buttons.append(Button(
                (W // 2 - 160, 188 + i * 66, 320, 50), label,
                lambda a=action: (app.pop(), a and a()), keys, (112, 72, 150)))

    def draw(self, surf):
        panel(surf, self.rect)
        text(surf, self.title, 28, GOLD, (W // 2, 150), serif=True, bold=True)
        self.draw_buttons(surf)


# ===========================================================================
# The application
# ===========================================================================

class App:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Spirebreaker")
        try:
            self.screen = pygame.display.set_mode(
                (W, H), pygame.SCALED | pygame.RESIZABLE)
        except pygame.error:
            self.screen = pygame.display.set_mode((W, H))
        pygame.display.set_icon(frames("Knight")[3])
        pygame.key.stop_text_input()
        self.canvas = pygame.Surface((W, H))
        self.sounds = Sounds()
        self.effects = Effects()
        self.mouse = (W // 2, H // 2)
        self.mouse_aim = False
        self.mouse_held = set()
        self.held = set()
        self.shake = 0.0
        self.fade = 1.0
        self.running = True
        self.scenes = []
        self.go(Title(self))

    def push(self, scene):
        self.held.clear()
        self.mouse_held.clear()
        self.scenes.append(scene)

    def pop(self):
        self.scenes.pop()

    def go(self, scene):
        self.effects.clear()
        self.scenes = [scene]
        self.held.clear()
        self.mouse_held.clear()
        self.fade = 1.0

    def play(self, slot):
        data = read_slot(slot)
        try:
            world = World(self, slot, data)
        except (KeyError, TypeError, ValueError, IndexError):
            self.push(Popup(self, "Oh no", ["That save file is damaged."],
                            [("OK", None)]))
            return
        self.go(world)

    def toggle_sound(self):
        self.sounds.on = not self.sounds.on

    def save_game(self):
        for scene in self.scenes:
            if isinstance(scene, World):
                scene.save()

    def quit(self):
        self.save_game()  # closing the window never loses progress
        self.running = False

    def frame(self, dt, events):
        """Handle input, move time forward and draw one picture."""
        for event in events:
            kind = event.type
            if kind == pygame.QUIT:
                self.quit()
                continue
            if kind == pygame.KEYDOWN:
                if event.key == pygame.K_F11:
                    pygame.display.toggle_fullscreen()
                    continue
                self.held.add(event.scancode)
                if event.scancode == pygame.KSCAN_J:
                    self.mouse_aim = False  # keyboard players get auto aim
            elif kind == pygame.KEYUP:
                self.held.discard(event.scancode)
            elif kind == pygame.MOUSEBUTTONDOWN:
                self.mouse_held.add(event.button)
                self.mouse, self.mouse_aim = event.pos, True
            elif kind == pygame.MOUSEBUTTONUP:
                self.mouse_held.discard(event.button)
            elif kind == pygame.MOUSEMOTION:
                self.mouse, self.mouse_aim = event.pos, True
            elif kind == pygame.WINDOWFOCUSLOST:
                self.held.clear()
                self.mouse_held.clear()
                self.save_game()
            self.scenes[-1].handle(event)
        self.scenes[-1].update(dt)
        if not self.scenes[-1].overlay:
            self.effects.update(dt)
        self.draw(dt)

    def draw(self, dt):
        base = len(self.scenes) - 1
        while base and self.scenes[base].overlay:
            base -= 1
        self.scenes[base].draw(self.canvas)
        self.effects.draw(self.canvas)
        for scene in self.scenes[base + 1:]:
            box(self.canvas, self.canvas.get_rect(), (8, 4, 18), 165, 0)
            scene.draw(self.canvas)
        offset = (0, 0)
        if self.shake > 0:
            self.shake -= dt
            power = int(self.shake * 26) + 1
            offset = (random.randint(-power, power),
                      random.randint(-power, power))
        self.screen.fill((0, 0, 0))
        self.screen.blit(self.canvas, offset)
        if self.fade > 0:
            self.fade -= dt * 2.5
            box(self.screen, self.screen.get_rect(), (0, 0, 0),
                max(0, int(255 * min(1, self.fade))), 0)
        pygame.display.flip()

    def run(self):
        clock = pygame.time.Clock()
        try:
            while self.running:
                dt = min(0.05, clock.tick(60) / 1000)
                self.frame(dt, pygame.event.get())
        finally:
            self.save_game()
        pygame.quit()


def make_icon(path):
    """Write a Windows .ico file, used when building the .exe."""
    png = str(path) + ".png"
    image = pygame.transform.smoothscale(frames("Knight")[3], (256, 256))
    pygame.image.save(image, png)
    with open(png, "rb") as handle:
        data = handle.read()
    os.remove(png)
    header = struct.pack("<HHHBBBBHHII", 0, 1, 1, 0, 0, 0, 0, 1, 32,
                         len(data), 22)
    with open(path, "wb") as handle:
        handle.write(header + data)


def hide_console():
    """On Windows, hide the black window that opens on a double-click."""
    if os.name != "nt":
        return
    import ctypes
    processes = (ctypes.c_uint * 2)()
    if ctypes.windll.kernel32.GetConsoleProcessList(processes, 2) == 1:
        window = ctypes.windll.kernel32.GetConsoleWindow()
        ctypes.windll.user32.ShowWindow(window, 0)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--make-icon":
        make_icon(sys.argv[2])
        sys.exit(0)
    app = App()
    hide_console()
    app.run()
