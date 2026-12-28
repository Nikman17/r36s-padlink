"""Overlay settings menu."""

import pygame

from .theme import W, H, PANEL, PANEL2, TEXT, DIM, ACCENT, rr, text
from .widgets import chip, rich_label
from .glyphs import output_name, face_shape
from ..i18n import tr, physical_label
from ..model import OUTPUTS, FACES, apply_layout_defaults, default_profile
from ..mapper import Mapper, process_stick
from .. import hw as hwm
from .. import __version__

CATS = [
    "controller",
    "profile",
    "buttons",
    "sticks",
    "connection",
    "screen_system",
    "calibration",
    "about",
    "exit_es",
]
LAYOUTS = ["xbox", "ps", "nintendo"]
TURBOS = [0, 5, 10, 15, 20]
CURVES = ["linear", "soft", "sharp"]
SCREEN_OFF = [0, 30, 60, 180]
STICK_ROWS = ["deadzone", "sensitivity", "curve", "invert_x", "invert_y"]
LAYOUT_NAMES = {
    "xbox": "Xbox 360",
    "ps": "PlayStation (DS4)",
    "nintendo": "Nintendo",
}


def cycle(vals, cur, step):
    try:
        index = vals.index(cur)
    except ValueError:
        index = 0
    return vals[(index + step) % len(vals)]


def draw_arrow(surf, x, y, direction, color=ACCENT):
    if direction < 0:
        points = [(x + 5, y - 7), (x + 5, y + 7), (x - 5, y)]
    else:
        points = [(x - 5, y - 7), (x - 5, y + 7), (x + 5, y)]
    pygame.draw.polygon(surf, color, points)


def make_row(key, label, value="", kind="readonly"):
    return {"key": key, "label": label, "value": value, "kind": kind}


