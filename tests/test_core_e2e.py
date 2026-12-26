import json, os, socket, struct, sys, threading, time, types, unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "console"))
sys.path.insert(0, os.path.join(ROOT, "pc"))
from padlink.core import Core, EVENT
from padlink.model import default_profile
from padlink.hw import default_hardware
from padlink.transport import UdpTransport
from common import padlink_protocol as proto
import padlink_receiver as recv


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class FnLogicTest(unittest.TestCase):
    def make(self):
        c = Clock()
        core = Core(
            0,
            types.SimpleNamespace(setblocking=lambda x: None),
            default_profile(1),
            default_hardware(),
            clock=c,
        )
        core.ui = types.SimpleNamespace(sendall=lambda data: None)
        msgs = []
        core.send_ui = lambda obj: msgs.append(obj)
        return core, c, msgs

    def test_tap_pulse_hold_menu_deadband(self):
        core, c, msgs = self.make()
        core.fn_edge("FN", True, 0.0)
        core.fn_edge("FN", False, 0.4)
        self.assertEqual(core.pulse_out, "GUIDE")
        self.assertAlmostEqual(core.pulse_until, 0.52)
        core, c, msgs = self.make()
        core.fn_edge("FN", True, 0.0)
        c.t = 0.81
        core.timers(c.t)
        self.assertIn({"type": "menu", "t": 0.81}, msgs)
        core, c, msgs = self.make()
        core.fn_edge("FN", True, 0.0)
        core.fn_edge("FN", False, 0.6)
        self.assertIsNone(core.pulse_out)
        self.assertFalse(any(x.get("type") == "menu" for x in msgs))

    def test_select_start_fallback(self):
        core, c, msgs = self.make()
        core.paused = False
        core.phys_pressed.add("SELECT")
        core.fn_edge("SELECT", True, 0.0)
        core.phys_pressed.add("START")
        core.fn_edge("START", True, 0.1)
        c.t = 1.61
        core.timers(c.t)
        self.assertTrue(any(x.get("type") == "menu" for x in msgs))

    def test_pause_disables_fn_logic(self):
        core, c, msgs = self.make()
        core.paused = True
        core.fn_edge("FN", True, 0.0)
        c.t = 2.0
        core.timers(c.t)
        self.assertFalse(any(x.get("type") == "menu" for x in msgs))
        self.assertIsNone(core.pulse_out)


class EndToEndTest(unittest.TestCase):
    def feed(self, w, typ, code, val):
        os.write(w, EVENT.pack(0, 0, typ, code, val))

    def test_localhost_udp_discovery_ping_state_pause(self):
        r, w = os.pipe()
        ui_app, ui_core = socket.socketpair()
        tr = UdpTransport(0)
        profile = default_profile(1)
        hard = default_hardware()
        core = Core(r, ui_core, profile, hard, transport=tr, grab=False, perf=False)
        th = threading.Thread(target=core.run, daemon=True)
        th.start()
        deadline = time.time() + 2
        while not getattr(core, "sock", None) and time.time() < deadline:
            time.sleep(0.01)
        self.assertIsNotNone(getattr(core, "sock", None))
        port = core.sock.getsockname()[1]
        args = types.SimpleNamespace(
            host="127.0.0.1", port=port, name="TEST-PC", verbose=False, duration=None, fake=True
        )
        receiver = recv.Receiver(args)
        states = []
        old_apply = recv.apply_state
        recv.apply_state = lambda pad, st, ctl: (states.append(dict(st)), old_apply(pad, st, ctl))
        try:
            end = time.time() + 3
            while time.time() < end and receiver.controller is None:
                receiver.tick()
                receiver.read_socket()
                time.sleep(0.004)
            self.assertIsNotNone(receiver.console, "receiver did not discover console")
            self.assertEqual(receiver.controller, "x360", "no WELCOME/virtual pad")
            # press printed A (evdev 0x131), which maps to virtual B in xbox layout
            self.feed(w, 1, hard["buttons"]["A"], 1)
            self.feed(w, 0, 0, 0)
            end = time.time() + 1.5
            while time.time() < end and not any(x.get("buttons") & (1 << 1) for x in states):
                receiver.tick()
                receiver.read_socket()
                time.sleep(0.003)
            self.assertTrue(any(x.get("buttons") & (1 << 1) for x in states), "no virtual B STATE")
            # wait for PING/PONG and a measured RTT on the console
            end = time.time() + 2
            while time.time() < end:
                receiver.tick()
                receiver.read_socket()
                time.sleep(0.003)
                if core.clients and any(c.get("rtt_ms") is not None for c in core.clients.values()):
                    break
            self.assertTrue(core.clients)
            rtt = list(core.clients.values())[0].get("rtt_ms")
            self.assertIsNotNone(rtt, "no PING/PONG RTT")
            self.assertLess(rtt, 100)
            # while output is non-neutral the keepalive stream should be fast
            before = len(states)
            end = time.time() + 0.35
            while time.time() < end:
                receiver.tick()
                receiver.read_socket()
                time.sleep(0.002)
            rate = (len(states) - before) / 0.35
            self.assertGreater(rate, 20, "STATE keepalive rate too low: %.1f/s" % rate)
            # menu pause must replace the stream with neutral state
            ui_app.sendall((json.dumps({"type": "pause", "paused": True}) + "\n").encode())
            end = time.time() + 1.5
            while time.time() < end and not (
                states and states[-1].get("buttons") == 0 and states[-1].get("lx") == 0
            ):
                receiver.tick()
                receiver.read_socket()
                time.sleep(0.003)
            self.assertEqual(states[-1]["buttons"], 0)
            self.assertEqual(states[-1]["lx"], 0)
            print("E2E: RTT %.2f ms, STATE rate %.1f/s, states %d" % (rtt, rate, len(states)))
        finally:
            recv.apply_state = old_apply
            try:
                receiver.close()
            except Exception:
                pass
            try:
                ui_app.close()
            except Exception:
                pass
            try:
                os.close(w)
            except Exception:
                pass
            th.join(2)
            try:
                os.close(r)
            except Exception:
                pass
        self.assertFalse(th.is_alive(), "core did not exit on UI EOF")


if __name__ == "__main__":
    unittest.main()
