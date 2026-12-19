"""Run from the repository root with python -m unittest GUI.test_finger."""
from itertools import product
from types import SimpleNamespace
import unittest

from GUI.finger import HandGesture, recognize


def hand(mask, mirror=1, rotate=False):
    points = [(0, 0, 0), (-1, 1, 0), (-2, 2, 0)]
    points += [(-3, 3, 0), (-4, 4, 0)] if mask[0] else [(-1, 3, 1), (0, 3, 1)]
    for x, raised in zip((-1.5, -.5, .5, 1.5), mask[1:]):
        points += [(x, 4, 0), (x, 5, 0)]
        points += [(x, 6, 0), (x, 7, 0)] if raised else [(x, 5, 1), (x, 4, 1)]
    if rotate:
        points = [(-y, x, z) for x, y, z in points]
    return SimpleNamespace(landmark=[
        SimpleNamespace(x=10 + mirror*x, y=y, z=z) for x, y, z in points
    ])


ACTIONS = {
    (0, 1, 0, 0, 0): "MOVE_RIGHT",
    (0, 1, 1, 0, 0): "MOVE_LEFT",
    (1, 1, 1, 1, 1): "JUMP",
    (0, 0, 0, 0, 0): "SLIDE",
}


class Gestures(unittest.TestCase):
    def test_all_finger_combinations(self):
        for mask in product((0, 1), repeat=5):
            for mirror, rotate in product((-1, 1), (False, True)):
                self.assertEqual(recognize(hand(mask, mirror, rotate))[1], ACTIONS.get(mask))
        self.assertEqual(recognize(None), ("NEUTRAL", None))

    def test_curled_tip_with_shallow_pip_bend(self):
        # A side-on fist can have a shallow estimated ring finger bend.
        fist = hand((0, 0, 0, 0, 0))
        fist.landmark[15].y = 5.85
        fist.landmark[15].z = .53
        self.assertEqual(recognize(fist)[1], "SLIDE")

    def test_direct_transitions_and_holds(self):
        for first, second in product(ACTIONS, repeat=2):
            control = HandGesture()
            frames = [hand(first)] * 6 + [hand(second)] * 6
            actual = [control.update(frame)[0] for frame in frames]
            expected = [None] * 12
            expected[1] = ACTIONS[first]
            if first != second:
                expected[7] = ACTIONS[second]
            self.assertEqual(actual, expected)

    def test_noise_and_release(self):
        control = HandGesture()
        index, two, palm, fist = map(hand, ACTIONS)
        for release in (None, hand((0, 0, 1, 0, 0))):
            frames = [index, index, None, index, index, fist, two, palm,
                      index, index, release, release, index, index]
            actual = [control.update(frame)[0] for frame in frames]
            self.assertEqual(actual, [None, "MOVE_RIGHT"] + [None]*11 + ["MOVE_RIGHT"])
            control = HandGesture()
