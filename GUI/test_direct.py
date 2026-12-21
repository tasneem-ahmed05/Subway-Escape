import unittest

from GUI.app import ClassicCamera, DirectCamera


class ClassicControl(unittest.TestCase):
    def test_first_frame_and_changes(self):
        poses = [(-3, 0), (3, 0), (0, -3), (0, 3)]
        commands = ["MOVE_RIGHT", "MOVE_LEFT", "SLIDE", "JUMP"]
        for start in range(4):
            control = ClassicCamera(3, 3)
            for i in range(start, start + 4):
                command, state = control.update(poses[i % 4])
                self.assertTrue(state["ready"])
                self.assertEqual(command, commands[i % 4])
                self.assertIsNone(control.update(poses[i % 4])[0])

    def test_noise_release_and_tracking_gap(self):
        control = ClassicCamera(3, 3)
        frames = [(2.9, 0), (3, 0), None, (3, 0), (3, -3.2),
                  (2, 0), (3, 0), (1, 0), (3, 0)]
        self.assertEqual([control.update(f)[0] for f in frames],
                         [None, "MOVE_LEFT", None, None, None,
                          None, None, None, "MOVE_LEFT"])

    def test_custom_sensitivity(self):
        control = ClassicCamera(7, 6)
        self.assertIsNone(control.update((6, -5))[0])
        self.assertEqual(control.update((7, 0))[0], "MOVE_LEFT")
        self.assertEqual(control.update((0, -6))[0], "SLIDE")


class DirectControl(unittest.TestCase):
    def test_immediate_actions_and_reversals(self):
        poses = [(-3, 0), (3, 0), (0, -8), (0, 7)]
        commands = ["MOVE_RIGHT", "MOVE_LEFT", "SLIDE", "JUMP"]
        for start in range(4):
            control = DirectCamera()
            for i in range(start, start + 4):
                self.assertEqual(control.update(poses[i % 4])[0], commands[i % 4])
                self.assertIsNone(control.update(poses[i % 4])[0])

    def test_turn_with_secondary_chin_motion(self):
        control = DirectCamera()
        frames = [(-3, 3.2), (-6, 6), (-16, 9), None, (-4, 4.5), (0, 4)]
        self.assertEqual([control.update(f)[0] for f in frames],
                         ["MOVE_RIGHT"] + [None] * 5)
        self.assertEqual(control.update((0, 7))[0], "JUMP")

    def test_no_slide_turn_oscillation(self):
        control = DirectCamera()
        frames = [(12, -13), (11, -9), (8, -9), (-5, -4)]
        self.assertEqual([control.update(f)[0] for f in frames],
                         ["MOVE_LEFT", None, None, "MOVE_RIGHT"])

    def test_rest_and_vertical_release(self):
        control = DirectCamera()
        for f in [(1, -6.6), (2, -7.9), (-1, 4), (0, 6.9)]:
            self.assertEqual(control.update(f)[1]["gesture"], "NEUTRAL")
        self.assertEqual(control.update((1, 8))[0], "JUMP")
        self.assertEqual(control.update((0, 4))[1]["gesture"], "NEUTRAL")
        self.assertIsNone(control.update((0, 8))[0])
        control.update((0, 2))
        self.assertEqual(control.update((0, 8))[0], "JUMP")
