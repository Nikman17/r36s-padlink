#!/usr/bin/env python3
"""Pad Link receiver for Windows/Linux. Discovers an R36S console and drives vgamepad."""
import argparse, os, select, socket, struct, sys, time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
try:
    from common import padlink_protocol as proto
except ImportError:
    import padlink_protocol as proto
try:
    import vgamepad as vg
except Exception:
    vg = None


def bitset(mask):
    return {name for name, i in proto.BITS.items() if mask & (1 << i)}


XUSB_MAP = {
    "A": "XUSB_GAMEPAD_A",
    "B": "XUSB_GAMEPAD_B",
    "X": "XUSB_GAMEPAD_X",
    "Y": "XUSB_GAMEPAD_Y",
    "LB": "XUSB_GAMEPAD_LEFT_SHOULDER",
    "RB": "XUSB_GAMEPAD_RIGHT_SHOULDER",
    "BACK": "XUSB_GAMEPAD_BACK",
    "START": "XUSB_GAMEPAD_START",
    "GUIDE": "XUSB_GAMEPAD_GUIDE",
    "L3": "XUSB_GAMEPAD_LEFT_THUMB",
    "R3": "XUSB_GAMEPAD_RIGHT_THUMB",
    "DPAD_UP": "XUSB_GAMEPAD_DPAD_UP",
    "DPAD_DOWN": "XUSB_GAMEPAD_DPAD_DOWN",
    "DPAD_LEFT": "XUSB_GAMEPAD_DPAD_LEFT",
    "DPAD_RIGHT": "XUSB_GAMEPAD_DPAD_RIGHT",
}
DS4_MAP = {
    "A": "DS4_BUTTON_CROSS",
    "B": "DS4_BUTTON_CIRCLE",
    "X": "DS4_BUTTON_SQUARE",
    "Y": "DS4_BUTTON_TRIANGLE",
    "LB": "DS4_BUTTON_SHOULDER_LEFT",
    "RB": "DS4_BUTTON_SHOULDER_RIGHT",
    "LT": "DS4_BUTTON_TRIGGER_LEFT",
    "RT": "DS4_BUTTON_TRIGGER_RIGHT",
    "BACK": "DS4_BUTTON_SHARE",
    "START": "DS4_BUTTON_OPTIONS",
    "L3": "DS4_BUTTON_THUMB_LEFT",
    "R3": "DS4_BUTTON_THUMB_RIGHT",
}


def _enum(enum, name):
    if hasattr(enum, "__members__"):
        return enum.__members__[name]
    return getattr(enum, name)


def apply_x360(pad, st):
    pad.reset()
    buttons = bitset(st["buttons"]) if isinstance(st, dict) else set()
    for name, member in XUSB_MAP.items():
        if name in buttons:
            pad.press_button(_enum(vg.XUSB_BUTTON, member))
    pad.left_trigger(int(st.get("lt", 0)))
    pad.right_trigger(int(st.get("rt", 0)))
    pad.left_joystick(int(st.get("lx", 0)), int(st.get("ly", 0)))
    pad.right_joystick(int(st.get("rx", 0)), int(st.get("ry", 0)))
    pad.update()


def dpad_direction(buttons):
    up = "DPAD_UP" in buttons
    down = "DPAD_DOWN" in buttons
    left = "DPAD_LEFT" in buttons
    right = "DPAD_RIGHT" in buttons
    if up and down:
        up = down = False
    if left and right:
        left = right = False
    key = (up, right, down, left)
    table = {
        (0, 0, 0, 0): "DS4_BUTTON_DPAD_NONE",
        (1, 0, 0, 0): "DS4_BUTTON_DPAD_NORTH",
        (1, 1, 0, 0): "DS4_BUTTON_DPAD_NORTHEAST",
        (0, 1, 0, 0): "DS4_BUTTON_DPAD_EAST",
        (0, 1, 1, 0): "DS4_BUTTON_DPAD_SOUTHEAST",
        (0, 0, 1, 0): "DS4_BUTTON_DPAD_SOUTH",
        (0, 0, 1, 1): "DS4_BUTTON_DPAD_SOUTHWEST",
        (0, 0, 0, 1): "DS4_BUTTON_DPAD_WEST",
        (1, 0, 0, 1): "DS4_BUTTON_DPAD_NORTHWEST",
    }
    return _enum(vg.DS4_DPAD_DIRECTIONS, table[key])


