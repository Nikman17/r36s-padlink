"""Visual theme and font loading (upstream pygame 2.5 compatible)."""

import os, pygame

W, H = 640, 480
BG = (13, 16, 22)
PANEL = (24, 29, 39)
PANEL2 = (31, 38, 51)
TEXT = (235, 239, 245)
DIM = (145, 154, 169)
ACCENT = (60, 170, 255)
GREEN = (60, 176, 67)
RED = (224, 60, 49)
BLUE = (47, 125, 225)
YELLOW = (242, 194, 0)
NIN_RED = (230, 0, 18)
PS_CROSS = (125, 167, 217)
PS_CIRCLE = (224, 90, 90)
PS_SQUARE = (217, 140, 201)
PS_TRI = (63, 191, 159)
XBOX_COLORS = {"A": GREEN, "B": RED, "X": BLUE, "Y": YELLOW}
PS_COLORS = {"A": PS_CROSS, "B": PS_CIRCLE, "X": PS_SQUARE, "Y": PS_TRI}


def font_path(bold=False):
    name = "LiberationSans-%s.ttf" % ("Bold" if bold else "Regular")
    bundled = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "tools", "fonts")
    )
    port = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "fonts")
    )
    bases = [
        "/usr/share/fonts/liberation",
        os.environ.get("PADLINK_FONT_DIR", ""),
        port,
        bundled,
    ]
    for base in bases:
        if not base:
            continue
        path = os.path.join(base, name)
        if os.path.exists(path):
            return path
    return None


class Fonts:
    def __init__(self):
        if not pygame.font.get_init():
            pygame.font.init()

        def make(size, bold=False):
            p = font_path(bold)
            try:
                return (
                    pygame.font.Font(p, size)
                    if p
                    else pygame.font.SysFont("arial", size, bold=bold)
                )
            except Exception:
                return pygame.font.SysFont(None, size, bold=bold)

        self.xs = make(13)
        self.s = make(16)
        self.m = make(19)
        self.l = make(25, True)
        self.xl = make(36, True)
        self.logo = make(21, True)


def rr(surf, rect, color, radius=10, width=0):
    pygame.draw.rect(surf, color, pygame.Rect(rect), width, border_radius=radius)


_TEXT_CACHE = {}


def render_text(font, value, color):
    key = (id(font), str(value), tuple(color))
    im = _TEXT_CACHE.get(key)
    if im is None:
        if len(_TEXT_CACHE) > 700:
            _TEXT_CACHE.clear()
        im = font.render(str(value), True, color)
        _TEXT_CACHE[key] = im
    return im


_CAP_HEIGHTS = {}


def cap_height(font):
    key = id(font)
    value = _CAP_HEIGHTS.get(key)
    if value is None:
        try:
            metric = font.metrics("H")[0]
            value = metric[3] if metric else font.get_height() // 2
        except Exception:
            value = font.get_height() // 2
        _CAP_HEIGHTS[key] = value
    return value


def optical_top(font, cy):
    return int(round(cy - font.get_ascent() + cap_height(font) / 2))


def text(surf, font, value, color, pos, center=False, midleft=False, midright=False):
    im = render_text(font, value, color)
    r = im.get_rect()
    if center or midleft or midright:
        r.top = optical_top(font, pos[1])
        if center:
            r.centerx = pos[0]
        elif midleft:
            r.left = pos[0]
        else:
            r.right = pos[0]
    else:
        r.topleft = pos
    surf.blit(im, r)
    return r


def alpha_color(c, a=255):
    return (c[0], c[1], c[2], a)


def wrap_text(font, value, width):
    lines = []
    for raw in str(value).split("\n"):
        words = raw.split()
        if not words:
            lines.append("")
            continue
        line = words[0]
        for word in words[1:]:
            trial = line + " " + word
            if font.size(trial)[0] <= width:
                line = trial
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return lines
