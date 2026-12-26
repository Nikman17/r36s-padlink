"""Pad Link wire protocol v2."""

import json, struct

MAGIC = b"PL"
VERSION = 2
DISCOVER = 0x01
ANNOUNCE = 0x02
HELLO = 0x03
WELCOME = 0x04
BYE = 0x05
STATE = 0x10
PING = 0x20
PONG = 0x21
CONTROL = struct.Struct("<2sBB")
STATE_STRUCT = struct.Struct("<2sBBIHBBhhhhB")
PING_STRUCT = struct.Struct("<2sBBQ")
PORT = 47999
HTTP_PORT = 47980

BIT_NAMES = [
    "A",
    "B",
    "X",
    "Y",
    "LB",
    "RB",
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
]
BITS = {name: i for i, name in enumerate(BIT_NAMES)}
CONTROLLER_IDS = {"x360": 0, "ds4": 1}
CONTROLLER_NAMES = {0: "x360", 1: "ds4"}


def pack_control(kind, payload):
    return CONTROL.pack(MAGIC, VERSION, kind) + json.dumps(
        payload, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def parse_control(data):
    if len(data) < CONTROL.size:
        return None
    magic, ver, kind = CONTROL.unpack(data[: CONTROL.size])
    if magic != MAGIC or ver != VERSION:
        return None
    try:
        payload = (
            json.loads(data[CONTROL.size :].decode("utf-8")) if len(data) > CONTROL.size else {}
        )
    except (UnicodeDecodeError, ValueError):
        payload = {}
    return kind, payload


def pack_state(seq, buttons, lt, rt, lx, ly, rx, ry, controller=0):
    return STATE_STRUCT.pack(
        MAGIC,
        VERSION,
        STATE,
        seq & 0xFFFFFFFF,
        buttons & 0xFFFF,
        int(lt) & 0xFF,
        int(rt) & 0xFF,
        *[max(-32767, min(32767, int(v))) for v in (lx, ly, rx, ry)],
        int(controller),
    )


def parse_state(data):
    if len(data) != STATE_STRUCT.size:
        return None
    magic, ver, kind, seq, buttons, lt, rt, lx, ly, rx, ry, controller = STATE_STRUCT.unpack(data)
    if magic != MAGIC or ver != VERSION or kind != STATE:
        return None
    return {
        "seq": seq,
        "buttons": buttons,
        "lt": lt,
        "rt": rt,
        "lx": lx,
        "ly": ly,
        "rx": rx,
        "ry": ry,
        "controller": controller,
    }


def pack_ping(now_us):
    return PING_STRUCT.pack(MAGIC, VERSION, PING, int(now_us))


def pack_pong(data):
    if len(data) != PING_STRUCT.size:
        return None
    magic, ver, kind, stamp = PING_STRUCT.unpack(data)
    if magic != MAGIC or ver != VERSION or kind != PING:
        return None
    return PING_STRUCT.pack(MAGIC, VERSION, PONG, stamp)


def parse_pingpong(data):
    if len(data) != PING_STRUCT.size:
        return None
    magic, ver, kind, stamp = PING_STRUCT.unpack(data)
    if magic != MAGIC or ver != VERSION or kind not in (PING, PONG):
        return None
    return kind, stamp


def seq_newer(new, old):
    if old is None:
        return True
    return 0 < ((int(new) - int(old)) & 0xFFFFFFFF) < 0x80000000


def neutral_state():
    return {"buttons": 0, "lt": 0, "rt": 0, "lx": 0, "ly": 0, "rx": 0, "ry": 0}