def apply_ds4(pad, st):
    pad.reset()
    buttons = bitset(st["buttons"])
    for name, member in DS4_MAP.items():
        if (
            name in buttons
            or (name == "LT" and st.get("lt", 0) > 0)
            or (name == "RT" and st.get("rt", 0) > 0)
        ):
            pad.press_button(_enum(vg.DS4_BUTTONS, member))
    if "GUIDE" in buttons:
        pad.press_special_button(_enum(vg.DS4_SPECIAL_BUTTONS, "DS4_SPECIAL_BUTTON_PS"))
    if "TOUCHPAD" in buttons:
        pad.press_special_button(_enum(vg.DS4_SPECIAL_BUTTONS, "DS4_SPECIAL_BUTTON_TOUCHPAD"))
    pad.directional_pad(dpad_direction(buttons))
    pad.left_trigger(int(st.get("lt", 0)))
    pad.right_trigger(int(st.get("rt", 0)))
    lx = 128 + round(int(st.get("lx", 0)) / 32767 * 127)
    ly = 128 - round(int(st.get("ly", 0)) / 32767 * 127)
    rx = 128 + round(int(st.get("rx", 0)) / 32767 * 127)
    ry = 128 - round(int(st.get("ry", 0)) / 32767 * 127)
    pad.left_joystick(int(lx), int(ly))
    pad.right_joystick(int(rx), int(ry))
    pad.update()


def apply_state(pad, st, controller):
    if controller == "ds4":
        return apply_ds4(pad, st)
    return apply_x360(pad, st)


class FakePad:
    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        def f(*args):
            self.calls.append((name, args))

        return f


def local_ipv4s():
    out = []
    try:
        for fam, _, _, _, addr in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = addr[0]
            if not ip.startswith("127.") and ip not in out:
                out.append(ip)
    except Exception:
        pass
    return out


def broadcast_targets():
    vals = ["255.255.255.255"]
    for ip in local_ipv4s():
        parts = ip.split(".")
        if len(parts) == 4:
            x = ".".join(parts[:3] + ["255"])
            if x not in vals:
                vals.append(x)
    return vals


