"""Small pygame widgets."""

import pygame
from .theme import rr, text, render_text, PANEL, PANEL2, TEXT, DIM, ACCENT
from .glyphs import draw_arrow


ARROW_BOX = 12


def rich_width(font, segments, spacing=4):
    widths = []
    for kind, value in segments:
        widths.append(font.size(value)[0] if kind == "text" else ARROW_BOX)
    return sum(widths) + spacing * max(0, len(widths) - 1)


def rich_label(surf, font, segments, color, pos, center=False, midleft=False, midright=False):
    width = rich_width(font, segments)
    x, cy = pos
    if center:
        x -= width / 2
    elif midright:
        x -= width
    x = int(round(x))
    for index, (kind, value) in enumerate(segments):
        if kind == "text":
            text(surf, font, value, color, (x, cy), midleft=True)
            x += font.size(value)[0]
        else:
            draw_arrow(surf, value, (x + ARROW_BOX // 2, cy), 5, color)
            x += ARROW_BOX
        if index < len(segments) - 1:
            x += 4


def rich_chip(surf, font, segments, pos, color=PANEL2, fg=TEXT, pad=9):
    width = rich_width(font, segments)
    rect = pygame.Rect(pos, (width + pad * 2, font.get_height() + 7))
    rr(surf, rect, color, 9)
    rich_label(surf, font, segments, fg, rect.center, center=True)
    return rect


def chip(surf, font, label, pos, color=PANEL2, fg=TEXT, pad=9):
    im = render_text(font, label, fg)
    r = pygame.Rect(pos, (im.get_width() + pad * 2, font.get_height() + 7))
    rr(surf, r, color, 9)
    text(surf, font, label, fg, r.center, center=True)
    return r


def progress(surf, rect, frac, color):
    rr(surf, rect, (48, 55, 68), 5)
    frac = max(0, min(1, frac))
    if frac > 0:
        rr(surf, (rect[0], rect[1], int(rect[2] * frac), rect[3]), color, 5)


def row(surf, fonts, label, value, rect, selected=False, disabled=False):
    c = (54, 70, 91) if selected else PANEL
    rr(surf, rect, c, 8)
    fg = DIM if disabled else TEXT
    box = pygame.Rect(rect)
    text(surf, fonts.s, label, fg, (box.x + 12, box.centery), midleft=True)
    text(
        surf,
        fonts.s,
        value,
        DIM if disabled else ACCENT,
        (box.right - 12, box.centery),
        midright=True,
    )


def toast_stack(surf, fonts, toasts):
    y = 418
    for msg, _t in toasts[-3:]:
        chip(surf, fonts.s, msg, (18, y), (35, 44, 59), TEXT)
        y -= 32
