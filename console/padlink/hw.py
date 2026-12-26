"""R36S physical input definitions."""

PHYS = [
    "A",
    "B",
    "X",
    "Y",
    "L1",
    "R1",
    "L2",
    "R2",
    "SELECT",
    "START",
    "L3",
    "R3",
    "DU",
    "DD",
    "DL",
    "DR",
    "FN",
]
LABELS = {
    "A": "A",
    "B": "B",
    "X": "X",
    "Y": "Y",
    "L1": "L1",
    "R1": "R1",
    "L2": "L2",
    "R2": "R2",
    "SELECT": "SELECT",
    "START": "START",
    "L3": "L3",
    "R3": "R3",
    "DU": "D-pad Up",
    "DD": "D-pad Down",
    "DL": "D-pad Left",
    "DR": "D-pad Right",
    "FN": "FN",
}
DEFAULT_CODES = {
    "A": 0x131,
    "B": 0x130,
    "X": 0x133,
    "Y": 0x134,
    "L1": 0x136,
    "R1": 0x137,
    "L2": 0x138,
    "R2": 0x139,
    "SELECT": 0x2C0,
    "START": 0x2C1,
    "L3": 0x2C2,
    "R3": 0x2C3,
    "FN": 0x2C4,
    "DU": 0x220,
    "DD": 0x221,
    "DL": 0x222,
    "DR": 0x223,
}
AXES = {"lx": 0, "ly": 1, "rx": 3, "ry": 4}
EVIOCGRAB = 0x40044590
EV_KEY = 1
EV_ABS = 3
EV_SYN = 0
SYN_REPORT = 0


def default_hardware():
    return {
        "version": 1,
        "buttons": dict(DEFAULT_CODES),
        "axes": dict(AXES),
        "ranges": {k: {"min": -1800, "center": 0, "max": 1800, "sign": 1} for k in AXES},
    }


def find_gamepad_device(proc_path="/proc/bus/input/devices"):
    candidates = []
    try:
        name = ""
        with open(proc_path, encoding="utf-8", errors="replace") as f:
            for raw in f:
                line = raw.strip()
                if line.startswith("N: Name="):
                    name = line[8:].strip('"')
                elif line.startswith("H: Handlers="):
                    events = [x for x in line[12:].split() if x.startswith("event")]
                    if events:
                        candidates.append((name, "/dev/input/" + events[0]))
                elif not line:
                    name = ""
    except OSError:
        pass
    for name, path in candidates:
        if "gamepad" in name.lower():
            return path
    if candidates:
        return candidates[0][1]
    return "/dev/input/event2"


def read_axis_ranges(fd):
    out = {}
    try:
        import fcntl

        for name, code in AXES.items():
            buf = bytearray(24)
            ioc = (2 << 30) | (24 << 16) | (ord("E") << 8) | (0x40 + code)
            fcntl.ioctl(fd, ioc, buf, True)
            import struct

            val, minimum, maximum, fuzz, flat, res = struct.unpack("iiiiii", bytes(buf))
            if maximum > minimum:
                out[name] = {
                    "min": minimum,
                    "center": (minimum + maximum) // 2,
                    "max": maximum,
                    "sign": 1,
                }
    except Exception:
        pass
    return out