class Receiver:
    def __init__(self, args, vgmod=None):
        self.args = args
        self.vg = vgmod if vgmod is not None else vg
        self.name = args.name or socket.gethostname()
        self.running = True
        self.seq = None
        self.last_state = 0.0
        self.console = None
        self.controller = None
        self.pad = None
        self.announced = []
        self.neutral_sent = False
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        self.sock.bind(("", 0))
        self.sock.setblocking(False)
        self.last_discover = 0.0
        self.last_hello = 0.0
        self.discover_start = time.monotonic()
        self.hints_printed = False
        self.state_count = 0
        self.state_first = 0.0
        self.state_last = 0.0

    def log(self, *a):
        try:
            print(*a, flush=True)
        except UnicodeEncodeError:
            print(*[str(x).encode("ascii", "replace").decode("ascii") for x in a], flush=True)

    def discover(self):
        pkt = proto.pack_control(proto.DISCOVER, {"name": self.name, "ver": proto.VERSION})
        if self.args.host:
            try:
                self.sock.sendto(pkt, (self.args.host, self.args.port))
            except OSError:
                pass
        else:
            for ip in broadcast_targets():
                try:
                    self.sock.sendto(pkt, (ip, self.args.port))
                except OSError:
                    pass
        self.last_discover = time.monotonic()

    def make_pad(self, controller):
        if self.args.fake:
            self.log("Fake virtual pad:", controller)
            return FakePad()
        if self.vg is None:
            raise RuntimeError("vgamepad is not installed")
        cls = self.vg.VDS4Gamepad if controller == "ds4" else self.vg.VX360Gamepad
        pad = cls()
        self.log("Virtual gamepad created:", controller)
        return pad

    def handle_control(self, data, addr):
        parsed = proto.parse_control(data)
        if not parsed:
            return False
        kind, payload = parsed
        now = time.monotonic()
        if kind == proto.ANNOUNCE:
            entry = (addr, payload)
            is_new = addr not in [x[0] for x in self.announced]
            if is_new:
                self.announced.append(entry)
            if is_new and self.console is not None:
                self.log("Additional console:", addr[0])
            if self.console is None:
                self.console = addr
                self.seq = None
                self.log(
                    "Discovered %s at %s (%s layout, HTTP %s)"
                    % (
                        payload.get("name", "console"),
                        addr[0],
                        payload.get("layout", "?"),
                        payload.get("http", proto.HTTP_PORT),
                    )
                )
                if len(self.announced) > 1:
                    self.log("Other consoles:", ", ".join(x[0][0] for x in self.announced[1:]))
            return True
        if kind == proto.WELCOME and self.console and addr == self.console:
            ctl = (
                "ds4"
                if payload.get("controller") == 1 or payload.get("controller") == "ds4"
                else "x360"
            )
            if ctl != self.controller:
                self.pad = self.make_pad(ctl)
                self.controller = ctl
                self.log(
                    "WELCOME: %s / layout %s / profile %s"
                    % (ctl, payload.get("layout"), payload.get("profile"))
                )
            self.seq = None
            return True
        if kind == proto.BYE and self.console and addr == self.console:
            self.log("Console sent BYE; rediscovering")
            self.neutral()
            self.console = None
            self.seq = None
            self.last_state = 0.0
            self.neutral_sent = False
            self.discover_start = time.monotonic()
            self.last_discover = 0.0
            return True
        return False

    def neutral(self):
        if self.pad and self.controller:
            apply_state(
                self.pad,
                {"buttons": 0, "lt": 0, "rt": 0, "lx": 0, "ly": 0, "rx": 0, "ry": 0},
                self.controller,
            )
            if self.args.verbose:
                self.log("No STATE for 0.5 s - neutral report")

    def tick(self):
        now = time.monotonic()
        if self.console is None and now - self.last_discover >= 1.0:
            self.discover()
        if self.console and now - self.last_hello >= 1.0:
            try:
                self.sock.sendto(
                    proto.pack_control(proto.HELLO, {"name": self.name, "os": sys.platform}),
                    self.console,
                )
            except OSError:
                pass
            self.last_hello = now
        if self.console is None and now - self.discover_start > 10 and not self.hints_printed:
            self.hints_printed = True
            self.log(
                "Discovery failed. Hints: use the same Wi-Fi network; disable VPN/NordLayer; "
                "check guest-network isolation; or use --host <IP shown on the console>."
            )
        if self.console and self.last_state and now - self.last_state > 1.0:
            self.seq = None
        if (
            self.console
            and self.last_state
            and now - self.last_state > 0.5
            and not self.neutral_sent
        ):
            self.neutral()
            self.neutral_sent = True
        if self.console and self.last_state and now - self.last_state > 3.0:
            self.log("Console lost; rediscovering")
            self.console = None
            self.seq = None
            self.last_state = 0
            self.neutral_sent = False
            self.discover_start = now

    def handle_packet(self, data, addr):
        if len(data) < 4 or data[:2] != proto.MAGIC:
            return
        typ = data[3]
        if typ in (proto.DISCOVER, proto.ANNOUNCE, proto.HELLO, proto.WELCOME, proto.BYE):
            self.handle_control(data, addr)
            return
        if typ == proto.PING:
            pp = proto.parse_pingpong(data)
            if pp and self.console and addr == self.console:
                pong = proto.pack_pong(data)
                if pong:
                    try:
                        self.sock.sendto(pong, addr)
                    except OSError:
                        pass
            return
        if typ == proto.STATE:
            st = proto.parse_state(data)
            if st and self.console and addr == self.console:
                if proto.seq_newer(st["seq"], self.seq):
                    self.seq = st["seq"]
                    self.last_state = time.monotonic()
                    self.neutral_sent = False
                    ctl = "ds4" if st.get("controller") == 1 else "x360"
                    if ctl != self.controller:
                        self.pad = self.make_pad(ctl)
                        self.controller = ctl
                    if self.pad:
                        now = time.monotonic()
                        self.state_count += 1
                        self.state_first = self.state_first or now
                        self.state_last = now
                        apply_state(self.pad, st, self.controller)
                        if self.args.verbose:
                            self.log(
                                "STATE seq=%s buttons=%04x rate-active" % (st["seq"], st["buttons"])
                            )

    def read_socket(self):
        try:
            data, addr = self.sock.recvfrom(4096)
        except (BlockingIOError, InterruptedError, OSError):
            return False
        self.handle_packet(data, addr)
        return True

    def drain_socket(self):
        while self.read_socket():
            pass

    def next_timeout(self):
        now = time.monotonic()
        deadlines = []
        if self.console is None:
            deadlines.append(self.last_discover + 1.0)
        else:
            deadlines.append(self.last_hello + 1.0)
            if self.last_state:
                deadlines.extend(
                    (self.last_state + 0.5, self.last_state + 1.0, self.last_state + 3.0)
                )
        if self.args.duration:
            deadlines.append(now + 0.05)
        wait = min(deadlines) - now if deadlines else 0.1
        return max(0.0, min(1.0, wait))

    def close(self):
        if self.state_count > 1:
            rate = (self.state_count - 1) / max(0.001, self.state_last - self.state_first)
            self.log("STATE keepalive rate: %.1f/s (%d packets)" % (rate, self.state_count))
        if self.console:
            try:
                self.sock.sendto(proto.pack_control(proto.BYE, {}), self.console)
            except OSError:
                pass
        if self.pad and self.controller:
            try:
                apply_state(
                    self.pad,
                    {"buttons": 0, "lt": 0, "rt": 0, "lx": 0, "ly": 0, "rx": 0, "ry": 0},
                    self.controller,
                )
            except Exception:
                pass
        try:
            self.sock.close()
        except OSError:
            pass

    def run(self):
        start = time.monotonic()
        self.log("Pad Link Receiver - discovering console on UDP", self.args.port)
        try:
            while self.running:
                self.tick()
                try:
                    readable, _w, _e = select.select([self.sock], [], [], self.next_timeout())
                except (OSError, ValueError):
                    readable = []
                if readable:
                    self.drain_socket()
                if self.args.duration and time.monotonic() - start >= self.args.duration:
                    break
        except KeyboardInterrupt:
            self.log("Interrupted")
        finally:
            self.close()


