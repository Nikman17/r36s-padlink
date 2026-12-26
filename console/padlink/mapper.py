"""Physical R36S inputs -> canonical virtual controller state. No pygame."""

import math

NEUTRAL = {"buttons": set(), "lt": 0, "rt": 0, "lx": 0, "ly": 0, "rx": 0, "ry": 0}
FACE = ("A", "B", "X", "Y")


def clone_neutral():
    return {"buttons": set(), "lt": 0, "rt": 0, "lx": 0, "ly": 0, "rx": 0, "ry": 0}


def norm_axis(value, rng):
    mn, rngc, mx = int(rng.get("min", -1800)), int(rng.get("center", 0)), int(rng.get("max", 1800))
    value = int(value)
    if value >= rngc:
        den = max(1, mx - rngc)
        x = (value - rngc) / den
    else:
        den = max(1, rngc - mn)
        x = (value - rngc) / den
    x = max(-1.0, min(1.0, x)) * int(rng.get("sign", 1))
    return x


def curve_value(x, curve):
    if curve == "soft":
        return math.copysign(abs(x) ** 0.65, x)
    if curve == "sharp":
        return math.copysign(abs(x) ** 1.8, x)
    return x


def radial_deadzone(x, y, dz):
    mag = math.hypot(x, y)
    if mag <= dz or mag == 0:
        return 0.0, 0.0
    scale = min(1.0, (mag - dz) / (1.0 - dz)) / mag
    return x * scale, y * scale


def process_stick(x, y, cfg):
    x, y = radial_deadzone(x, y, float(cfg.get("deadzone", 0.08)))
    x = curve_value(x, cfg.get("curve", "linear"))
    y = curve_value(y, cfg.get("curve", "linear"))
    sens = float(cfg.get("sensitivity", 1.0))
    x = max(-1.0, min(1.0, x * sens))
    y = max(-1.0, min(1.0, y * sens))
    if cfg.get("invert_x"):
        x = -x
    if cfg.get("invert_y"):
        y = -y
    return x, y


class Mapper:
    def __init__(self, profile, hardware, clock=None):
        self.profile = profile
        self.hardware = hardware
        self.clock = clock or (lambda: 0.0)
        self.press_times = {}

    def set_profile(self, profile):
        self.profile = profile

    def set_hardware(self, hardware):
        self.hardware = hardware

    def turbo_active(self, phys, now=None, press_started=None):
        ent = (self.profile.get("map") or {}).get(phys) or {}
        hz = ent.get("turbo", 0)
        if not hz:
            return True
        now = self.clock() if now is None else now
        base = now if press_started is None else press_started
        return int(max(0.0, float(now) - float(base)) * hz * 2) % 2 == 0

    def normalize_axes(self, raw):
        axes = self.hardware.get("axes", {})
        ranges = self.hardware.get("ranges", {})
        out = {}
        inv = {v: k for k, v in axes.items()}
        for code, val in raw.items():
            name = inv.get(code)
            if name:
                out[name] = norm_axis(val, ranges.get(name, {}))
        return {
            "lx": out.get("lx", 0.0),
            "ly": out.get("ly", 0.0),
            "rx": out.get("rx", 0.0),
            "ry": out.get("ry", 0.0),
        }

    def process(self, pressed, raw_axes, now=None):
        now = self.clock() if now is None else now
        state = clone_neutral()
        mapping = self.profile.get("map") or {}
        pressed = set(pressed)
        for phys in pressed:
            self.press_times.setdefault(phys, now)
        for phys in list(self.press_times):
            if phys not in pressed:
                del self.press_times[phys]
        # buttons; several physical inputs may feed one output
        for phys in pressed:
            if phys == "FN":
                continue
            ent = mapping.get(phys) or {}
            out = ent.get("out")
            if out and self.turbo_active(phys, now, self.press_times.get(phys, now)):
                if out == "LT":
                    state["lt"] = 255
                elif out == "RT":
                    state["rt"] = 255
                else:
                    state["buttons"].add(out)
        # analog sticks
        n = self.normalize_axes(raw_axes)
        st = self.profile.get("sticks") or {}
        lx, ly = process_stick(n.get("lx", 0.0), n.get("ly", 0.0), st.get("left", {}))
        rx, ry = process_stick(n.get("rx", 0.0), n.get("ry", 0.0), st.get("right", {}))
        if st.get("dpad_to_lstick"):
            lx = -1.0 if "DL" in pressed else 1.0 if "DR" in pressed else 0.0
            ly = 1.0 if "DU" in pressed else -1.0 if "DD" in pressed else 0.0
            for x in ("DPAD_UP", "DPAD_DOWN", "DPAD_LEFT", "DPAD_RIGHT"):
                state["buttons"].discard(x)
        if st.get("swap"):
            lx, ly, rx, ry = rx, ry, lx, ly
        if st.get("lstick_to_dpad"):
            if ly > 0.45:
                state["buttons"].add("DPAD_UP")
            if ly < -0.45:
                state["buttons"].add("DPAD_DOWN")
            if lx < -0.45:
                state["buttons"].add("DPAD_LEFT")
            if lx > 0.45:
                state["buttons"].add("DPAD_RIGHT")
        state["lx"] = int(round(max(-1, min(1, lx)) * 32767))
        state["ly"] = int(round(max(-1, min(1, ly)) * 32767))
        state["rx"] = int(round(max(-1, min(1, rx)) * 32767))
        state["ry"] = int(round(max(-1, min(1, ry)) * 32767))
        return state


def state_wireable(state):
    return {
        "buttons": set(state.get("buttons", ())),
        "lt": int(state.get("lt", 0)),
        "rt": int(state.get("rt", 0)),
        "lx": int(state.get("lx", 0)),
        "ly": int(state.get("ly", 0)),
        "rx": int(state.get("rx", 0)),
        "ry": int(state.get("ry", 0)),
    }
