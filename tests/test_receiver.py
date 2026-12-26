import os, sys, unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "pc"))
import padlink_receiver as recv
import vgamepad as vg


class Pad:
    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        def f(*args):
            self.calls.append((name, args))

        return f

    def by(self, name):
        return [x[1] for x in self.calls if x[0] == name]


def state(buttons=0, lt=0, rt=0, lx=0, ly=0, rx=0, ry=0):
    return {"buttons": buttons, "lt": lt, "rt": rt, "lx": lx, "ly": ly, "rx": rx, "ry": ry}


class ReceiverApplyTest(unittest.TestCase):
    def test_x360_apply_full_reset_set_update(self):
        pad = Pad()
        mask = (1 << 0) | (1 << 5) | (1 << 7) | (1 << 11)
        recv.apply_x360(pad, state(mask, lt=200, rt=99, lx=1000, ly=-2000, rx=3, ry=4))
        self.assertEqual(pad.by("reset"), [()])
        self.assertIn((200,), pad.by("left_trigger"))
        self.assertIn((99,), pad.by("right_trigger"))
        self.assertIn((1000, -2000), pad.by("left_joystick"))
        self.assertIn((3, 4), pad.by("right_joystick"))
        self.assertEqual(pad.by("update"), [()])
        pressed = [c[1][0] for c in pad.calls if c[0] == "press_button"]
        for member in (
            vg.XUSB_BUTTON.XUSB_GAMEPAD_A,
            vg.XUSB_BUTTON.XUSB_GAMEPAD_RIGHT_SHOULDER,
            vg.XUSB_BUTTON.XUSB_GAMEPAD_START,
            vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_UP,
        ):
            self.assertIn(member, pressed)

    def test_ds4_apply_inverts_y_and_hats(self):
        pad = Pad()
        mask = (1 << 0) | (1 << 11) | (1 << 13) | (1 << 8) | (1 << 15)
        recv.apply_ds4(pad, state(mask, lt=1, rt=255, lx=32767, ly=32767, rx=-32767, ry=-32767))
        self.assertIn((255, 1), pad.by("left_joystick"))
        self.assertIn((1, 255), pad.by("right_joystick"))
        self.assertIn(
            (vg.DS4_DPAD_DIRECTIONS.DS4_BUTTON_DPAD_NORTHWEST,), pad.by("directional_pad")
        )
        pressed = [c[1][0] for c in pad.calls if c[0] == "press_button"]
        self.assertIn(vg.DS4_BUTTONS.DS4_BUTTON_CROSS, pressed)
        self.assertIn(vg.DS4_BUTTONS.DS4_BUTTON_TRIGGER_LEFT, pressed)
        self.assertIn(vg.DS4_BUTTONS.DS4_BUTTON_TRIGGER_RIGHT, pressed)
        special = [c[1][0] for c in pad.calls if c[0] == "press_special_button"]
        self.assertIn(vg.DS4_SPECIAL_BUTTONS.DS4_SPECIAL_BUTTON_PS, special)
        self.assertIn(vg.DS4_SPECIAL_BUTTONS.DS4_SPECIAL_BUTTON_TOUCHPAD, special)

    def test_ds4_opposite_dpad_cancels(self):
        pad = Pad()
        recv.apply_ds4(pad, state((1 << 11) | (1 << 12) | (1 << 13) | (1 << 14)))
        self.assertIn((vg.DS4_DPAD_DIRECTIONS.DS4_BUTTON_DPAD_NONE,), pad.by("directional_pad"))

    def test_seq_helpers_and_broadcasts(self):
        self.assertIn("255.255.255.255", recv.broadcast_targets())


if __name__ == "__main__":
    unittest.main()
