import json
import os
import socket
import sys
import tempfile
import time
import types
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "console"))
sys.path.insert(0, os.path.join(ROOT, "pc"))

from padlink.core import Core
from padlink.hw import LABELS, default_hardware
from padlink.mapper import Mapper
from padlink.model import OUTPUTS, default_profile, validate_profile
from padlink.ui.menu import Menu
from padlink.ui.wizard import Wizard
from padlink.ui.app import PadlinkUI
from padlink.ui.glyphs import output_name
from padlink.ui.live import BODY_RECT, CENTER_PANEL_RECT, LiveScreen, control_geometry
from padlink.i18n import STRINGS
from common import padlink_protocol as proto
import padlink_receiver as recv


class PartialSocket:
    def __init__(self, limit=5):
        self.limit = limit
        self.out = bytearray()
        self.closed = False

    def setblocking(self, value):
        pass

    def send(self, data):
        count = min(self.limit, len(data))
        self.out.extend(data[:count])
        return count

    def close(self):
        self.closed = True


class ReworkTest(unittest.TestCase):
    def make_core(self, ui=None):
        return Core(0, ui, default_profile(1), default_hardware(), grab=False, perf=False)

    def test_live_control_geometry_clears_center_panel_and_body(self):
        for name, rect in control_geometry().items():
            self.assertTrue(BODY_RECT.contains(rect), name)
            dx = max(CENTER_PANEL_RECT.left - rect.right, rect.left - CENTER_PANEL_RECT.right, 0)
            dy = max(CENTER_PANEL_RECT.top - rect.bottom, rect.top - CENTER_PANEL_RECT.bottom, 0)
            self.assertGreaterEqual(max(dx, dy), 8, name)

    def test_no_unicode_arrows_in_rendered_labels(self):
        arrows = "←↑→↓"
        values = []
        for lang_strings in STRINGS.values():
            values.extend(lang_strings.values())
        values.extend(LABELS.values())
        for layout in ("xbox", "ps", "nintendo"):
            values.extend(output_name(layout, out) for out in OUTPUTS)
        offenders = [value for value in values if any(ch in value for ch in arrows)]
        self.assertEqual([], offenders)

    def test_select_press_does_not_light_start_pill(self):
        import pygame
        from padlink.ui.theme import Fonts

        if not pygame.font.get_init():
            pygame.font.init()
        surf = pygame.Surface((640, 480))
        live = LiveScreen(Fonts())
        live.draw_pills(surf, {"SELECT"}, default_profile(1))
        self.assertEqual(tuple(surf.get_at((225, 374)))[:3], (60, 170, 255))
        self.assertEqual(tuple(surf.get_at((362, 374)))[:3], (43, 50, 63))

    def test_ndjson_partial_writes_preserve_order_and_edges(self):
        sock = PartialSocket(limit=5)
        core = self.make_core(sock)
        core.send_ui({"type": "edge", "id": "A", "pressed": True})
        core.send_ui({"type": "menu", "t": 1.0})
        for _ in range(80):
            core.flush_ui()
        lines = bytes(sock.out).splitlines()
        decoded = [json.loads(x.decode("utf-8")) for x in lines]
        self.assertEqual([x["type"] for x in decoded], ["edge", "menu"])
        self.assertFalse(core.ui_out)

    def test_backlogged_snap_is_dropped_but_edge_is_not(self):
        sock = PartialSocket(limit=1)
        core = self.make_core(sock)
        core.send_ui({"type": "snap", "n": 1})
        core.send_ui({"type": "snap", "n": 2})
        core.send_ui({"type": "edge", "id": "B", "pressed": True})
        for _ in range(200):
            core.flush_ui()
        decoded = [json.loads(x.decode("utf-8")) for x in bytes(sock.out).splitlines()]
        self.assertEqual([x.get("n") for x in decoded if x["type"] == "snap"], [1])
        self.assertEqual(decoded[-1]["type"], "edge")

    def test_fn_menu_row_edits_fn_tap_not_map(self):
        settings = {"language": "uk", "active_profile": 1}
        profiles = [default_profile(1)]
        menu = Menu(None, settings, profiles, default_hardware(), {}, lambda what: None)
        before = profiles[0]["fn_tap"]
        menu.adjust("btn:FN", 1)
        self.assertNotEqual(profiles[0]["fn_tap"], before)
        self.assertNotIn("FN", profiles[0]["map"])
        menu.detail = {"phys": "FN", "idx": 0}
        self.assertEqual(len(menu.detail_rows("FN")), 1)
        validated = validate_profile(
            {"map": {"FN": {"out": "A", "turbo": 20}}, "fn_tap": "GUIDE"}, 1
        )
        self.assertNotIn("FN", validated["map"])

    def test_turbo_starts_on_when_pressed_in_former_off_phase(self):
        mapper = Mapper(default_profile(1), default_hardware())
        mapper.profile["map"]["A"]["turbo"] = 10
        state = mapper.process({"A"}, {}, now=0.05)
        self.assertIn("B", state["buttons"])

    def test_wizard_b_step_registers_on_short_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            wiz = Wizard(None, default_hardware(), tmp)
            wiz.index = 1
            wiz.ignored = set()
            wiz.raw_edge(0x130, True)
            wiz.edge("B", True)
            wiz.press_times["B"] = time.monotonic() - 0.2
            wiz.edge("B", False)
            self.assertEqual(wiz.index, 2)
            self.assertEqual(wiz.hardware["buttons"]["B"], 0x130)
            self.assertFalse(wiz.cancelled)

    def test_wizard_three_second_hold_cancels(self):
        with tempfile.TemporaryDirectory() as tmp:
            wiz = Wizard(None, default_hardware(), tmp)
            wiz.ignored = set()
            wiz.edge("B", True)
            wiz.press_times["B"] = time.monotonic() - 3.1
            wiz.update({"B"})
            self.assertTrue(wiz.cancelled)
            self.assertTrue(wiz.done)

    def test_screen_idle_timer_ignores_game_input_but_fn_wakes(self):
        ui = object.__new__(PadlinkUI)
        ui.wizard = None
        ui.menu = None
        ui.toasts = []
        ui.screen_sleeping = False
        ui.original_brightness = 80
        ui.settings = {"language": "uk", "screen_off": 30, "brightness": None}
        fixed = time.monotonic() - 10
        ui.last_input = fixed
        ui.handle_message({"type": "edge", "id": "A", "code": 1, "pressed": True})
        self.assertEqual(ui.last_input, fixed)
        ui.handle_message({"type": "edge", "id": "FN", "code": 2, "pressed": True})
        self.assertGreater(ui.last_input, fixed)

    def test_receiver_drains_multiple_datagrams_and_handles_bye(self):
        args = types.SimpleNamespace(
            host=None,
            port=0,
            name="T",
            verbose=False,
            duration=None,
            fake=True,
        )
        receiver = recv.Receiver(args)
        sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sender.bind(("127.0.0.1", 0))
            receiver.console = sender.getsockname()
            receiver.controller = "x360"
            receiver.pad = recv.FakePad()
            dest = ("127.0.0.1", receiver.sock.getsockname()[1])
            first = proto.pack_state(1, 1, 0, 0, 0, 0, 0, 0, 0)
            second = proto.pack_state(2, 2, 0, 0, 0, 0, 0, 0, 0)
            sender.sendto(first, dest)
            sender.sendto(second, dest)
            receiver.drain_socket()
            self.assertEqual(receiver.seq, 2)
            self.assertEqual(receiver.state_count, 2)
            sender.sendto(proto.pack_control(proto.BYE, {}), dest)
            receiver.drain_socket()
            self.assertIsNone(receiver.console)
        finally:
            sender.close()
            receiver.close()

    def test_rtt_uses_echoed_pong_stamp(self):
        core = self.make_core()
        addr = ("127.0.0.1", 12345)
        core.clients[addr] = {"last": 0, "rtt_ms": None, "name": "T"}
        core.transport = types.SimpleNamespace(
            recvfrom=lambda n: (
                proto.PING_STRUCT.pack(proto.MAGIC, proto.VERSION, proto.PONG, 1000),
                addr,
            )
        )
        import padlink.sysinfo as sysinfo

        old = sysinfo.monotonic_us
        sysinfo.monotonic_us = lambda: 3500
        try:
            core.read_net()
        finally:
            sysinfo.monotonic_us = old
        self.assertAlmostEqual(core.clients[addr]["rtt_ms"], 2.5)

    def test_snap_sent_on_change_and_heartbeat_only(self):
        core = self.make_core(types.SimpleNamespace(setblocking=lambda x: None))
        sent = []
        core.send_ui = sent.append
        self.assertTrue(core.send_snap_if_needed(0.0))
        self.assertFalse(core.send_snap_if_needed(0.5))
        self.assertTrue(core.send_snap_if_needed(1.1))
        self.assertEqual(len(sent), 2)
        core.phys_pressed.add("A")
        self.assertTrue(core.send_snap_if_needed(1.2))
        self.assertEqual(len(sent), 3)


if __name__ == "__main__":
    unittest.main()
