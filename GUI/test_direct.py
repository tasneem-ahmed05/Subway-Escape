import unittest
from itertools import permutations

from GUI.app import DirectCamera


class DirectControl(unittest.TestCase):
    def test_fast_direction_changes_and_holds(self):
        poses = {(-5, 0): "MOVE_RIGHT", (5, 0): "MOVE_LEFT",
                 (0, -6): "SLIDE", (0, 8): "JUMP"}
        for sequence in permutations(poses):
            control = DirectCamera(5, 8, 6)
            for pose in sequence:
                self.assertIsNone(control.update(pose)[0])
                self.assertEqual(control.update(pose)[0], poses[pose])
                self.assertIsNone(control.update(pose)[0])

    def test_rest_noise_spikes_and_diagonals(self):
        control = DirectCamera(5, 8, 6)
        frames = [(0, 0), (0, 3.1), (0, 3.2), (-4, 1), (-4, 5), (-4, 1),
                  (0, 14), (0, 0), (-10, 0), (0, 0), (6, 9), (6, 9)]
        for frame in frames * 50:
            self.assertIsNone(control.update(frame)[0])

    def test_pitch_during_lane_change(self):
        control = DirectCamera(5, 8, 6)
        frames = [(-7, 2), (-8, 5), (-6, 10), (-5, 11), (-4, 9),
                  (-8, 0), (0, 0), (-8, 0), (-8, 0), (0, 9), (0, 10)]
        self.assertEqual([control.update(f)[0] for f in frames],
                         [None, "MOVE_RIGHT"] + [None] * 8 + ["JUMP"])

    def test_release_and_tracking_gap(self):
        control = DirectCamera(3, 3)
        left = (3, 0)
        frames = [left, None, left, left, (1, 0), (1, 0), left, left,
                  None, left, left, (1, 0), (1, 0), left, left]
        self.assertEqual([control.update(f)[0] for f in frames],
                         [None] * 7 + ["MOVE_LEFT"] + [None] * 6 + ["MOVE_LEFT"])

    def test_custom_sensitivity(self):
        control = DirectCamera(7, 6)
        for pose in [(6, -5), (6, -5), (7, 0)]:
            self.assertIsNone(control.update(pose)[0])
        self.assertEqual(control.update((7, 0))[0], "MOVE_LEFT")
        self.assertIsNone(control.update((0, -6))[0])
        self.assertEqual(control.update((0, -6))[0], "SLIDE")

    def test_first_frame_steering_and_reversal(self):
        control = DirectCamera()
        self.assertEqual(control.update((-3.6, 5), -3.4)[0], "MOVE_RIGHT")
        self.assertIsNone(control.update((-4, 6), -4)[0])
        self.assertEqual(control.update((4, -4), 3.5)[0], "MOVE_LEFT")
        self.assertEqual(control.update((-9, 9), -8)[0], "MOVE_RIGHT")

    def test_disagreement_spikes_and_tilt_do_not_jump(self):
        control = DirectCamera()
        for roll, pitch, eyes in [(0, 0, 0), (9, 0, .1), (0, 0, 0),
                                  (0, 12, 0), (0, 0, 0), (-4, 1, 3),
                                  (1, 10, 5), (1, 10, 5), (0, 0, 0)]:
            self.assertIsNone(control.update((roll, pitch), eyes)[0])

    def test_small_turn_with_chin_motion_only_fires_once(self):
        control = DirectCamera()
        frames = [(-4, 1), (-4, 5), (-4, 1), (-7, 11), (-7, 11)]
        self.assertEqual([control.update(f, f[0])[0] for f in frames],
                         ["MOVE_RIGHT", None, None, None, None])
