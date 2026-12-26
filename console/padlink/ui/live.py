"""Live controller/status screen."""

import pygame
from .theme import (
    W,
    H,
    BG,
    PANEL,
    PANEL2,
    TEXT,
    DIM,
    ACCENT,
    XBOX_COLORS,
    PS_COLORS,
    NIN_RED,
    rr,
    text,
    wrap_text,
)
from .glyphs import output_name, output_segments, face_shape, wifi_icon, battery_icon, draw_arrow
from .widgets import chip, rich_chip, rich_label, rich_width
from ..i18n import tr

FACE_CENTER = (505, 145)
FACE_OFFSET = 36
FACE_RADIUS = 18
FACE_POS = {
    "X": (FACE_CENTER[0], FACE_CENTER[1] - FACE_OFFSET),
    "Y": (FACE_CENTER[0] - FACE_OFFSET, FACE_CENTER[1]),
    "B": (FACE_CENTER[0], FACE_CENTER[1] + FACE_OFFSET),
    "A": (FACE_CENTER[0] + FACE_OFFSET, FACE_CENTER[1]),
}
PILL_POS = {"SELECT": (248, 374), "FN": (320, 374), "START": (392, 374)}
SHOULDER_POS = {"L2": (75, 73), "L1": (149, 73), "R1": (491, 73), "R2": (565, 73)}
LAYOUT_TITLES = {"xbox": "Xbox", "ps": "PlayStation", "nintendo": "Nintendo"}

BODY_RECT = pygame.Rect(31, 57, 578, 364)
CENTER_PANEL_RECT = pygame.Rect(205, 105, 230, 230)
LEFT_STICK_CENTER = (112, 246)
RIGHT_STICK_CENTER = (505, 250)


def centered_rect(center, width, height):
    rect = pygame.Rect(0, 0, width, height)
    rect.center = center
    return rect


def circle_rect(center, radius):
    return centered_rect(center, radius * 2, radius * 2)


def control_geometry():
    rects = {
        "dpad": pygame.Rect(62, 82, 100, 100),
        "left_stick": circle_rect(LEFT_STICK_CENTER, 43),
        "right_stick": circle_rect(RIGHT_STICK_CENTER, 43),
    }
    for phys, center in FACE_POS.items():
        rects["face_" + phys] = circle_rect(center, FACE_RADIUS)
    for phys, center in SHOULDER_POS.items():
        width = 70 if phys in ("L2", "R2") else 60
        rects["shoulder_" + phys] = centered_rect(center, width, 25)
    for phys, center in PILL_POS.items():
        height = 34 if phys == "FN" else 26
        rects["pill_" + phys] = centered_rect(center, 64, height)
    return rects


def color_for(layout, out):
    if layout == "xbox":
        return XBOX_COLORS.get(out, ACCENT)
    if layout == "nintendo":
        return NIN_RED if out in ("A", "B", "X", "Y") else ACCENT
    if layout == "ps":
        return PS_COLORS.get(out, ACCENT)
    return ACCENT


def pill(surf, fonts, label, center, wh, pressed, accent=ACCENT, sublabel=None):
    rect = pygame.Rect(0, 0, *wh)
    rect.center = center
    fill = accent if pressed else (43, 50, 63)
    rr(surf, rect, fill, 11)
    border = (255, 255, 255) if pressed else (92, 103, 122)
    pygame.draw.rect(surf, border, rect, 1, border_radius=11)
    fg = (255, 255, 255) if pressed else TEXT
    label_segments = label if isinstance(label, list) else [("text", label)]
    if sublabel:
        half = rect.height // 2
        upper = pygame.Rect(rect.x, rect.y, rect.width, half)
        lower = pygame.Rect(rect.x, rect.y + half, rect.width, rect.height - half)
        rich_label(surf, fonts.xs, label_segments, fg, upper.center, center=True)
        sub = (235, 240, 248) if pressed else DIM
        sub_segments = sublabel if isinstance(sublabel, list) else [("text", sublabel)]
        rich_label(surf, fonts.xs, sub_segments, sub, lower.center, center=True)
    else:
        rich_label(surf, fonts.xs, label_segments, fg, rect.center, center=True)
    return rect


