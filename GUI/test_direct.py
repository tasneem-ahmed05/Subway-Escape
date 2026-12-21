import unittest

from GUI.app import DirectCamera


class DirectControl(unittest.TestCase):
    def test_first_frame_and_changes(self):
        poses = [(-3, 0), (3, 0), (0, -3), (0, 3)]
        commands = ["MOVE_RIGHT", "MOVE_LEFT", "SLIDE", "JUMP"]
        for start in range(4):
            control = DirectCamera(3, 3)
            for i in range(start, start + 4):
                command, state = control.update(poses[i % 4])
                self.assertTrue(state["ready"])
                self.assertEqual(command, commands[i % 4])
                self.assertIsNone(control.update(poses[i % 4])[0])

    def test_noise_release_and_tracking_gap(self):
        control = DirectCamera(3, 3)
        frames = [(2.9, 0), (3, 0), None, (3, 0), (3, -3.2),
                  (2, 0), (3, 0), (1, 0), (3, 0)]
        self.assertEqual([control.update(f)[0] for f in frames],
                         [None, "MOVE_LEFT", None, None, None,
                          None, None, None, "MOVE_LEFT"])

    def test_custom_sensitivity(self):
        control = DirectCamera(7, 6)
        self.assertIsNone(control.update((6, -5))[0])
        self.assertEqual(control.update((7, 0))[0], "MOVE_LEFT")
        self.assertEqual(control.update((0, -6))[0], "SLIDE")
