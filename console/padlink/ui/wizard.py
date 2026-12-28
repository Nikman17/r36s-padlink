"""Hardware calibration wizard."""

import copy
import os
import time

import pygame

from .theme import TEXT, DIM, ACCENT, rr, text, wrap_text
from .widgets import progress
from ..i18n import tr, physical_label
from .. import hw as hwm
from ..model import atomic_write_json


class Wizard:
    def __init__(self, fonts, hardware, home, lang="en"):
        self.fonts = fonts
        self.hardware = copy.deepcopy(hardware)
        self.home = home
        self.lang = lang
        self.buttons = list(hwm.PHYS)
        self.stage = "buttons"
        self.index = 0
        self.step_started = time.monotonic()
        self.done = False
        self.cancelled = False
        self.axes0 = {}
        self.rest0 = {}
        self.latest_raw = {}
        self.axis_steps = []
        self.axis_index = 0
        self.rotate_start = 0.0
        self.axis_seen = {}
        self.press_times = {}
        self.pending_code = {}
        self.ignored = None

    def timeout_reset(self):
        self.step_started = time.monotonic()
        self.press_times.clear()
        self.pending_code.clear()

    def current_button(self):
        return self.buttons[min(self.index, len(self.buttons) - 1)]

    def current_label(self):
        if self.stage == "buttons":
            return tr(self.lang, "wizard_press").format(
                name=physical_label(self.lang, self.current_button())
            )
        if self.stage == "axes":
            side, direction = self.axis_steps[self.axis_index]
            key = "wizard_push_up" if direction == "up" else "wizard_push_right"
            stick = tr(self.lang, "left_stick" if side == "left" else "right_stick")
            return tr(self.lang, key).format(stick=stick)
        return tr(self.lang, "wizard_rotate")

    def begin_axes(self):
        self.stage = "axes"
        self.axis_steps = [
            ("left", "up"),
            ("left", "right"),
            ("right", "up"),
            ("right", "right"),
        ]
        self.axis_index = 0
        self.timeout_reset()

    def advance_button(self):
        self.index += 1
        self.timeout_reset()
        if self.index >= len(self.buttons):
            self.begin_axes()

    def raw_edge(self, code, pressed):
        if pressed:
            self.pending_raw_code = int(code)

    def edge(self, phys, pressed):
        now = time.monotonic()
        if self.ignored is None:
            return
        if phys in self.ignored:
            return
        if pressed:
            self.press_times[phys] = now
            if hasattr(self, "pending_raw_code"):
                self.pending_code[phys] = self.pending_raw_code
            return
        started = self.press_times.pop(phys, None)
        if started is None or self.stage != "buttons":
            return
        held = now - started
        if held < 1.5:
            code = self.pending_code.pop(phys, None)
            if code is not None:
                self.hardware.setdefault("buttons", {})[self.current_button()] = int(code)
            self.advance_button()
        else:
            self.pending_code.pop(phys, None)

    def axes(self, raw):
        now = time.monotonic()
        raw = {int(k): int(v) for k, v in (raw or {}).items()}
        self.latest_raw = dict(raw)
        if not self.axes0 and raw:
            self.axes0 = dict(raw)
            self.rest0 = dict(raw)
        if self.stage == "axes" and self.axis_steps:
            side, direction = self.axis_steps[self.axis_index]
            prefix = "l" if side == "left" else "r"
            best = None
            for code, val in raw.items():
                delta = int(val) - int(self.axes0.get(code, val))
                if best is None or abs(delta) > abs(best[1]):
                    best = (code, delta)
            if best and abs(best[1]) > 250:
                axis = "x" if direction == "right" else "y"
                name = prefix + axis
                sign = 1 if best[1] > 0 else -1
                self.hardware.setdefault("axes", {})[name] = int(best[0])
                rng = self.hardware.setdefault("ranges", {}).setdefault(
                    name, {"min": -1800, "center": 0, "max": 1800, "sign": 1}
                )
                rng["sign"] = sign
                self.axis_index += 1
                self.axes0 = dict(raw)
                self.timeout_reset()
                if self.axis_index >= len(self.axis_steps):
                    self.stage = "rotate"
                    self.rotate_start = now
                    self.axis_seen = {}
        elif self.stage == "rotate":
            inverse = {v: k for k, v in self.hardware.get("axes", {}).items()}
            for code, val in raw.items():
                name = inverse.get(code)
                if not name:
                    continue
                cur = self.axis_seen.setdefault(name, {"min": int(val), "max": int(val)})
                cur["min"] = min(cur["min"], int(val))
                cur["max"] = max(cur["max"], int(val))
            if now - self.rotate_start >= 5:
                rest = self.rest0 or self.axes0
                centers = {
                    name: int(rest.get(code, 0))
                    for name, code in self.hardware.get("axes", {}).items()
                }
                for name, mm in self.axis_seen.items():
                    rng = self.hardware.setdefault("ranges", {}).setdefault(name, {})
                    rng["min"] = mm["min"]
                    rng["max"] = mm["max"]
                    rng["center"] = centers.get(name, (mm["min"] + mm["max"]) // 2)
                self.save()
                self.done = True

    def update(self, pressed):
        now = time.monotonic()
        if self.ignored is None:
            self.ignored = set(pressed)
        self.ignored = {p for p in self.ignored if p in pressed}
        for phys in pressed:
            if phys not in self.ignored and phys not in self.press_times:
                self.press_times[phys] = now
        for phys, started in list(self.press_times.items()):
            if phys in pressed and now - started >= 3.0:
                self.cancelled = True
                self.done = True
                return
        limit = 5 if self.stage == "rotate" else 15
        if now - self.step_started <= limit:
            return
        if self.stage == "buttons":
            self.advance_button()
        elif self.stage == "axes":
            self.axis_index += 1
            self.timeout_reset()
            if self.axis_index >= len(self.axis_steps):
                self.stage = "rotate"
                self.rotate_start = now

    def save(self):
        atomic_write_json(os.path.join(self.home, "hardware.json"), self.hardware)

    def draw_mini_controller(self, surf):
        base_x, base_y = 320, 315
        body = pygame.Rect(base_x - 135, base_y - 45, 270, 96)
        rr(surf, body, (29, 34, 44), 28)
        pygame.draw.rect(surf, (65, 75, 93), body, 1, border_radius=28)
        current = self.current_button() if self.stage == "buttons" else None
        if self.stage == "axes":
            side = self.axis_steps[self.axis_index][0]
            current = "L3" if side == "left" else "R3"
        positions = {
            "DU": (base_x - 105, base_y - 28),
            "DD": (base_x - 105, base_y + 2),
            "DL": (base_x - 120, base_y - 13),
            "DR": (base_x - 90, base_y - 13),
            "L3": (base_x - 105, base_y + 34),
            "X": (base_x + 105, base_y - 28),
            "B": (base_x + 105, base_y + 2),
            "Y": (base_x + 90, base_y - 13),
            "A": (base_x + 120, base_y - 13),
            "R3": (base_x + 105, base_y + 34),
            "SELECT": (base_x - 28, base_y + 31),
            "FN": (base_x, base_y + 31),
            "START": (base_x + 28, base_y + 31),
            "L1": (base_x - 82, base_y - 43),
            "L2": (base_x - 116, base_y - 43),
            "R1": (base_x + 82, base_y - 43),
            "R2": (base_x + 116, base_y - 43),
        }
        for phys, pos in positions.items():
            active = phys == current
            color = ACCENT if active else (55, 62, 76)
            if phys in ("L3", "R3"):
                pygame.draw.circle(surf, color, pos, 11, 0 if active else 1)
            elif phys in ("DU", "DD", "DL", "DR"):
                pygame.draw.rect(
                    surf,
                    color,
                    (pos[0] - 7, pos[1] - 7, 14, 14),
                    0 if active else 1,
                    border_radius=3,
                )
            else:
                pygame.draw.circle(surf, color, pos, 7, 0 if active else 1)

    def live_stick_point(self):
        if self.stage != "axes":
            return None
        side = self.axis_steps[self.axis_index][0]
        prefix = "l" if side == "left" else "r"
        axes = self.hardware.get("axes", {})
        ranges = self.hardware.get("ranges", {})
        vals = []
        for name in (prefix + "x", prefix + "y"):
            code = axes.get(name)
            rng = ranges.get(name, {})
            center = int(rng.get("center", 0))
            raw = int(self.latest_raw.get(code, center)) if code is not None else center
            span = max(
                1,
                max(
                    abs(int(rng.get("max", 1800)) - center),
                    abs(center - int(rng.get("min", -1800))),
                ),
            )
            vals.append(max(-1.0, min(1.0, (raw - center) / span)))
        return vals

    def draw(self, surf):
        lang = self.lang
        shade = pygame.Surface((640, 480), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 172))
        surf.blit(shade, (0, 0))
        panel = pygame.Rect(70, 82, 500, 330)
        rr(surf, panel, (20, 25, 34), 18)
        pygame.draw.rect(surf, (70, 84, 105), panel, 1, border_radius=18)
        text(surf, self.fonts.l, tr(lang, "calibration"), TEXT, (320, 112), center=True)
        label_lines = wrap_text(self.fonts.m, self.current_label(), 440)
        y = 153
        for line in label_lines[:2]:
            text(surf, self.fonts.m, line, ACCENT, (320, y), center=True)
            y += 25
        if self.stage == "buttons":
            text(surf, self.fonts.s, "%d / 17" % (self.index + 1), DIM, (320, 204), center=True)
        elif self.stage == "axes":
            point = self.live_stick_point()
            cx, cy = 320, 220
            pygame.draw.circle(surf, (52, 59, 73), (cx, cy), 25, 1)
            if point:
                pygame.draw.circle(
                    surf,
                    ACCENT,
                    (int(cx + point[0] * 19), int(cy - point[1] * 19)),
                    6,
                )
        elif self.stage == "rotate":
            left = max(0, 5 - (time.monotonic() - self.rotate_start))
            text(surf, self.fonts.xl, str(int(left) + 1), ACCENT, (320, 210), center=True)
        limit = 5 if self.stage == "rotate" else 15
        elapsed = time.monotonic() - self.step_started
        progress(surf, (150, 254, 340, 8), 1 - elapsed / limit, ACCENT)
        self.draw_mini_controller(surf)
        max_hold = 0.0
        now = time.monotonic()
        for started in self.press_times.values():
            max_hold = max(max_hold, now - started)
        progress(surf, (190, 374, 260, 7), max_hold / 3.0, (224, 90, 70))
        hint = tr(lang, "wizard_cancel")
        lines = wrap_text(self.fonts.xs, hint, 430)
        for i, line in enumerate(lines[:2]):
            text(surf, self.fonts.xs, line, DIM, (320, 389 + i * 15), center=True)
