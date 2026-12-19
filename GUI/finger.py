"""Index direction in mirrored preview coordinates."""
from contextlib import contextmanager
from math import dist, hypot


class IndexFinger:
    def __init__(self):
        self.reset()

    def reset(self):
        self.missing = False
        self.ready = False
        self.previous = None
        self.bent_frames = 0

    def update(self, hand, width, height):
        if hand is None:
            # Allow one dropped frame during fast movement without rearming.
            armed = self.ready and not self.missing
            self.reset()
            self.missing = True
            self.ready = armed
            return None, dict(gesture="No hand", ready=False)
        self.missing = False

        # MediaPipe depth has the same scale as x. Compare chord to path
        # length so extension is independent of hand size and camera distance.
        points = [(p.x * width, p.y * height, p.z * width)
                  for p in hand.landmark[5:9]]
        length = sum(dist(a, b) for a, b in zip(points, points[1:]))
        base, tip = points[0], points[-1]
        extension = dist(base, tip) / length if length else 0
        command = None
        if length and extension <= .93:
            self.previous = None
            self.bent_frames += 1
            if self.bent_frames >= 2:
                self.ready = True
            label = "NEUTRAL"
        else:
            self.bent_frames = 0
            # Tracker input is unflipped. Mirror x once, as in the preview.
            x, y = base[0] - tip[0], tip[1] - base[1]
            label = "Unclear"
            if extension < .97 or hypot(x, y) < .45 * length:
                self.previous = None
            else:
                x, y = x / length, y / length
                current = x, y
                if self.previous:
                    x = .85 * x + .15 * self.previous[0]
                    y = .85 * y + .15 * self.previous[1]
                self.previous = current
                # Neither diagonals nor changes of direction rearm a hold.
                if abs(x) > 1.5 * abs(y):
                    label = "LEFT" if x < 0 else "RIGHT"
                elif abs(y) > 1.5 * abs(x):
                    label = "UP" if y < 0 else "DOWN"
                else:
                    label = "Diagonal"
                if self.ready:
                    command = {"LEFT": "MOVE_LEFT", "RIGHT": "MOVE_RIGHT",
                               "UP": "JUMP", "DOWN": "SLIDE"}.get(label)
                    if command:
                        self.ready = False
        return command, dict(gesture=label, ready=self.ready)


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
        with mp.solutions.hands.Hands(max_num_hands=1, model_complexity=0) as hands:
            yield cap, hands
    finally:
        cap.release()


def read_hand(cap, hands):
    import cv2

    ok, frame = cap.read()
    if not ok:
        raise RuntimeError("Cannot read webcam")
    result = hands.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    return frame, (result.multi_hand_landmarks or [None])[0]


def draw_hand(image, hand):
    import mediapipe as mp

    draw = mp.solutions.drawing_utils
    draw.draw_landmarks(image, hand, mp.solutions.hands.HAND_CONNECTIONS,
                        draw.DrawingSpec((40, 255, 255), 1, 2),
                        draw.DrawingSpec((80, 255, 120), 1))
