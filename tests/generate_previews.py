import os, sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "console"))
import pygame
from padlink.ui.app import PadlinkUI
from padlink.ui.menu import Menu, CATS
from padlink.ui.wizard import Wizard

OUT = os.path.join(ROOT, "previews")
os.makedirs(OUT, exist_ok=True)


def connected(app):
    app.snap.update(
        {
            "physical": ["A", "L1", "DU", "SELECT"],
            "raw": {"0": 900, "1": -800},
            "norm": {"lx": 900, "ly": -800},
            "virtual": {
                "buttons": ["B", "LB", "DPAD_UP", "BACK"],
                "lt": 255,
                "rt": 0,
                "lx": 14000,
                "ly": 10000,
                "rx": -9000,
                "ry": 16000,
            },
            "link": {
                "clients": [{"name": "GAMING-LAPTOP", "ip": "192.168.1.50", "rtt_ms": 2.8}],
                "pps": 121.5,
            },
        }
    )


def save(app, name):
    app.render_once()
    pygame.image.save(app.screen, os.path.join(OUT, name + ".png"))
    print(os.path.join(OUT, name + ".png"))


def main():
    home = os.path.join(OUT, "home")
    os.makedirs(home, exist_ok=True)
    app = PadlinkUI(home)
    app._sysdata = {
        "ip": "192.168.1.42",
        "wifi": 4,
        "battery": 91,
        "battery_status": "Discharging",
    }
    app._sysdata_at = 1e30
    connected(app)
    for layout in ("xbox", "ps", "nintendo"):
        app.profile["layout"] = layout
        for lang in ("uk", "en"):
            app.settings["language"] = lang
            save(app, "live_%s_%s" % (layout, lang))
        if layout in ("xbox", "ps"):
            app.settings["language"] = "uk"
        if layout == "xbox":
            save(app, "live_xbox_a_pressed_uk")
        if layout == "ps":
            save(app, "live_ps_circle_pressed_uk")
    app.profile["layout"] = "xbox"
    app.settings["language"] = "uk"
    app.snap["link"]["clients"] = []
    app.snap["physical"] = []
    save(app, "live_waiting_uk")
    connected(app)

    def menu_at(cat, idx=0):
        app.menu = Menu(
            app.fonts, app.settings, app.profiles, app.hardware, app.snap, app.menu_changed
        )
        app.menu.cat = cat
        app.menu.idx = idx
        return app.menu

    menu_at(0, 0)
    save(app, "menu_root_uk")
    m = menu_at(2, 0)
    save(app, "menu_buttons_uk")
    m.detail = {"phys": "A", "idx": 0}
    save(app, "menu_button_detail_uk")
    menu_at(3, 1)
    save(app, "menu_sticks_uk")
    menu_at(4, 0)
    save(app, "menu_connection_uk")
    menu_at(5, 0)
    save(app, "menu_screen_system_uk")
    m = menu_at(5, 1)
    m.focus = "items"
    save(app, "menu_arrows_uk")
    app.menu = None
    app.wizard = Wizard(app.fonts, app.hardware, home, "uk")
    save(app, "wizard_step_uk")
    app.wizard.begin_axes()
    save(app, "wizard_stick_step_uk")
    app.wizard = None
    m = menu_at(8, 0)
    m.confirm_exit = True
    save(app, "menu_exit_confirm_uk")
    app.shutdown()


if __name__ == "__main__":
    main()
