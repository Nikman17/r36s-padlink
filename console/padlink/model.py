"""Persistent settings, profiles and hardware configuration."""

import copy, json, os

OUTPUTS = [
    "A",
    "B",
    "X",
    "Y",
    "LB",
    "RB",
    "LT",
    "RT",
    "BACK",
    "START",
    "GUIDE",
    "L3",
    "R3",
    "DPAD_UP",
    "DPAD_DOWN",
    "DPAD_LEFT",
    "DPAD_RIGHT",
    "TOUCHPAD",
    None,
]
FACES = {
    "xbox": {"B": "A", "A": "B", "Y": "X", "X": "Y"},
    "ps": {"B": "A", "A": "B", "Y": "X", "X": "Y"},
    "nintendo": {"A": "A", "B": "B", "X": "X", "Y": "Y"},
}
LAYOUT_CONTROLLER = {"xbox": "x360", "ps": "ds4", "nintendo": "x360"}
BASE_MAP = {
    "L1": "LB",
    "R1": "RB",
    "L2": "LT",
    "R2": "RT",
    "SELECT": "BACK",
    "START": "START",
    "L3": "L3",
    "R3": "R3",
    "DU": "DPAD_UP",
    "DD": "DPAD_DOWN",
    "DL": "DPAD_LEFT",
    "DR": "DPAD_RIGHT",
}


def default_profile(n=1):
    sticks = {
        "deadzone": 0.08,
        "sensitivity": 1.0,
        "curve": "linear",
        "invert_x": False,
        "invert_y": False,
    }
    p = {
        "name": ("Профіль %d" % n),
        "layout": "xbox",
        "fn_tap": "GUIDE",
        "map": {},
        "sticks": {
            "left": dict(sticks),
            "right": dict(sticks),
            "swap": False,
            "dpad_to_lstick": False,
            "lstick_to_dpad": False,
        },
    }
    apply_layout_defaults(p, "xbox")
    return p


def apply_layout_defaults(profile, layout):
    profile["layout"] = layout if layout in FACES else "xbox"
    for phys, out in FACES[profile["layout"]].items():
        profile["map"][phys] = {"out": out, "turbo": 0}
    for phys, out in BASE_MAP.items():
        profile["map"].setdefault(phys, {"out": out, "turbo": 0})
    return profile


def validate_output(x):
    return x if x in OUTPUTS else None


def validate_stick(s):
    d = {
        "deadzone": 0.08,
        "sensitivity": 1.0,
        "curve": "linear",
        "invert_x": False,
        "invert_y": False,
    }
    if not isinstance(s, dict):
        return d
    try:
        d["deadzone"] = max(0.0, min(0.30, float(s.get("deadzone", d["deadzone"]))))
    except Exception:
        pass
    try:
        d["sensitivity"] = max(0.5, min(2.0, float(s.get("sensitivity", 1.0))))
    except Exception:
        pass
    if s.get("curve") in ("linear", "soft", "sharp"):
        d["curve"] = s["curve"]
    d["invert_x"] = bool(s.get("invert_x", False))
    d["invert_y"] = bool(s.get("invert_y", False))
    return d


def validate_profile(data, n=1):
    p = default_profile(n)
    if isinstance(data, dict):
        p["name"] = str(data.get("name", p["name"]))[:40]
        apply_layout_defaults(p, data.get("layout") if data.get("layout") in FACES else p["layout"])
        if isinstance(data.get("map"), dict):
            for phys, ent in data["map"].items():
                if isinstance(ent, dict):
                    turbo = ent.get("turbo", 0)
                    if turbo not in (0, 5, 10, 15, 20):
                        turbo = 0
                    p["map"][str(phys)] = {"out": validate_output(ent.get("out")), "turbo": turbo}
                elif ent in OUTPUTS:
                    p["map"][str(phys)] = {"out": ent, "turbo": 0}
        p["map"].pop("FN", None)
        if data.get("fn_tap") in OUTPUTS:
            p["fn_tap"] = data["fn_tap"]
        st = data.get("sticks") if isinstance(data.get("sticks"), dict) else {}
        p["sticks"] = {
            "left": validate_stick(st.get("left")),
            "right": validate_stick(st.get("right")),
            "swap": bool(st.get("swap", False)),
            "dpad_to_lstick": bool(st.get("dpad_to_lstick", False)),
            "lstick_to_dpad": bool(st.get("lstick_to_dpad", False)),
        }
    p["map"].pop("FN", None)
    return p


def default_settings():
    return {
        "version": 1,
        "language": "en",
        "active_profile": 1,
        "brightness": None,
        "screen_off": 0,
        "perf": True,
        "http": True,
    }


def validate_settings(data):
    s = default_settings()
    if isinstance(data, dict):
        if data.get("language") in ("uk", "en"):
            s["language"] = data["language"]
        try:
            s["active_profile"] = max(1, min(4, int(data.get("active_profile", 1))))
        except Exception:
            pass
        try:
            s["brightness"] = (
                None
                if data.get("brightness") is None
                else max(10, min(100, int(data.get("brightness", 80))))
            )
        except Exception:
            pass
        if data.get("screen_off") in (0, 30, 60, 180):
            s["screen_off"] = int(data["screen_off"])
        s["perf"] = bool(data.get("perf", True))
        s["http"] = bool(data.get("http", True))
    return s


def atomic_write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def load_json(path, default, validator=None):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = copy.deepcopy(default)
    return validator(data) if validator else data


def load_all(home):
    os.makedirs(home, exist_ok=True)
    settings = load_json(os.path.join(home, "settings.json"), default_settings(), validate_settings)
    raw = load_json(os.path.join(home, "profiles.json"), {}, None)
    if isinstance(raw, dict) and "profiles" in raw:
        raw = raw.get("profiles")
    profiles = [
        validate_profile((raw or {}).get(str(i)) if isinstance(raw, dict) else None, i)
        for i in range(1, 5)
    ]
    from .hw import default_hardware

    hw = load_json(os.path.join(home, "hardware.json"), default_hardware(), validate_hardware)
    return settings, profiles, hw


def save_all(home, settings, profiles, hardware):
    atomic_write_json(os.path.join(home, "settings.json"), settings)
    atomic_write_json(
        os.path.join(home, "profiles.json"), {str(i): p for i, p in enumerate(profiles, 1)}
    )
    atomic_write_json(os.path.join(home, "hardware.json"), hardware)


def validate_hardware(data):
    from .hw import default_hardware, PHYS, AXES

    h = default_hardware()
    if not isinstance(data, dict):
        return h
    if isinstance(data.get("buttons"), dict):
        for k in PHYS:
            try:
                h["buttons"][k] = int(data["buttons"].get(k, h["buttons"][k]))
            except Exception:
                pass
    if isinstance(data.get("axes"), dict):
        for k in AXES:
            try:
                h["axes"][k] = int(data["axes"].get(k, h["axes"][k]))
            except Exception:
                pass
    if isinstance(data.get("ranges"), dict):
        for k in AXES:
            r = data["ranges"].get(k)
            if isinstance(r, dict):
                try:
                    mn = int(r.get("min", h["ranges"][k]["min"]))
                    mx = int(r.get("max", h["ranges"][k]["max"]))
                    ce = int(r.get("center", (mn + mx) // 2))
                    if mx > mn:
                        h["ranges"][k] = {
                            "min": mn,
                            "center": ce,
                            "max": mx,
                            "sign": (-1 if int(r.get("sign", h["ranges"][k]["sign"])) < 0 else 1),
                        }
                except Exception:
                    pass
    return h
