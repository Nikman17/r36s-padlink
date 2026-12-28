import json, os, sys, tempfile, unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "console"))
from common import padlink_protocol as proto
from padlink.model import (
    default_profile,
    apply_layout_defaults,
    validate_settings,
    validate_profile,
)
from padlink.mapper import Mapper, process_stick
from padlink.hw import default_hardware


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class ProtocolTest(unittest.TestCase):
    def test_control_state_roundtrip(self):
        pkt = proto.pack_control(proto.HELLO, {"name": "ПК", "os": "win"})
        kind, payload = proto.parse_control(pkt)
        self.assertEqual(kind, proto.HELLO)
        self.assertEqual(payload["name"], "ПК")
        st = {
            "seq": 123,
            "buttons": 0x8255,
            "lt": 200,
            "rt": 100,
            "lx": -32767,
            "ly": 32767,
            "rx": 1,
            "ry": -2,
            "controller": 1,
        }
        out = proto.parse_state(proto.pack_state(**st))
        self.assertEqual(out, st)
        ping = proto.pack_ping(123456)
        self.assertEqual(proto.parse_pingpong(ping), (proto.PING, 123456))
        self.assertEqual(proto.parse_pingpong(proto.pack_pong(ping)), (proto.PONG, 123456))

    def test_seq_serial_wrap(self):
        self.assertTrue(proto.seq_newer(1, 0))
        self.assertTrue(proto.seq_newer(0, 0xFFFFFFFF))
        self.assertFalse(proto.seq_newer(0xFFFFFFFF, 0))
        self.assertFalse(proto.seq_newer(5, 5))


class MapperTest(unittest.TestCase):
    def mapper(self, layout="xbox"):
        p = default_profile(1)
        apply_layout_defaults(p, layout)
        c = Clock()
        return Mapper(p, default_hardware(), c), p, c

    def test_layout_defaults(self):
        m, p, c = self.mapper("xbox")
        self.assertEqual(m.process({"B"}, {}).get("buttons"), {"A"})
        self.assertEqual(m.process({"A"}, {}).get("buttons"), {"B"})
        self.assertEqual(m.process({"Y"}, {}).get("buttons"), {"X"})
        self.assertEqual(m.process({"X"}, {}).get("buttons"), {"Y"})
        m, p, c = self.mapper("ps")
        self.assertEqual(m.process({"B"}, {}).get("buttons"), {"A"})
        self.assertEqual(m.process({"A"}, {}).get("buttons"), {"B"})
        m, p, c = self.mapper("nintendo")
        for x in "ABXY":
            self.assertEqual(m.process({x}, {}).get("buttons"), {x})

    def test_remap_and_many_to_one(self):
        m, p, c = self.mapper()
        p["map"]["A"]["out"] = "X"
        p["map"]["B"]["out"] = "X"
        self.assertEqual(m.process({"A", "B"}, {}).get("buttons"), {"X"})
        p["map"]["L1"]["out"] = None
        self.assertNotIn("LB", m.process({"L1"}, {}).get("buttons"))

    def test_turbo_timing(self):
        m, p, c = self.mapper()
        p["map"]["A"]["turbo"] = 10
        c.t = 0.0
        self.assertIn("B", m.process({"A"}, {}, 0.0).get("buttons"))
        c.t = 0.05
        self.assertNotIn("B", m.process({"A"}, {}, 0.05).get("buttons"))
        c.t = 0.10
        self.assertIn("B", m.process({"A"}, {}, 0.10).get("buttons"))

    def test_stick_processing(self):
        m, p, c = self.mapper()
        hw = default_hardware()
        axes = {hw["axes"]["lx"]: 1800, hw["axes"]["ly"]: 0}
        st = m.process(set(), axes)
        self.assertEqual((st["lx"], st["ly"]), (32767, 0))
        st = m.process(set(), {hw["axes"]["ly"]: 1800})
        self.assertEqual(st["ly"], 32767)
        p["sticks"]["left"]["invert_x"] = True
        p["sticks"]["left"]["invert_y"] = True
        st = m.process(set(), axes)
        self.assertEqual((st["lx"], st["ly"]), (-32767, 0))

    def test_deadzone_curve_sensitivity_swap(self):
        x, y = process_stick(0.05, 0.0, {"deadzone": 0.1, "sensitivity": 1.0, "curve": "linear"})
        self.assertEqual((x, y), (0.0, 0.0))
        x, y = process_stick(0.5, 0.0, {"deadzone": 0.0, "sensitivity": 2.0, "curve": "linear"})
        self.assertEqual(x, 1.0)
        soft = process_stick(0.25, 0, {"deadzone": 0, "sensitivity": 1, "curve": "soft"})[0]
        sharp = process_stick(0.25, 0, {"deadzone": 0, "sensitivity": 1, "curve": "sharp"})[0]
        self.assertGreater(soft, 0.25)
        self.assertLess(sharp, 0.25)
        m, p, c = self.mapper()
        hw = default_hardware()
        p["sticks"]["swap"] = True
        st = m.process(set(), {hw["axes"]["rx"]: 1800, hw["axes"]["ry"]: 0})
        self.assertEqual((st["lx"], st["ly"]), (32767, 0))

    def test_dpad_stick_conversions(self):
        m, p, c = self.mapper()
        p["sticks"]["dpad_to_lstick"] = True
        st = m.process({"DU", "DR"}, {})
        self.assertEqual((st["lx"], st["ly"]), (32767, 32767))
        self.assertFalse(st["buttons"])
        p["sticks"]["dpad_to_lstick"] = False
        p["sticks"]["lstick_to_dpad"] = True
        hw = default_hardware()
        st = m.process(set(), {hw["axes"]["lx"]: 1800, hw["axes"]["ly"]: 1800})
        self.assertIn("DPAD_RIGHT", st["buttons"])
        self.assertIn("DPAD_UP", st["buttons"])


class ValidationTest(unittest.TestCase):
    def test_settings_and_profile_validation(self):
        s = validate_settings(
            {
                "language": "xx",
                "active_profile": 99,
                "brightness": 500,
                "screen_off": 31,
                "perf": 0,
                "http": 1,
            }
        )
        self.assertEqual(
            (
                s["language"],
                s["active_profile"],
                s["brightness"],
                s["screen_off"],
                s["perf"],
                s["http"],
            ),
            ("en", 4, 100, 0, False, True),
        )
        p = validate_profile(
            {
                "layout": "nintendo",
                "map": {"A": {"out": "BAD", "turbo": 11}, "B": "X"},
                "fn_tap": "TOUCHPAD",
            },
            2,
        )
        self.assertEqual(p["layout"], "nintendo")
        self.assertIsNone(p["map"]["A"]["out"])
        self.assertEqual(p["map"]["A"]["turbo"], 0)
        self.assertEqual(p["map"]["B"]["out"], "X")  # saved custom remaps survive validation
        self.assertEqual(p["fn_tap"], "TOUCHPAD")

    def test_atomic_settings_io_and_bad_json_fallback(self):
        from padlink.model import atomic_write_json, load_json, default_settings, validate_settings

        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "settings.json")
            data = default_settings()
            data["language"] = "en"
            atomic_write_json(path, data)
            self.assertEqual(load_json(path, {}, validate_settings)["language"], "en")
            with open(path, "w", encoding="utf-8") as f:
                f.write("{bad json")
            self.assertEqual(
                load_json(path, default_settings(), validate_settings), default_settings()
            )

    def test_i18n_key_parity(self):
        from padlink.i18n import STRINGS

        self.assertEqual(set(STRINGS["uk"]), set(STRINGS["en"]))


if __name__ == "__main__":
    unittest.main()
