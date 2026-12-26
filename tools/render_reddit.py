#!/usr/bin/env python3
"""Render fake, anonymized English screenshots for Reddit/documentation."""

import os
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
for path in (ROOT, os.path.join(ROOT, "console")):
    if path not in sys.path:
        sys.path.insert(0, path)

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from padlink.hw import default_hardware
from padlink.model import default_profile
from padlink.ui.live import LiveScreen
from padlink.ui.menu import Menu
from padlink.ui.theme import BG, Fonts, text
from padlink.ui.wizard import Wizard

OUT = os.environ.get("PADLINK_REDDIT_OUT", os.path.join(ROOT, "reddit"))
os.makedirs(OUT, exist_ok=True)

IP = "192.168.1.42"
CLIENT = "GAMING-LAPTOP"


def make_data():
    settings = {
        "language": "en",
        "active_profile": 1,
        "brightness": None,
        "screen_off": 0,
        "perf": True,
        "http": True,
    }
    profiles = [default_profile(1)]
    hardware = default_hardware()
    snap = {
        "type": "snap",
        "physical": ["A", "L1", "DU"],
        "raw": {"0": 1050, "1": -850, "3": -900, "4": 1100},
        "norm": {"lx": 0.58, "ly": -0.47, "rx": -0.5, "ry": 0.61},
        "virtual": {
            "buttons": ["B", "LB", "DPAD_UP"],
            "lt": 0,
            "rt": 0,
            "lx": 15500,
            "ly": 10500,
            "rx": -12000,
            "ry": 16000,
        },
        "link": {
            "clients": [{"name": CLIENT, "ip": "192.168.1.50", "rtt_ms": 4}],
            "pps": 118.0,
        },
        "ip": IP,
        "uptime": "00:18:42",
    }
    sysdata = {"ip": IP, "wifi": 4, "battery": 91, "battery_status": "Discharging"}
    return settings, profiles, hardware, snap, sysdata


def frame(live, snap, profile, settings, sysdata, menu=None, wizard=None):
    surf = pygame.Surface((640, 480))
    live.draw(surf, snap, profile, settings, sysdata, [])
    if menu:
        menu.draw(surf)
    if wizard:
        wizard.draw(surf)
    pygame.display.flip()
    return surf


def save_pair(surf, basename):
    native = os.path.join(OUT, basename + "_1x.png")
    double = os.path.join(OUT, basename + ".png")
    pygame.image.save(surf, native)
    scaled = pygame.transform.scale(surf, (1280, 960))
    pygame.image.save(scaled, double)
    print(double)
    print(native)


def live_variant(fonts, layout, physical, virtual_buttons):
    settings, profiles, hardware, snap, sysdata = make_data()
    profile = profiles[0]
    profile["layout"] = layout
    snap["physical"] = physical
    snap["virtual"]["buttons"] = virtual_buttons
    live = LiveScreen(fonts)
    return (
        frame(live, snap, profile, settings, sysdata),
        settings,
        profiles,
        hardware,
        snap,
        sysdata,
    )


def render_hero(fonts):
    variants = [
        ("xbox", ["A", "L1", "DU"], ["B", "LB", "DPAD_UP"], "Xbox 360"),
        ("ps", ["A", "R1", "DR"], ["B", "RB", "DPAD_RIGHT"], "DualShock 4"),
        ("nintendo", ["B", "L2", "DD"], ["B", "LT", "DPAD_DOWN"], "Nintendo"),
    ]
    width = 3 * 640 + 4 * 24
    height = 24 + 480 + 30 + 24
    canvas = pygame.Surface((2016, height))
    canvas.fill((11, 14, 19))
    for index, (layout, physical, buttons, caption) in enumerate(variants):
        surf, _settings, _profiles, _hardware, _snap, _sysdata = live_variant(
            fonts, layout, physical, buttons
        )
        x = 24 + index * (640 + 24)
        canvas.blit(surf, (x, 24))
        pygame.draw.rect(canvas, (75, 88, 108), (x, 24, 640, 480), 2, border_radius=10)
        text(canvas, fonts.s, caption, (220, 226, 236), (x + 320, 24 + 480 + 15), center=True)
    path = os.path.join(OUT, "01_hero_layouts.png")
    pygame.image.save(canvas, path)
    print(path)


def render_live(fonts):
    surf, *_rest = live_variant(fonts, "xbox", ["A", "L1", "DU"], ["B", "LB", "DPAD_UP"])
    save_pair(surf, "02_live_xbox")


def render_buttons(fonts):
    settings, profiles, hardware, snap, sysdata = make_data()
    profile = profiles[0]
    profile["map"]["A"] = {"out": "START", "turbo": 10}
    live = LiveScreen(fonts)
    menu = Menu(fonts, settings, profiles, hardware, snap, lambda what: None)
    menu.cat = 2
    menu.focus = "items"
    menu.detail = {"phys": "A", "idx": 1}
    surf = frame(live, snap, profile, settings, sysdata, menu=menu)
    save_pair(surf, "03_menu_buttons")


def render_sticks(fonts):
    settings, profiles, hardware, snap, sysdata = make_data()
    profile = profiles[0]
    live = LiveScreen(fonts)
    menu = Menu(fonts, settings, profiles, hardware, snap, lambda what: None)
    menu.cat = 3
    menu.focus = "items"
    menu.idx = 1
    surf = frame(live, snap, profile, settings, sysdata, menu=menu)
    save_pair(surf, "04_menu_sticks")


def render_waiting(fonts):
    settings, profiles, hardware, snap, sysdata = make_data()
    snap["link"]["clients"] = []
    snap["physical"] = []
    snap["virtual"] = {
        "buttons": [],
        "lt": 0,
        "rt": 0,
        "lx": 0,
        "ly": 0,
        "rx": 0,
        "ry": 0,
    }
    live = LiveScreen(fonts)
    surf = frame(live, snap, profiles[0], settings, sysdata)
    save_pair(surf, "05_waiting")


def render_wizard(fonts):
    settings, profiles, hardware, snap, sysdata = make_data()
    live = LiveScreen(fonts)
    wizard = Wizard(fonts, hardware, OUT, "en")
    wizard.index = 0
    surf = frame(live, snap, profiles[0], settings, sysdata, wizard=wizard)
    save_pair(surf, "06_wizard")


def main():
    if not pygame.get_init():
        pygame.init()
    if not pygame.display.get_init():
        pygame.display.init()
    # Fonts render onto ordinary surfaces; the tiny hidden display only satisfies SDL backends.
    pygame.display.set_mode((1, 1))
    fonts = Fonts()
    render_hero(fonts)
    render_live(fonts)
    render_buttons(fonts)
    render_sticks(fonts)
    render_waiting(fonts)
    render_wizard(fonts)
    pygame.quit()


if __name__ == "__main__":
    main()
