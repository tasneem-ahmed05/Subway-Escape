import unittest
from itertools import product

from GUI.app import DirectCamera


class DirectControl(unittest.TestCase):
    def test_every_command_requires_neutral_before_any_next_command(self):
        poses = {(-3, 0): "MOVE_RIGHT", (3, 0): "MOVE_LEFT",
                 (0, -3): "SLIDE", (0, 3): "JUMP"}
        for first, second in product(poses, repeat=2):
            with self.subTest(first=first, second=second):
                control = DirectCamera(3, 3)
                frames = [(0, 0), first, first, second, (2, -2), second]
                results = [control.update(frame) for frame in frames]
                self.assertEqual([cmd for cmd, _ in results],
                                 [None, poses[first], None, None, None, poses[second]])
                self.assertEqual([state["ready"] for _, state in results],
                                 [True, False, False, False, True, False])

    def test_chin_motion_during_turn_is_ignored(self):
        control = DirectCamera(3, 3)
        frames = [(0, 0), (-4, 1), (-4, 5), (-4, 1), (0, 2.1), (0, 5),
                  (1, 1), (0, 5)]
        self.assertEqual([control.update(f)[0] for f in frames],
                         [None, "MOVE_RIGHT", None, None, None, None, None, "JUMP"])

    def test_start_and_tracking_gap_require_rest(self):
        control = DirectCamera(3, 3)
        frames = [(3, 0), (0, 0), None, (0, -3), (0, 0), (0, -3)]
        self.assertEqual([control.update(f)[0] for f in frames], [None]*5 + ["SLIDE"])

    def test_custom_sensitivity(self):
        control = DirectCamera(7, 6)
        for pose in [(0, 0), (6, -5)]:
            self.assertIsNone(control.update(pose)[0])
        self.assertEqual(control.update((7, 0))[0], "MOVE_LEFT")
        self.assertIsNone(control.update((0, -6))[0])
        self.assertTrue(control.update((4, -4))[1]["ready"])
        self.assertEqual(control.update((0, -6))[0], "SLIDE")
