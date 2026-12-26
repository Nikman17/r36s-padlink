"""Hot-path input/network core. Must stay pygame-free."""

import errno, json, os, select, socket, struct, subprocess, threading, time

from common import padlink_protocol as proto
from . import hw as hwm
from .mapper import Mapper, clone_neutral
from .transport import UdpTransport
from . import sysinfo

EVENT = struct.Struct("llHHi")


def state_key(s):
    return (
        tuple(sorted(s.get("buttons", ()))),
        int(s.get("lt", 0)),
        int(s.get("rt", 0)),
        int(s.get("lx", 0)),
        int(s.get("ly", 0)),
        int(s.get("rx", 0)),
        int(s.get("ry", 0)),
    )


def public_state(s):
    d = {k: int(s.get(k, 0)) for k in ("lt", "rt", "lx", "ly", "rx", "ry")}
    d["buttons"] = sorted(s.get("buttons", ()))
    return d


class InputPump:
    """Windows cannot select() pipes, so feed input bytes through a socketpair."""

    def __init__(self, fd):
        self.fd = fd
        self.a, self.b = socket.socketpair()
        self.a.setblocking(False)
        self.alive = True
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        while self.alive:
            try:
                data = os.read(self.fd, 4096)
            except OSError:
                break
            if not data:
                break
            try:
                self.b.sendall(data)
            except OSError:
                break
        try:
            self.b.close()
        except OSError:
            pass

    def close(self):
        self.alive = False
        for x in (self.a, self.b):
            try:
                x.close()
            except Exception:
                pass


