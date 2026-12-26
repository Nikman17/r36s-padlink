"""Controller output names and vector glyphs."""

import pygame
from pygame import gfxdraw
from .theme import PS_CROSS, PS_CIRCLE, PS_SQUARE, PS_TRI

NAMES = {
    "xbox": {
        "LT": "LT",
        "RT": "RT",
        "LB": "LB",
        "RB": "RB",
        "BACK": "View",
        "START": "Menu",
        "GUIDE": "Xbox",
        "L3": "LS",
        "R3": "RS",
        "TOUCHPAD": "Touch",
    },
    "ps": {
        "A": "Cross",
        "B": "Circle",
        "X": "Square",
        "Y": "Triangle",
        "LB": "L1",
        "RB": "R1",
        "LT": "L2",
        "RT": "R2",
        "BACK": "Share",
        "START": "Options",
        "GUIDE": "PS",
        "L3": "L3",
        "R3": "R3",
        "TOUCHPAD": "Touchpad",
    },
    "nintendo": {
        "LB": "L",
        "RB": "R",
        "LT": "ZL",
        "RT": "ZR",
        "BACK": "−",
        "START": "+",
        "GUIDE": "Home",
        "L3": "LS",
        "R3": "RS",
        "TOUCHPAD": "Touch",
    },
}


def output_name(layout, out):
    if not out:
        return "—"
    pretty = {
        "DPAD_UP": "D-pad Up",
        "DPAD_DOWN": "D-pad Down",
        "DPAD_LEFT": "D-pad Left",
        "DPAD_RIGHT": "D-pad Right",
    }
    if out in pretty:
        return pretty[out]
    return NAMES.get(layout, {}).get(out, out)


def draw_arrow(surf, direction, center, size, color):
    cx, cy = center
    if direction in ("left", -1):
        points = [(cx + size, cy - size), (cx + size, cy + size), (cx - size, cy)]
    elif direction in ("right", 1):
        points = [(cx - size, cy - size), (cx - size, cy + size), (cx + size, cy)]
    elif direction == "up":
        points = [(cx, cy - size), (cx - size, cy + size), (cx + size, cy + size)]
    else:
        points = [(cx, cy + size), (cx - size, cy - size), (cx + size, cy - size)]
    points = [(int(x), int(y)) for x, y in points]
    gfxdraw.filled_polygon(surf, points, color)
    gfxdraw.aapolygon(surf, points, color)


def output_segments(layout, out):
    arrows = {
        "DPAD_UP": "up",
        "DPAD_DOWN": "down",
        "DPAD_LEFT": "left",
        "DPAD_RIGHT": "right",
    }
    if out in arrows:
        return [("text", "D-pad"), ("arrow", arrows[out])]
    return [("text", output_name(layout, out))]


def face_shape(surf, layout, out, center, radius, pressed=False):
    x, y = center
    bright = (255, 255, 255) if pressed else None
    if layout == "ps":
        col = bright or {"A": PS_CROSS, "B": PS_CIRCLE, "X": PS_SQUARE, "Y": PS_TRI}.get(
            out, (230, 230, 230)
        )
        if out == "A":
            pygame.draw.line(surf, col, (x - 7, y - 7), (x + 7, y + 7), 3)
            pygame.draw.line(surf, col, (x + 7, y - 7), (x - 7, y + 7), 3)
        elif out == "B":
            gfxdraw.aacircle(surf, x, y, 8, col)
            gfxdraw.aacircle(surf, x, y, 7, col)
        elif out == "X":
            pygame.draw.rect(surf, col, (x - 7, y - 7, 14, 14), 3, border_radius=2)
        elif out == "Y":
            pygame.draw.polygon(surf, col, [(x, y - 10), (x - 9, y + 7), (x + 9, y + 7)], 3)
        else:
            pygame.draw.circle(surf, col, center, radius, 1)
    elif layout == "nintendo":
        pygame.draw.circle(surf, (44, 47, 54), center, radius)
        pygame.draw.circle(surf, (230, 0, 18), center, radius, 1)
    else:
        pygame.draw.circle(surf, (35, 38, 45), center, radius)
        pygame.draw.circle(surf, (120, 130, 145), center, radius, 1)


def wifi_icon(surf, pos, bars, color):
    x, y = pos
    for i in range(4):
        h = 4 + i * 3
        c = color if i < bars else (65, 72, 84)
        pygame.draw.rect(surf, c, (x + i * 7, y + 14 - h, 5, h), border_radius=1)


def battery_icon(surf, pos, pct, charging=False):
    x, y = pos
    col = (110, 220, 120) if pct is not None and pct > 25 else (230, 90, 70)
    pygame.draw.rect(surf, (150, 158, 170), (x, y, 28, 13), 1, border_radius=3)
    pygame.draw.rect(surf, (150, 158, 170), (x + 29, y + 4, 3, 5))
    if pct is not None:
        pygame.draw.rect(surf, col, (x + 2, y + 2, max(1, int(24 * pct / 100)), 9), border_radius=2)