class Menu:
    def __init__(self, fonts, settings, profiles, hardware, snap, on_change):
        self.fonts = fonts
        self.settings = settings
        self.profiles = profiles
        self.hardware = hardware
        self.snap = snap
        self.on_change = on_change
        self.cat = 0
        self.focus = "cats"
        self.idx = 0
        self.detail = None
        self.confirm_exit = False
        self.closed = False
        self.start_wizard = False

    @property
    def profile(self):
        return self.profiles[self.settings.get("active_profile", 1) - 1]

    def lang(self):
        return self.settings.get("language", "en")

    def profile_title(self, n=None):
        n = n or self.settings.get("active_profile", 1)
        return "%s %s" % (tr(self.lang(), "profile"), n)

    def rows(self):
        lang = self.lang()
        profile = self.profile
        cat = CATS[self.cat]
        if cat == "controller":
            layout = profile.get("layout", "xbox")
            what = LAYOUT_NAMES.get(layout, layout)
            return [
                make_row("layout", tr(lang, "layout"), what, "adjust"),
                make_row("desc", tr(lang, "layout_desc").format(what=what), "", "readonly"),
            ]
        if cat == "profile":
            return [
                make_row(
                    "slot", tr(lang, "slot"), str(self.settings.get("active_profile", 1)), "adjust"
                ),
                make_row("reset_profile", tr(lang, "reset_profile"), "", "action"),
            ]
        if cat == "buttons":
            rows = []
            for phys in hwm.PHYS:
                label = tr(lang, "fn_short") if phys == "FN" else physical_label(lang, phys)
                if phys == "FN":
                    out = profile.get("fn_tap")
                else:
                    out = ((profile.get("map") or {}).get(phys) or {}).get("out")
                rows.append(make_row("btn:" + phys, label, out, "mapping"))
            rows.append(make_row("reset_buttons", tr(lang, "reset_buttons"), "", "action"))
            return rows
        if cat == "sticks":
            rows = []
            sticks = profile.get("sticks") or {}
            for side in ("left", "right"):
                title = tr(lang, "left_stick" if side == "left" else "right_stick")
                cfg = sticks.get(side, {})
                rows.append(make_row("head:" + side, title, "", "header"))
                for key in STICK_ROWS:
                    rows.append(
                        make_row(
                            side + ":" + key,
                            "  " + tr(lang, key),
                            self.stick_value(key, cfg),
                            "adjust",
                        )
                    )
            rows.extend(
                [
                    make_row(
                        "swap", tr(lang, "swap_sticks"), self.onoff(sticks.get("swap")), "adjust"
                    ),
                    make_row(
                        "dpad_to_lstick",
                        tr(lang, "dpad_to_stick"),
                        self.onoff(sticks.get("dpad_to_lstick")),
                        "adjust",
                    ),
                    make_row(
                        "lstick_to_dpad",
                        tr(lang, "stick_to_dpad"),
                        self.onoff(sticks.get("lstick_to_dpad")),
                        "adjust",
                    ),
                ]
            )
            return rows
        if cat == "connection":
            link = self.snap.get("link") or {}
            clients = link.get("clients", [])
            rows = [
                make_row(
                    "status", tr(lang, "status"), tr(lang, "connected" if clients else "waiting")
                ),
                make_row("ip", tr(lang, "ip"), self.snap.get("ip", "")),
                make_row("port", tr(lang, "port"), "47999 UDP"),
            ]
            for i, client in enumerate(clients):
                rows.append(
                    make_row(
                        "client:%d" % i,
                        client.get("name") or client.get("ip"),
                        "%s %s" % (int(client.get("rtt_ms") or 0), tr(lang, "ms")),
                    )
                )
            rows.extend(
                [
                    make_row("kick", tr(lang, "disconnect_all"), "", "action"),
                    make_row(
                        "http",
                        tr(lang, "http_server"),
                        self.onoff(self.settings.get("http", True)),
                        "adjust",
                    ),
                    make_row("url", "URL", "http://%s:47980" % self.snap.get("ip", "")),
                    make_row("transport", tr(lang, "transport"), tr(lang, "wifi")),
                    make_row("usb", "USB", tr(lang, "usb_soon")),
                ]
            )
            return rows
        if cat == "screen_system":
            brightness = self.settings.get("brightness")
            bright = tr(lang, "system") if brightness is None else "%d%%" % brightness
            off = self.settings.get("screen_off", 0)
            off_text = tr(lang, "never") if not off else "%d %s" % (off, tr(lang, "seconds"))
            return [
                make_row(
                    "language",
                    tr(lang, "language"),
                    "Українська" if lang == "uk" else "English",
                    "adjust",
                ),
                make_row("brightness", tr(lang, "brightness"), bright, "adjust"),
                make_row("screen_off", tr(lang, "screen_off"), off_text, "adjust"),
                make_row(
                    "perf",
                    tr(lang, "perf_mode"),
                    self.onoff(self.settings.get("perf", True)),
                    "adjust",
                ),
            ]
        if cat == "calibration":
            return [make_row("wizard", tr(lang, "calibration"), "", "action")]
        if cat == "about":
            link = self.snap.get("link") or {}
            stats = link.get("rtt") or {}
            rtxt = "--"
            if stats:
                rtxt = "%0.1f/%0.1f/%0.1f ms" % (
                    stats.get("min", 0),
                    stats.get("avg", 0),
                    stats.get("max", 0),
                )
            return [
                make_row("version", tr(lang, "version"), __version__),
                make_row("rtt", tr(lang, "rtt"), rtxt),
                make_row("pps", tr(lang, "pps"), str(link.get("pps", 0))),
                make_row("uptime", tr(lang, "uptime"), self.snap.get("uptime", "--")),
                make_row("device", tr(lang, "device"), "R36S / RK3326"),
            ]
        return [make_row("exit", tr(lang, "exit_es"), "", "action")]

    def onoff(self, value):
        return tr(self.lang(), "on" if value else "off")

    def stick_value(self, key, cfg):
        lang = self.lang()
        if key == "deadzone":
            return "%d%%" % round(float(cfg.get(key, 0.08)) * 100)
        if key == "sensitivity":
            return "%d%%" % round(float(cfg.get(key, 1.0)) * 100)
        if key == "curve":
            return tr(lang, cfg.get(key, "linear"))
        return self.onoff(cfg.get(key))

    def selectable(self, rows=None):
        rows = self.rows() if rows is None else rows
        return [r for r in rows if r["kind"] in ("adjust", "mapping", "action")]

    def selected_row(self):
        rows = self.selectable()
        if not rows:
            return None
        self.idx = max(0, min(self.idx, len(rows) - 1))
        return rows[self.idx]

    def detail_rows(self, phys):
        lang = self.lang()
        profile = self.profile
        if phys == "FN":
            out = profile.get("fn_tap")
            return [("out", tr(lang, "output"), out)]
        ent = (profile.get("map") or {}).setdefault(phys, {"out": None, "turbo": 0})
        turbo = ent.get("turbo", 0)
        turbo_text = (
            tr(lang, "off") if not turbo else "%d %s" % (turbo, "Гц" if lang == "uk" else "Hz")
        )
        return [
            ("out", tr(lang, "output"), ent.get("out")),
            ("turbo", tr(lang, "turbo"), turbo_text),
        ]

    def changed(self, what="config"):
        self.on_change(what)

    def adjust_detail(self, step):
        phys = self.detail["phys"]
        if self.detail["idx"] == 0:
            if phys == "FN":
                self.profile["fn_tap"] = cycle(OUTPUTS, self.profile.get("fn_tap"), step)
            else:
                ent = (self.profile.get("map") or {}).setdefault(phys, {"out": None, "turbo": 0})
                ent["out"] = cycle(OUTPUTS, ent.get("out"), step)
        elif phys != "FN":
            ent = (self.profile.get("map") or {}).setdefault(phys, {"out": None, "turbo": 0})
            ent["turbo"] = cycle(TURBOS, ent.get("turbo", 0), step)
        self.changed()

    def adjust(self, key, step):
        settings = self.settings
        profile = self.profile
        if key == "layout":
            old = profile.get("layout")
            profile["layout"] = cycle(LAYOUTS, old, step)
            for phys, out in FACES[profile["layout"]].items():
                profile["map"][phys] = {"out": out, "turbo": 0}
            self.changed("layout")
            return
        if key == "slot":
            settings["active_profile"] = int(
                cycle(["1", "2", "3", "4"], str(settings.get("active_profile", 1)), step)
            )
            self.idx = 0
            self.changed()
            return
        if key == "language":
            settings["language"] = "en" if settings.get("language") == "uk" else "uk"
            self.changed()
            return
        if key == "brightness":
            values = [None] + list(range(10, 101, 10))
            settings["brightness"] = cycle(values, settings.get("brightness"), step)
            self.changed()
            return
        if key == "screen_off":
            settings["screen_off"] = cycle(SCREEN_OFF, settings.get("screen_off", 0), step)
            self.changed()
            return
        if key in ("perf", "http"):
            settings[key] = not settings.get(key, True)
            self.changed(key)
            return
        if key in ("swap", "dpad_to_lstick", "lstick_to_dpad"):
            sticks = profile.setdefault("sticks", {})
            sticks[key] = not sticks.get(key, False)
            self.changed()
            return
        if key.startswith("btn:"):
            phys = key.split(":", 1)[1]
            if phys == "FN":
                profile["fn_tap"] = cycle(OUTPUTS, profile.get("fn_tap"), step)
            else:
                ent = (profile.get("map") or {}).setdefault(phys, {"out": None, "turbo": 0})
                ent["out"] = cycle(OUTPUTS, ent.get("out"), step)
            self.changed()
            return
        if ":" in key:
            side, name = key.split(":", 1)
            cfg = profile.setdefault("sticks", {}).setdefault(
                side,
                {
                    "deadzone": 0.08,
                    "sensitivity": 1.0,
                    "curve": "linear",
                    "invert_x": False,
                    "invert_y": False,
                },
            )
            if name == "deadzone":
                cfg[name] = round(max(0, min(0.30, cfg.get(name, 0.08) + step * 0.01)), 2)
            elif name == "sensitivity":
                cfg[name] = round(max(0.5, min(2.0, cfg.get(name, 1.0) + step * 0.1)), 1)
            elif name == "curve":
                cfg[name] = cycle(CURVES, cfg.get(name, "linear"), step)
            elif name in ("invert_x", "invert_y"):
                cfg[name] = not cfg.get(name, False)
            self.changed()

    def activate(self, key):
        if key == "reset_profile":
            number = self.settings.get("active_profile", 1)
            self.profiles[number - 1] = default_profile(number)
            self.changed()
            return
        if key == "reset_buttons":
            layout = self.profile.get("layout", "xbox")
            self.profile["map"] = {}
            apply_layout_defaults(self.profile, layout)
            self.changed()
            return
        if key.startswith("btn:"):
            self.detail = {"phys": key.split(":", 1)[1], "idx": 0}
            return
        if key == "wizard":
            self.start_wizard = True
            return
        if key == "exit":
            self.confirm_exit = True
            return
        if key == "kick":
            self.changed("kick")
            return
        self.adjust(key, 1)

    def move_category(self, step):
        self.cat = (self.cat + step) % len(CATS)
        self.idx = 0
        self.detail = None
        self.confirm_exit = False

    def handle_edge(self, phys, pressed):
        if not pressed:
            return False
        if phys == "FN":
            self.closed = True
            return True
        if self.confirm_exit:
            if phys == "A":
                self.closed = "exit"
            elif phys == "B":
                self.confirm_exit = False
            return True
        if self.detail:
            count = len(self.detail_rows(self.detail["phys"]))
            if phys in ("DU", "DD"):
                self.detail["idx"] = (self.detail["idx"] + (1 if phys == "DD" else -1)) % count
            elif phys in ("DL", "DR"):
                self.adjust_detail(1 if phys == "DR" else -1)
            elif phys == "B":
                self.detail = None
            elif phys == "A":
                self.adjust_detail(1)
            return True
        if phys in ("L1", "R1"):
            self.move_category(1 if phys == "R1" else -1)
            return True
        if self.focus == "cats":
            if phys == "DU":
                self.move_category(-1)
            elif phys == "DD":
                self.move_category(1)
            elif phys in ("A", "DR"):
                if self.selectable():
                    self.focus = "items"
                    self.idx = 0
                elif CATS[self.cat] == "exit_es":
                    self.confirm_exit = True
            elif phys == "B":
                self.closed = True
            return True
        row = self.selected_row()
        if phys == "DU":
            self.idx = max(0, self.idx - 1)
        elif phys == "DD":
            self.idx = min(max(0, len(self.selectable()) - 1), self.idx + 1)
        elif phys in ("DL", "DR") and row:
            if row["kind"] in ("adjust", "mapping"):
                self.adjust(row["key"], 1 if phys == "DR" else -1)
        elif phys == "A" and row:
            self.activate(row["key"])
        elif phys == "B":
            self.focus = "cats"
        return True

    def draw_category_list(self, surf, lang):
        rr(surf, (50, 86, 160, 340), PANEL, 11)
        y = 96
        for i, cat in enumerate(CATS):
            selected = i == self.cat
            focused = selected and self.focus == "cats"
            rect = pygame.Rect(57, y - 3, 146, 28)
            if focused:
                rr(surf, rect, (54, 70, 91), 7)
            elif selected:
                rr(surf, rect, (38, 46, 60), 7)
            key = "exit_short" if cat == "exit_es" else cat
            color = TEXT if selected else DIM
            text(
                surf, self.fonts.s, tr(lang, key), color, (rect.x + 12, rect.centery), midleft=True
            )
            y += 35

    def draw_output_glyph(self, surf, out, center, selected=False):
        layout = self.profile.get("layout", "xbox")
        x, y = center
        if out in ("A", "B", "X", "Y"):
            pygame.draw.circle(surf, (39, 44, 55), center, 12)
            pygame.draw.circle(surf, (105, 116, 134), center, 12, 1)
            if layout == "ps":
                face_shape(surf, layout, out, center, 12, False)
            else:
                colors = {
                    "A": (60, 176, 67),
                    "B": (224, 60, 49),
                    "X": (47, 125, 225),
                    "Y": (242, 194, 0),
                }
                color = colors.get(out, ACCENT) if layout == "xbox" else TEXT
                text(surf, self.fonts.xs, out or "—", color, (x, y - 1), center=True)
            return
        label = output_name(layout, out)
        width = max(28, self.fonts.xs.size(label)[0] + 12)
        rect = pygame.Rect(0, 0, width, 21)
        rect.center = center
        rr(surf, rect, (39, 44, 55), 8)
        pygame.draw.rect(surf, (105, 116, 134), rect, 1, border_radius=8)
        text(surf, self.fonts.xs, label, TEXT if out else DIM, rect.center, center=True)

    def draw_row(self, surf, rowdef, rect, selected):
        kind = rowdef["kind"]
        if kind == "header":
            text(
                surf,
                self.fonts.xs,
                rowdef["label"],
                DIM,
                (rect.x + 10, rect.centery),
                midleft=True,
            )
            return
        fill = (54, 70, 91) if selected else PANEL2
        rr(surf, rect, fill, 8)
        label_color = TEXT if selected else (210, 216, 225)
        text(
            surf,
            self.fonts.s,
            rowdef["label"],
            label_color,
            (rect.x + 12, rect.centery),
            midleft=True,
        )
        key = rowdef["key"]
        if kind == "mapping":
            center = (rect.right - (56 if selected else 32), rect.centery)
            self.draw_output_glyph(surf, rowdef["value"], center, selected)
            if selected:
                draw_arrow(surf, rect.right - 92, rect.centery, -1)
                draw_arrow(surf, rect.right - 17, rect.centery, 1)
            return
        value = str(rowdef["value"])
        color = DIM if kind == "readonly" else ACCENT
        if kind == "adjust" and selected:
            text(surf, self.fonts.s, value, color, (rect.right - 28, rect.centery), midright=True)
            width = self.fonts.s.size(value)[0]
            draw_arrow(surf, rect.right - 43 - width, rect.centery, -1)
            draw_arrow(surf, rect.right - 15, rect.centery, 1)
        else:
            text(surf, self.fonts.s, value, color, (rect.right - 12, rect.centery), midright=True)

    def draw_scrollbar(self, surf, count, start, visible):
        if count <= visible:
            return
        track = pygame.Rect(571, 98, 5, 302)
        rr(surf, track, (39, 45, 57), 3)
        thumb_h = max(28, int(track.height * visible / count))
        travel = track.height - thumb_h
        pos = int(track.y + travel * start / max(1, count - visible))
        rr(surf, (track.x, pos, track.width, thumb_h), ACCENT, 3)

    def draw_rows(self, surf):
        rows = self.rows()
        selectable = self.selectable(rows)
        selected = selectable[self.idx] if selectable and self.focus == "items" else None
        selected_pos = 0
        if selected:
            for i, rowdef in enumerate(rows):
                if rowdef is selected:
                    selected_pos = i
                    break
        visible_count = 9
        start = max(0, min(selected_pos - visible_count + 1, len(rows) - visible_count))
        if self.focus != "items":
            start = 0
        y = 96
        row_width = 245 if CATS[self.cat] == "sticks" else 318
        for rowdef in rows[start : start + visible_count]:
            rect = pygame.Rect(238, y, row_width, 31)
            self.draw_row(surf, rowdef, rect, selected is rowdef)
            y += 36
        self.draw_scrollbar(surf, len(rows), start, visible_count)
        if CATS[self.cat] == "sticks":
            self.draw_stick_preview(surf)

    def raw_axis_values(self):
        raw = {}
        for key, value in (self.snap.get("raw") or {}).items():
            try:
                raw[int(key)] = int(value)
            except Exception:
                pass
        mapper = Mapper(self.profile, self.hardware)
        return mapper.normalize_axes(raw)

    def draw_stick_preview(self, surf):
        norm = self.raw_axis_values()
        cfg = (self.profile.get("sticks") or {}).get("left", {})
        raw_x, raw_y = norm.get("lx", 0.0), norm.get("ly", 0.0)
        proc_x, proc_y = process_stick(raw_x, raw_y, cfg)
        cx, cy = 530, 356
        pygame.draw.circle(surf, (39, 45, 57), (cx, cy), 31)
        pygame.draw.circle(surf, (83, 94, 112), (cx, cy), 31, 1)
        rx = int(cx + raw_x * 22)
        ry = int(cy - raw_y * 22)
        px = int(cx + proc_x * 22)
        py = int(cy - proc_y * 22)
        pygame.draw.circle(surf, (88, 98, 115), (rx, ry), 5)
        pygame.draw.circle(surf, ACCENT, (px, py), 7)
        text(surf, self.fonts.xs, tr(self.lang(), "left_stick"), DIM, (cx, cy + 42), center=True)

    def draw_detail(self, surf):
        phys = self.detail["phys"]
        rows = self.detail_rows(phys)
        label = tr(self.lang(), "fn_short") if phys == "FN" else physical_label(self.lang(), phys)
        text(surf, self.fonts.m, tr(self.lang(), "detail") + ": " + label, TEXT, (242, 103))
        y = 145
        for i, (key, label, value) in enumerate(rows):
            rect = pygame.Rect(240, y, 324, 34)
            selected = i == self.detail["idx"]
            rr(surf, rect, (54, 70, 91) if selected else PANEL2, 8)
            text(surf, self.fonts.s, label, TEXT, (rect.x + 12, rect.centery), midleft=True)
            if key == "out":
                center = (rect.right - (58 if selected else 38), rect.centery)
                self.draw_output_glyph(surf, value, center, selected)
                if selected:
                    draw_arrow(surf, rect.right - 96, rect.centery, -1)
                    draw_arrow(surf, rect.right - 17, rect.centery, 1)
            else:
                val = str(value)
                if selected:
                    text(
                        surf,
                        self.fonts.s,
                        val,
                        ACCENT,
                        (rect.right - 28, rect.centery),
                        midright=True,
                    )
                    width = self.fonts.s.size(val)[0]
                    draw_arrow(surf, rect.right - 43 - width, rect.centery, -1)
                    draw_arrow(surf, rect.right - 15, rect.centery, 1)
                else:
                    text(
                        surf,
                        self.fonts.s,
                        val,
                        ACCENT,
                        (rect.right - 12, rect.centery),
                        midright=True,
                    )
            y += 42

    def draw(self, surf):
        lang = self.lang()
        shade = pygame.Surface((W, H), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 150))
        surf.blit(shade, (0, 0))
        rr(surf, (35, 32, 570, 416), (19, 23, 31), 16)
        pygame.draw.rect(surf, (63, 76, 96), (35, 32, 570, 416), 1, border_radius=16)
        text(surf, self.fonts.l, tr(lang, "menu"), TEXT, (57, 47))
        text(surf, self.fonts.s, self.profile_title(), DIM, (583, 56), midright=True)
        self.draw_category_list(surf, lang)
        rr(surf, (222, 86, 360, 340), PANEL, 11)
        if self.detail:
            self.draw_detail(surf)
        elif self.confirm_exit:
            text(surf, self.fonts.l, tr(lang, "exit_question"), TEXT, (402, 178), center=True)
            chip(surf, self.fonts.m, "A  " + tr(lang, "yes"), (282, 232), (83, 41, 41))
            chip(surf, self.fonts.m, "B  " + tr(lang, "no"), (418, 232), PANEL2)
        else:
            self.draw_rows(surf)
        prefix = (
            "L1/R1  ·  "
            + tr(lang, "press_a_confirm")
            + "  ·  "
            + tr(lang, "press_b_back")
            + "  ·  "
        )
        segments = [
            ("text", prefix),
            ("arrow", "left"),
            ("arrow", "right"),
            ("text", " " + tr(lang, "change")),
        ]
        rich_label(surf, self.fonts.xs, segments, DIM, (320, 436), center=True)
