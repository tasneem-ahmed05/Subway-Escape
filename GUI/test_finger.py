import unittest
from types import SimpleNamespace

from GUI.finger import IndexFinger


def hand(dx, dy, dz=0, bent=False):
    # Raw camera pixels on a non-square frame, with a fixed knuckle.
    points = [None] * 5
    for step in (0, 1, 2, 1 if bent else 3):
        points.append(SimpleNamespace(x=(320 + step * dx) / 640,
                                      y=(240 + step * dy) / 480,
                                      z=step * dz / 640))
    return SimpleNamespace(landmark=points)


class FingerTest(unittest.TestCase):
    def setUp(self):
        self.control = IndexFinger()

    def read(self, sample):
        return self.control.update(sample, 640, 480)[0]

    def arm(self):
        for _ in range(2):
            self.assertIsNone(self.read(hand(0, -12, bent=True)))
        self.assertTrue(self.control.ready)

    def test_mirrored_actions_and_release(self):
        for dx, dy, action in [(12, 0, "MOVE_LEFT"), (-12, 0, "MOVE_RIGHT"),
                               (0, -12, "JUMP"), (0, 12, "SLIDE")]:
            self.arm()
            self.assertEqual(self.read(hand(dx, dy)), action)
            self.assertIsNone(self.read(hand(dx, dy)))
            self.assertIsNone(self.read(hand(12, 12)))
            self.assertIsNone(self.read(hand(0, -12)))
            self.assertIsNone(self.read(hand(0, -12, bent=True)))
            self.assertIsNone(self.read(hand(dx, dy)))

    def test_ambiguous_input_and_tracking_loss(self):
        self.assertIsNone(self.read(hand(12, 0)))
        self.arm()
        for sample in (hand(12, 11), hand(2, 0, 20), hand(0, 0)):
            self.assertIsNone(self.read(sample))
            self.assertTrue(self.control.ready)
        self.assertIsNone(self.read(None))
        self.assertIsNone(self.read(None))
        self.assertIsNone(self.read(hand(12, 0)))
        self.assertFalse(self.control.ready)

    def test_single_dropped_frame_preserves_latch(self):
        self.arm()
        self.assertIsNone(self.read(None))
        self.assertEqual(self.read(hand(0, 12)), "SLIDE")
        self.assertIsNone(self.read(None))
        self.assertIsNone(self.read(hand(0, 12)))