def set_high_priority():
    if os.name != "nt":
        return
    try:
        import ctypes

        ctypes.windll.kernel32.SetPriorityClass(
            ctypes.windll.kernel32.GetCurrentProcess(), 0x00000080
        )
    except Exception:
        pass


def vigem_help(exc):
    print("ViGEmBus driver is missing or not working:", exc)
    print("Install ViGEmBus, then the receiver will retry.")
    if getattr(sys, "frozen", False):
        msi = os.path.join(
            getattr(sys, "_MEIPASS", os.path.dirname(sys.executable)),
            "vgamepad",
            "win",
            "vigem",
            "install",
            "x64",
            "ViGEmBusSetup_x64.msi",
        )
        if os.path.exists(msi):
            try:
                ans = input("Install ViGEmBus driver now? [Y/n] ").strip().lower()
            except EOFError:
                ans = "n"
            if ans in ("", "y", "yes"):
                os.system('msiexec /i "%s"' % msi)
                print("Retrying receiver startup...")
                return True


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="Pad Link Receiver")
    ap.add_argument("--host")
    ap.add_argument("--port", type=int, default=proto.PORT)
    ap.add_argument("--name")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--duration", type=float)
    ap.add_argument("--fake", action="store_true")
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    set_high_priority()
    try:
        Receiver(args).run()
        return 0
    except Exception as e:
        if not args.fake and vigem_help(e):
            try:
                Receiver(args).run()
                return 0
            except Exception as e2:
                print("Retry failed:", e2)
        elif args.fake:
            print(e)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