class Core:
    def __init__(
        self, input_fd, ui_sock, profile, hardware, transport=None, grab=True, clock=None, perf=True
    ):
        self.input_fd = input_fd
        self.ui = ui_sock
        self.profile = profile
        self.hardware = hardware
        self.clock = clock or time.monotonic
        self.mapper = Mapper(profile, hardware, self.clock)
        self.transport = transport or UdpTransport()
        self.grab = grab
        self.perf = perf
        self.running = True
        self.paused = False
        self.seq = 0
        self.clients = {}
        self.rxbuf = b""
        self.uibuf = b""
        self.phys_pressed = set()
        self.axes_raw = {}
        self.pending_keys = {}
        self.pending_axes = {}
        self.fn_down = None
        self.fn_menu_sent = False
        self.pulse_out = None
        self.pulse_until = 0.0
        self.combo_since = None
        self.last_state_key = None
        self.last_change = 0.0
        self.last_send = 0.0
        self.last_ping = 0.0
        self.snap_due = 0.0
        self.ui_out = bytearray()
        self.pps_count = 0
        self.pps = 0
        self.pps_window = self.clock()
        self.rtt_stats = []
        self.old_governor = ""
        self.grabbed = False
        self.pump = None
        self.last_snap_key = None
        self.last_snap_heartbeat = 0.0
        self.press_started = {}

    def setup(self):
        self.sock = self.transport.open()
        if self.ui is not None:
            try:
                self.ui.setblocking(False)
            except Exception:
                pass
        sysinfo.power_save_off()
        if self.perf:
            self.old_governor = sysinfo.get_governor()
            if self.old_governor and self.old_governor != "performance":
                sysinfo.set_governor("performance")
        if self.grab:
            try:
                import fcntl

                fcntl.ioctl(self.input_fd, hwm.EVIOCGRAB, struct.pack("i", 1))
                self.grabbed = True
            except Exception:
                pass
        if os.name == "nt":
            self.pump = InputPump(self.input_fd)

    def cleanup(self):
        try:
            bye = proto.pack_control(proto.BYE, {})
            for addr in list(self.clients):
                self.transport.sendto(bye, addr)
        except Exception:
            pass
        if self.grabbed:
            try:
                import fcntl

                fcntl.ioctl(self.input_fd, hwm.EVIOCGRAB, struct.pack("i", 0))
            except Exception:
                pass
        if self.old_governor:
            sysinfo.set_governor(self.old_governor)
        if self.pump:
            self.pump.close()
        if self.ui is not None:
            try:
                self.ui.close()
            except Exception:
                pass
        self.transport.close()

    def run(self):
        self.setup()
        try:
            while self.running:
                self.loop_once()
        finally:
            self.cleanup()

    def input_socket(self):
        return self.pump.a if self.pump else self.input_fd

    def loop_once(self, timeout=None):
        now = self.clock()
        deadline = now + 0.1
        turbo_next = self.next_turbo_deadline(now)
        for t in (
            self.pulse_until if self.pulse_out else None,
            self.snap_due,
            self.last_ping + 0.5,
            turbo_next,
        ):
            if t and t > now:
                deadline = min(deadline, t)
        if self.clients:
            interval = (
                0.008
                if (self.current_virtual_nonneutral() or now - self.last_change < 0.150)
                else 0.100
            )
            deadline = min(deadline, self.last_send + interval)
        wait = max(0.001, min(0.02, deadline - now))
        if timeout is not None:
            wait = min(wait, timeout)
        fds = [self.transport.sock, self.input_socket()]
        if self.ui is not None:
            fds.insert(1, self.ui)
        wfds = [self.ui] if self.ui is not None and self.ui_out else []
        try:
            rr, ww, _ = select.select(fds, wfds, [], wait)
        except (OSError, ValueError):
            rr = []
            ww = []
        now = self.clock()
        for fd in rr:
            if fd == self.transport.sock:
                self.read_net()
            elif self.ui is not None and fd == self.ui:
                self.read_ui()
            else:
                self.read_input()
        if self.ui is not None and self.ui in ww:
            self.flush_ui()
        self.timers(now)
        if self.ui is not None and self.ui_out:
            self.flush_ui()

    def next_turbo_deadline(self, now):
        best = None
        mapping = self.profile.get("map") or {}
        for phys in self.phys_pressed:
            hz = (mapping.get(phys) or {}).get("turbo", 0)
            if hz:
                step = 1.0 / (hz * 2)
                start = self.mapper.press_times.get(phys, now)
                elapsed = max(0.0, now - start)
                boundary = start + (int(elapsed / step) + 1) * step
                best = boundary if best is None else min(best, boundary)
        return best

    def read_input(self):
        try:
            data = os.read(self.input_fd, 4096) if not self.pump else self.pump.a.recv(4096)
        except (BlockingIOError, InterruptedError):
            return
        except OSError:
            self.running = False
            return
        if not data:
            self.running = False
            return
        self.rxbuf += data
        while len(self.rxbuf) >= EVENT.size:
            raw, self.rxbuf = self.rxbuf[: EVENT.size], self.rxbuf[EVENT.size :]
            try:
                _sec, _usec, typ, code, val = EVENT.unpack(raw)
            except struct.error:
                continue
            self.event(typ, code, val)

    def phys_for_code(self, code):
        buttons = self.hardware.get("buttons", {})
        for phys, c in buttons.items():
            if int(c) == int(code):
                return phys
        return None

    def event(self, typ, code, val):
        now = self.clock()
        if typ == hwm.EV_KEY:
            phys = self.phys_for_code(code)
            if phys is None:
                phys = "RAW_%x" % int(code)
            before = phys in self.phys_pressed
            if val:
                self.phys_pressed.add(phys)
            else:
                self.phys_pressed.discard(phys)
            self.pending_keys[phys] = bool(val)
            if before != bool(val):
                if val:
                    self.press_started[phys] = now
                else:
                    self.press_started.pop(phys, None)
                self.send_ui(
                    {"type": "edge", "id": phys, "code": int(code), "pressed": bool(val), "t": now}
                )
                self.fn_edge(phys, bool(val), now)
        elif typ == hwm.EV_ABS:
            self.axes_raw[code] = int(val)
            self.pending_axes[code] = int(val)
        elif typ == hwm.EV_SYN and code == hwm.SYN_REPORT:
            self.apply_frame(now)

    def fn_edge(self, phys, pressed, now):
        if self.paused:
            return
        if phys == "FN":
            if pressed:
                self.fn_down = now
                self.fn_menu_sent = False
            else:
                dt = now - (self.fn_down if self.fn_down is not None else now)
                if dt < 0.5 and self.profile.get("fn_tap"):
                    self.pulse_out = self.profile.get("fn_tap")
                    self.pulse_until = now + 0.120
                self.fn_down = None
                self.fn_menu_sent = False
        if phys in ("SELECT", "START"):
            if (
                pressed
                and all(x in self.phys_pressed for x in ("SELECT", "START"))
                and self.combo_since is None
            ):
                self.combo_since = now
            if not all(x in self.phys_pressed for x in ("SELECT", "START")):
                self.combo_since = None

    def apply_frame(self, now):
        state = self.mapper.process(self.phys_pressed, self.axes_raw, now)
        if self.pulse_out and now < self.pulse_until:
            out = self.pulse_out
            if out == "LT":
                state["lt"] = 255
            elif out == "RT":
                state["rt"] = 255
            else:
                state["buttons"].add(out)
        if self.paused:
            state = clone_neutral()
        self.virtual = state
        key = state_key(state)
        if key != self.last_state_key:
            self.last_state_key = key
            self.last_change = now
            self.send_state(state)
        self.pending_keys.clear()
        self.pending_axes.clear()

    def current_virtual_nonneutral(self):
        s = getattr(self, "virtual", clone_neutral())
        return bool(
            s.get("buttons")
            or s.get("lt")
            or s.get("rt")
            or s.get("lx")
            or s.get("ly")
            or s.get("rx")
            or s.get("ry")
        )

    def timers(self, now):
        mapping = self.profile.get("map") or {}
        if any((mapping.get(p) or {}).get("turbo") for p in self.phys_pressed):
            self.apply_frame(now)
        if (
            self.fn_down is not None
            and not self.paused
            and not self.fn_menu_sent
            and now - self.fn_down >= 0.8
        ):
            self.fn_menu_sent = True
            self.send_ui({"type": "menu", "t": now})
        if self.combo_since is not None and not self.paused and now - self.combo_since >= 1.5:
            self.combo_since = None
            self.send_ui({"type": "menu", "t": now})
        if self.pulse_out and now >= self.pulse_until:
            self.pulse_out = None
            self.apply_frame(now)
        if now >= self.last_ping + 0.5:
            stamp = sysinfo.monotonic_us()
            pkt = proto.pack_ping(stamp)
            for c in self.clients.values():
                c["ping_stamp"] = stamp
            for addr in list(self.clients):
                self.safe_send(pkt, addr)
            self.last_ping = now
        for addr, c in list(self.clients.items()):
            if now - c.get("last", now) > 3.0:
                del self.clients[addr]
                self.send_ui({"type": "toast", "text": "disconnect"})
        if self.clients:
            interval = (
                0.008
                if (self.current_virtual_nonneutral() or now - self.last_change < 0.150)
                else 0.100
            )
            if now - self.last_send >= interval:
                self.send_state(getattr(self, "virtual", clone_neutral()))
        if now >= self.snap_due:
            self.send_snap_if_needed(now)
            self.snap_due = now + 1 / 60.0
        if now - self.pps_window >= 1.0:
            self.pps = self.pps_count / (now - self.pps_window)
            self.pps_count = 0
            self.pps_window = now

    def safe_send(self, data, addr):
        try:
            self.transport.sendto(data, addr)
            self.pps_count += 1
        except OSError:
            pass

    def controller_id(self):
        from .model import LAYOUT_CONTROLLER

        return proto.CONTROLLER_IDS.get(
            LAYOUT_CONTROLLER.get(self.profile.get("layout", "xbox"), "x360"), 0
        )

    def send_state(self, state, force=False):
        if not self.clients:
            return
        buttons = 0
        for b in state.get("buttons", ()):
            if b in proto.BITS:
                buttons |= 1 << proto.BITS[b]
        pkt = proto.pack_state(
            self.seq,
            buttons,
            state.get("lt", 0),
            state.get("rt", 0),
            state.get("lx", 0),
            state.get("ly", 0),
            state.get("rx", 0),
            state.get("ry", 0),
            self.controller_id(),
        )
        self.seq = (self.seq + 1) & 0xFFFFFFFF
        self.last_send = self.clock()
        for addr in list(self.clients):
            self.safe_send(pkt, addr)

    def welcome_packet(self):
        return proto.pack_control(
            proto.WELCOME,
            {
                "controller": ("ds4" if self.controller_id() else "x360"),
                "layout": self.profile.get("layout", "xbox"),
                "profile": "Profile %s" % self.profile.get("_slot", 1),
                "name": "R36S Pad Link",
            },
        )

    def read_net(self):
        try:
            data, addr = self.transport.recvfrom(4096)
        except (BlockingIOError, InterruptedError):
            return
        except OSError:
            return
        pp = proto.parse_pingpong(data)
        if pp and pp[0] == proto.PONG:
            c = self.clients.get(addr)
            if c:
                sent = pp[1]
                c["rtt_ms"] = max(0.0, (sysinfo.monotonic_us() - sent) / 1000.0)
                c["last"] = self.clock()
                self.rtt_stats.append(c["rtt_ms"])
                self.rtt_stats = self.rtt_stats[-300:]
                wall = time.time()
                if wall - c.get("rtt_log", 0) >= 2.0:
                    c["rtt_log"] = wall
                    print("RTT %s %.2f ms" % (c.get("name") or addr[0], c["rtt_ms"]), flush=True)
            return
        parsed = proto.parse_control(data)
        if not parsed:
            return
        kind, payload = parsed
        now = self.clock()
        if kind == proto.DISCOVER:
            print("DISCOVER from %s" % addr[0], flush=True)
            self.safe_send(
                proto.pack_control(
                    proto.ANNOUNCE,
                    {
                        "name": "R36S Pad Link",
                        "ver": proto.VERSION,
                        "controller": "ds4" if self.controller_id() else "x360",
                        "layout": self.profile.get("layout", "xbox"),
                        "http": proto.HTTP_PORT,
                    },
                ),
                addr,
            )
        elif kind == proto.HELLO:
            new = addr not in self.clients
            c = self.clients.setdefault(
                addr,
                {
                    "name": str(payload.get("name", "PC")),
                    "ip": addr[0],
                    "last": now,
                    "rtt_ms": None,
                    "ping_stamp": 0,
                },
            )
            c.update(
                {"name": str(payload.get("name", c.get("name", "PC"))), "ip": addr[0], "last": now}
            )
            if new:
                self.safe_send(self.welcome_packet(), addr)
                self.send_ui({"type": "toast", "text": "connect"})
        elif kind == proto.BYE:
            self.clients.pop(addr, None)
            self.send_ui({"type": "toast", "text": "disconnect"})

    def announce_config(self):
        pkt = self.welcome_packet()
        for addr in list(self.clients):
            self.safe_send(pkt, addr)

    def read_ui(self):
        try:
            data = self.ui.recv(4096)
        except (BlockingIOError, InterruptedError):
            return
        except OSError:
            self.running = False
            return
        if not data:
            self.running = False
            return
        self.uibuf += data
        while b"\n" in self.uibuf:
            line, self.uibuf = self.uibuf.split(b"\n", 1)
            try:
                msg = json.loads(line.decode("utf-8"))
            except Exception:
                continue
            kind = msg.get("type")
            if kind == "config":
                prof = msg.get("profile")
                if isinstance(prof, dict):
                    self.profile = prof
                    self.mapper.set_profile(prof)
                hard = msg.get("hardware")
                if isinstance(hard, dict):
                    self.hardware = hard
                    self.mapper.set_hardware(hard)
                self.announce_config()
            elif kind == "pause":
                self.paused = bool(msg.get("paused", True))
                self.fn_down = None
                self.combo_since = None
                self.pulse_out = None
                if self.paused:
                    self.virtual = clone_neutral()
                    self.send_state(self.virtual)
            elif kind == "kick":
                target = msg.get("addr")
                for addr in list(self.clients):
                    if target is None or addr[0] == target or list(addr) == target:
                        self.clients.pop(addr, None)
            elif kind == "quit":
                self.running = False
        self.flush_ui()

    def send_ui(self, obj):
        if self.ui is None:
            return
        try:
            data = (json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n").encode(
                "utf-8"
            )
        except Exception:
            return
        # Single FIFO output buffer: lines are never partially written or reordered.
        # Snapshots are expendable when traffic is queued or the cap would be hit.
        if obj.get("type") == "snap" and (self.ui_out or len(self.ui_out) + len(data) > 65536):
            return
        self.ui_out.extend(data)

    def flush_ui(self):
        if self.ui is None or not self.ui_out:
            return
        try:
            sent = self.ui.send(self.ui_out)
            if sent > 0:
                del self.ui_out[:sent]
        except (BlockingIOError, InterruptedError):
            pass
        except OSError:
            self.running = False

    def build_snap(self):
        raw = {str(k): v for k, v in self.axes_raw.items()}
        inv = {v: k for k, v in self.hardware.get("axes", {}).items()}
        norm = {}
        for code, val in self.axes_raw.items():
            name = inv.get(code)
            if name:
                norm[name] = self.mapper.normalize_axes({code: val}).get(name, 0.0)
        virt = public_state(getattr(self, "virtual", clone_neutral()))
        link = {
            "pps": round(self.pps, 1),
            "clients": [
                {"name": c.get("name", ""), "ip": c.get("ip", a[0]), "rtt_ms": c.get("rtt_ms")}
                for a, c in self.clients.items()
            ],
        }
        if self.rtt_stats:
            link["rtt"] = {
                "min": min(self.rtt_stats),
                "avg": sum(self.rtt_stats) / len(self.rtt_stats),
                "max": max(self.rtt_stats),
            }
        return {
            "type": "snap",
            "physical": sorted(self.phys_pressed),
            "raw": raw,
            "norm": norm,
            "virtual": virt,
            "link": link,
        }

    def snap_key(self, snap):
        clients = tuple((c.get("name"), c.get("ip")) for c in snap["link"]["clients"])
        return (
            tuple(snap["physical"]),
            tuple(sorted(snap["raw"].items())),
            tuple(sorted((k, round(v, 4)) for k, v in snap["norm"].items())),
            json.dumps(snap["virtual"], sort_keys=True),
            clients,
        )

    def send_snap_if_needed(self, now, force=False):
        snap = self.build_snap()
        key = self.snap_key(snap)
        heartbeat = now - self.last_snap_heartbeat >= 1.0
        if force or key != self.last_snap_key or heartbeat:
            self.send_ui(snap)
            self.last_snap_key = key
            self.last_snap_heartbeat = now
            return True
        return False

    def send_snap(self):
        return self.send_snap_if_needed(self.clock(), force=True)
