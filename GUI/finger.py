"""Static poses from MediaPipe Hands' metric 3D landmarks."""
from contextlib import contextmanager
from math import dist

POSES = {
    # Thumb, index, middle, ring, pinky
    (False, True, False, False, False): ("Index", "MOVE_RIGHT"),
    (False, True, True, False, False): ("Index + middle", "MOVE_LEFT"),
    (True,) * 5: ("Open palm", "JUMP"),
    (False,) * 5: ("Closed fist", "SLIDE"),
}
NEUTRAL = ("NEUTRAL", None)


def angle_cos(a, b, c):
    ab, bc = dist(a, b), dist(b, c)
    if not ab or not bc:
        return float("nan")
    return (ab * ab + bc * bc - dist(a, c) ** 2) / (2 * ab * bc)


def finger_state(wrist, base, pip, dip, tip):
    # Require both joints to be straight and the tip beyond the knuckle.
    # Leave partially curled fingers unclassified during transitions.
    bend = angle_cos(base, pip, dip)
    reach = dist(wrist, tip) - dist(wrist, pip)
    if bend < -.82 and angle_cos(pip, dip, tip) < -.75 and reach > .5 * dist(pip, tip):
        return True
    if (bend > -.80 and reach < .25 * dist(pip, tip)) or (bend > -.92 and reach < 0):
        return False
    return None


def recognize(hand):
    if hand is None or len(hand.landmark) != 21:
        return NEUTRAL
    p = [(v.x, v.y, v.z) for v in hand.landmark]
    width = dist(p[5], p[17])
    if not width:
        return NEUTRAL
    # Thumb opposition differs from finger curl. Check separation from
    # the far edge of the hand even when the folded thumb's IP is straight.
    span = dist(p[4], p[17]) / width
    if span > 1.25 and angle_cos(*p[2:5]) < -.65:
        thumb = True
    elif span < 1.18:
        thumb = False
    else:
        return NEUTRAL
    fingers = tuple(finger_state(p[0], *p[i:i+4]) for i in (5, 9, 13, 17))
    return POSES.get((thumb, *fingers), NEUTRAL)


class HandGesture:
    def __init__(self):
        self.previous = self.held = NEUTRAL

    def update(self, hand):
        pose = recognize(hand)
        command = None
        # Confirm changes (including release) on the second matching frame.
        if pose == self.previous and pose != self.held:
            self.held = pose
            command = pose[1]
        self.previous = pose
        return command, dict(gesture=pose[0], ready=hand is not None)


@contextmanager
def hand_feed():
    import cv2
    import mediapipe as mp

    cap = cv2.VideoCapture(0)
    try:
        if not cap.isOpened():
            raise RuntimeError("Cannot open webcam")
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        with mp.solutions.hands.Hands(max_num_hands=1, model_complexity=1) as hands:
            yield cap, hands
    finally:
        cap.release()


def read_hand(cap, hands):
    import cv2

    ok, frame = cap.read()
    if not ok:
        raise RuntimeError("Cannot read webcam")
    result = hands.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    return (frame, (result.multi_hand_landmarks or [None])[0],
            (result.multi_hand_world_landmarks or [None])[0])


def draw_hand(image, hand):
    import mediapipe as mp

    draw = mp.solutions.drawing_utils
    draw.draw_landmarks(image, hand, mp.solutions.hands.HAND_CONNECTIONS,
                        draw.DrawingSpec((40, 255, 255), 1, 2),
                        draw.DrawingSpec((80, 255, 120), 1))