def draw_stick(surf, fonts, center, label, x, y, pressed):
    cx, cy = center
    radius = 39
    pygame.draw.circle(surf, (31, 36, 47), center, radius + 4)
    ring = (64, 220, 120) if pressed else (83, 94, 112)
    pygame.draw.circle(surf, ring, center, radius, 2)
    nx = max(-1.0, min(1.0, x / 32767.0))
    ny = max(-1.0, min(1.0, y / 32767.0))
    tx = int(cx + nx * 25)
    ty = int(cy - ny * 25)
    for k in (3, 2, 1):
        px = int(cx + (tx - cx) * k / 4)
        py = int(cy + (ty - cy) * k / 4)
        pygame.draw.circle(surf, (45, 105, 165), (px, py), 3 + k)
    dot = (90, 230, 140) if pressed else (75, 160, 255)
    pygame.draw.circle(surf, dot, (tx, ty), 12)
    pygame.draw.circle(surf, (215, 235, 255), (tx, ty), 4)
    text(surf, fonts.xs, label, DIM, (cx, cy + radius + 13), center=True)


class LiveScreen:
    def __init__(self, fonts):
        self.fonts = fonts

    def draw_dpad(self, surf, pressed, profile):
        cx, cy = (112, 132)
        arm = 18
        length = 50
        points = [
            (cx - arm, cy - length),
            (cx + arm, cy - length),
            (cx + arm, cy - arm),
            (cx + length, cy - arm),
            (cx + length, cy + arm),
            (cx + arm, cy + arm),
            (cx + arm, cy + length),
            (cx - arm, cy + length),
            (cx - arm, cy + arm),
            (cx - length, cy + arm),
            (cx - length, cy - arm),
            (cx - arm, cy - arm),
        ]
        pygame.draw.polygon(surf, (42, 48, 60), points)
        arms = {
            "DU": pygame.Rect(cx - arm, cy - length, arm * 2, length),
            "DD": pygame.Rect(cx - arm, cy + arm, arm * 2, length - arm),
            "DL": pygame.Rect(cx - length, cy - arm, length - arm, arm * 2),
            "DR": pygame.Rect(cx + arm, cy - arm, length - arm, arm * 2),
        }
        mapping = profile.get("map") or {}
        for phys, rect in arms.items():
            if phys in pressed:
                out = (mapping.get(phys) or {}).get("out")
                pygame.draw.rect(surf, color_for(profile.get("layout"), out), rect)
        pygame.draw.polygon(surf, (95, 105, 123), points, 1)
        labels = {
            "DU": (cx, cy - 31),
            "DD": (cx, cy + 31),
            "DL": (cx - 31, cy),
            "DR": (cx + 31, cy),
        }
        output_arrows = {
            "DPAD_UP": "up",
            "DPAD_DOWN": "down",
            "DPAD_LEFT": "left",
            "DPAD_RIGHT": "right",
        }
        for phys, pos in labels.items():
            out = (mapping.get(phys) or {}).get("out")
            fg = (255, 255, 255) if phys in pressed else DIM
            if out in output_arrows:
                draw_arrow(surf, output_arrows[out], pos, 6, fg)
            else:
                glyph = output_name(profile.get("layout"), out)
                text(surf, self.fonts.s, glyph, fg, pos, center=True)

    def draw_face(self, surf, phys, pressed, profile):
        layout = profile.get("layout", "xbox")
        entry = (profile.get("map") or {}).get(phys) or {}
        out = entry.get("out")
        center = FACE_POS[phys]
        radius = FACE_RADIUS
        accent = color_for(layout, out)
        fill = accent if pressed else (43, 48, 59)
        pygame.draw.circle(surf, fill, center, radius)
        if pressed:
            border = (255, 255, 255)
        elif layout == "nintendo" and out in ("A", "B", "X", "Y"):
            border = NIN_RED
        else:
            border = (91, 101, 118)
        pygame.draw.circle(surf, border, center, radius, 1)
        if layout == "ps":
            face_shape(surf, layout, out, center, radius, pressed)
        else:
            glyph = out or "—"
            if pressed or layout == "nintendo":
                fg = (255, 255, 255)
            else:
                fg = accent
            text(surf, self.fonts.m, glyph, fg, (center[0], center[1] - 1), center=True)

    def draw_shoulder(self, surf, phys, pressed, profile):
        layout = profile.get("layout", "xbox")
        out = ((profile.get("map") or {}).get(phys) or {}).get("out")
        width = 70 if phys in ("L2", "R2") else 60
        pill(
            surf,
            self.fonts,
            output_segments(layout, out),
            SHOULDER_POS[phys],
            (width, 25),
            pressed,
            color_for(layout, out),
        )

    def draw_pills(self, surf, pressed, profile):
        layout = profile.get("layout", "xbox")
        for phys in ("SELECT", "START"):
            out = ((profile.get("map") or {}).get(phys) or {}).get("out")
            pill(
                surf,
                self.fonts,
                output_segments(layout, out),
                PILL_POS[phys],
                (64, 26),
                phys in pressed,
                color_for(layout, out),
            )
        pill(
            surf,
            self.fonts,
            "FN",
            PILL_POS["FN"],
            (64, 34),
            "FN" in pressed,
            color_for(layout, profile.get("fn_tap")),
            output_segments(layout, profile.get("fn_tap")),
        )

    def draw(self, surf, snap, profile, settings, sysdata, toasts=()):
        lang = settings.get("language", "uk")
        layout = profile.get("layout", "xbox")
        surf.fill(BG)
        clients = (snap.get("link") or {}).get("clients", [])
        connected = bool(clients)
        text(surf, self.fonts.logo, "PAD LINK", ACCENT, (18, 13))
        if connected:
            client = clients[0]
            rtt = client.get("rtt_ms")
            label = "● %s · %s %s" % (
                client.get("name") or client.get("ip"),
                int(rtt or 0),
                tr(lang, "ms"),
            )
            status_rect = chip(surf, self.fonts.s, label, (160, 13), (27, 83, 55), (125, 240, 165))
        else:
            status_rect = chip(
                surf, self.fonts.s, tr(lang, "waiting"), (160, 13), (78, 52, 37), (255, 195, 105)
            )
        chip(
            surf,
            self.fonts.s,
            LAYOUT_TITLES.get(layout, layout),
            (status_rect.right + 8, 13),
            PANEL2,
            TEXT,
        )
        wifi_icon(surf, (520, 17), sysdata.get("wifi", 0), ACCENT)
        battery_icon(surf, (565, 19), sysdata.get("battery"))
        bat = sysdata.get("battery")
        text(surf, self.fonts.xs, ("--" if bat is None else str(bat)) + "%", DIM, (599, 17))
        pygame.draw.line(surf, (45, 54, 70), (0, 50), (W, 50))

        body = BODY_RECT
        rr(surf, body, (18, 22, 29), 34)
        pygame.draw.rect(surf, (33, 39, 50), body, 1, border_radius=34)
        pressed = set(snap.get("physical", ()))
        for phys in ("L2", "L1", "R1", "R2"):
            self.draw_shoulder(surf, phys, phys in pressed, profile)
        self.draw_dpad(surf, pressed, profile)
        for phys in ("X", "Y", "B", "A"):
            self.draw_face(surf, phys, phys in pressed, profile)
        self.draw_pills(surf, pressed, profile)

        virt = snap.get("virtual") or {}
        mapping = profile.get("map") or {}
        lm = (mapping.get("L3") or {}).get("out")
        rm = (mapping.get("R3") or {}).get("out")
        draw_stick(
            surf,
            self.fonts,
            LEFT_STICK_CENTER,
            output_name(layout, lm),
            virt.get("lx", 0),
            virt.get("ly", 0),
            "L3" in pressed,
        )
        draw_stick(
            surf,
            self.fonts,
            RIGHT_STICK_CENTER,
            output_name(layout, rm),
            virt.get("rx", 0),
            virt.get("ry", 0),
            "R3" in pressed,
        )
        self.draw_center(surf, snap, profile, settings, sysdata, connected)

        pygame.draw.line(surf, (45, 54, 70), (0, 436), (W, 436))
        text(surf, self.fonts.s, tr(lang, "hold_fn_menu"), DIM, (18, 447))
        profile_no = settings.get("active_profile", 1)
        pname = "%s %s" % (tr(lang, "profile"), profile_no)
        text(surf, self.fonts.s, pname, TEXT, (315, 447), center=True)
        rtt = clients[0].get("rtt_ms") if clients else None
        lat = ("--" if rtt is None else "%d" % int(rtt)) + " " + tr(lang, "ms")
        text(surf, self.fonts.s, lat, DIM, (622, 447), midright=True)
        return surf

    def draw_center(self, surf, snap, profile, settings, sysdata, connected):
        lang = settings.get("language", "uk")
        rect = CENTER_PANEL_RECT.copy()
        rr(surf, rect, PANEL, 15)
        virt = snap.get("virtual") or {}
        if not connected:
            text(surf, self.fonts.m, tr(lang, "waiting"), TEXT, (320, 134), center=True)
            ip = sysdata.get("ip", "0.0.0.0")
            text(surf, self.fonts.xl, ip, ACCENT, (320, 183), center=True)
            text(surf, self.fonts.xs, tr(lang, "client_for_pc"), DIM, (320, 222), center=True)
            text(
                surf, self.fonts.s, "http://%s:47980" % ip, (110, 190, 255), (320, 247), center=True
            )
            lines = wrap_text(self.fonts.xs, tr(lang, "vpn_hint"), rect.width - 30)
            y = 281
            for line in lines[:3]:
                text(surf, self.fonts.xs, line, DIM, (320, y), center=True)
                y += 16
            return

        text(surf, self.fonts.m, tr(lang, "pc_receives"), TEXT, (320, 128), center=True)
        active = sorted(virt.get("buttons", []))
        if virt.get("lt"):
            active.append("LT")
        if virt.get("rt"):
            active.append("RT")
        layout = profile.get("layout", "xbox")
        x = rect.x + 12
        y = 153
        row_h = 24
        max_x = rect.right - 12
        for out in active:
            segments = output_segments(layout, out)
            width = rich_width(self.fonts.xs, segments) + 14
            if x + width > max_x:
                x = rect.x + 12
                y += row_h
            if y + row_h > rect.bottom - 48:
                break
            rich_chip(surf, self.fonts.xs, segments, (x, y), PANEL2, TEXT, 7)
            x += width + 6
        if not active and not any(abs(virt.get(k, 0)) > 500 for k in ("lx", "ly", "rx", "ry")):
            text(surf, self.fonts.s, tr(lang, "none"), DIM, (320, 205), center=True)
        self.draw_axis_bars(surf, virt, rect)

    def draw_axis_bars(self, surf, virt, rect):
        y0 = rect.bottom - 38
        columns = (
            ("L X", "lx", rect.x + 15),
            ("L Y", "ly", rect.x + 68),
            ("R X", "rx", rect.x + 121),
            ("R Y", "ry", rect.x + 174),
        )
        for label, key, xpos in columns:
            value = int(virt.get(key, 0) / 32767 * 100)
            text(surf, self.fonts.xs, label, DIM, (xpos, y0 - 15))
            bar = pygame.Rect(xpos, y0, 44, 7)
            rr(surf, bar, (45, 52, 65), 3)
            center = bar.centerx
            half = int((bar.width / 2 - 2) * abs(value) / 100)
            if value >= 0:
                fill = pygame.Rect(center, bar.y + 1, half, bar.height - 2)
            else:
                fill = pygame.Rect(center - half, bar.y + 1, half, bar.height - 2)
            if half:
                rr(surf, fill, ACCENT, 3)
            pygame.draw.line(surf, DIM, (center, bar.y - 1), (center, bar.bottom + 1), 1)
            text(surf, self.fonts.xs, str(value), DIM, (xpos + 22, y0 + 16), center=True)
