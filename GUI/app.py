"""Local game server. Only the camera worker imports the CV dependencies."""
import base64
from collections import deque
import json
from math import atan2, degrees, isfinite
from statistics import median
from pathlib import Path
from queue import Queue, Empty
import sys
from threading import Event, Lock, Thread
from time import monotonic

from flask import Flask, Response, request, send_from_directory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from GUI.finger import HandGesture, draw_hand, hand_feed, read_hand

app = Flask(__name__, static_folder=None)
camera = Lock()
model = None


@app.get("/")
def index():
    return send_from_directory(app.root_path, "index.html")


@app.get('/<any("game.js","style.css"):name>')
def client(name):
    return send_from_directory(app.root_path, name)


@app.get("/assets/<path:name>")
def assets(name):
    return send_from_directory(ROOT / "GUI" / "assets", name)


class DirectCamera:
    """Use same-frame eye alignment for steering, temporal confirmation for pitch."""

    actions = {"LEFT": "MOVE_LEFT", "RIGHT": "MOVE_RIGHT",
               "UP": "JUMP", "DOWN": "SLIDE"}

    def __init__(self, roll=4, pitch=8, down=None):
        self.roll = roll
        self.up = pitch
        self.down = pitch if down is None else down
        self.held = self.pending = None
        self.lost = False

    @staticmethod
    def eye_angle(points):
        # Outer eye corners track head tilt independently of gaze direction.
        if points is None:
            return None
        dx, dy = points[263, :2] - points[33, :2]
        if not (dx > 10 and isfinite(dx) and isfinite(dy)):
            return None
        return degrees(atan2(dy, dx))

    def direction(self, roll, pitch, steering=False):
        x = abs(roll) / self.roll
        y = abs(pitch) / (self.up if pitch > 0 else self.down)
        # Accept a natural chin movement during a tilt. Reject diagonals
        # dominated by pitch instead of turning them into a jump.
        if x <= .65 and y <= .65:
            return "NEUTRAL"
        if x >= (.8 if steering else 1) and (y <= .85 or x >= 1.15 * y):
            return "LEFT" if roll > 0 else "RIGHT"
        if y >= 1 and x <= .65:
            return "UP" if pitch > 0 else "DOWN"
        return None

    def update(self, features, eye_roll=None):
        if features is None:
            self.pending = None
            self.lost = True
            return None, dict(gesture="No face", ready=False)

        roll, pitch = map(float, features[:2])
        # A second geometric cue lets a short turn fire immediately.
        # Without agreement, require two readings as a noise fallback.
        aligned = (eye_roll is not None and roll * eye_roll > 0
                   and abs(eye_roll) >= .75 * self.roll)
        pose = self.direction(roll, pitch, aligned)
        if eye_roll is not None and abs(eye_roll) >= .8 * self.roll:
            if pose in ("UP", "DOWN", "NEUTRAL"):
                pose = None
        instant = aligned and pose in ("LEFT", "RIGHT")
        command = None
        if pose and (instant or pose == self.pending):
            if pose == "NEUTRAL":
                self.held = None
                self.lost = False
            elif not self.lost and pose != self.held:
                self.held = pose
                command = self.actions[pose]
        self.pending = pose
        label = "Center head" if self.lost else self.held or "NEUTRAL"
        return command, dict(gesture=label, ready=not self.lost,
                             roll=round(roll, 1), pitch=round(pitch, 1))


def capture(events, stopped, debug, controller):
    global model
    if not camera.acquire(timeout=2):
        events.put(dict(error="Camera busy."))
        return
    try:
        if stopped.is_set():
            return
        if controller is None and not (ROOT / "models/head_gesture_model.joblib").is_file():
            events.put(dict(error="Gesture model unavailable."))
            return
        import cv2
        finger = isinstance(controller, HandGesture)
        if not finger:
            import computer_vision as cv
        if controller is None and model is None:
            model = cv.load_model()["model"]
            model.n_jobs = 1
        last = 0

        def publish(frame, points, **data):
            nonlocal last
            if stopped.is_set():
                return -1
            # Only camera previews are disposable. Control transitions have
            # their own messages, independent of JPEG timing and queue depth.
            if monotonic() - last >= .08:
                last = monotonic()
                small = cv2.resize(frame, (240, 180))
                if finger and points is not None:
                    draw_hand(small, points)
                elif points is not None:
                    # Only draw on the preview, never on the tracker input.
                    h, w = frame.shape[:2]
                    xy = points[:, :2] * [240 / w, 180 / h]
                    valid = (xy >= 0).all(axis=1) & (xy < [240, 180]).all(axis=1)
                    pixels = xy[valid].astype(int)
                    small[pixels[:, 1], pixels[:, 0]] = (80, 255, 120)
                    for i in cv.POSE_IDS:
                        if valid[i]:
                            cv2.circle(small, tuple(xy[i].astype(int)), 2,
                                       (40, 255, 255), -1)
                small = cv2.flip(small, 1)
                ok, jpeg = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 72])
                if ok and events.qsize() < 2:
                    events.put(dict(frame=base64.b64encode(jpeg).decode(), **data))
            return 0

        eye_samples = deque(maxlen=30)

        def preview(frame, points, instructions, status, keys):
            if isinstance(controller, DirectCamera) and status.startswith("Samples"):
                angle = controller.eye_angle(points)
                if angle is not None:
                    eye_samples.append(angle)
            return publish(frame, points, status=status)

        if stopped.is_set():
            return
        feed = hand_feed() if finger else cv.camera_feed(desktop=False)
        with feed as (cap, tracker):
            neutral = None if finger else cv.calibrate(cap, tracker, display=preview)
            if not finger and neutral is None:
                return
            eye_zero = median(eye_samples) if eye_samples else None
            history = deque(maxlen=2)
            ready = False
            previous = None
            frame_id = 0
            while not stopped.is_set():
                if finger:
                    frame, points, world = read_hand(cap, tracker)
                    command, state = controller.update(world)
                else:
                    frame, points, features = cv.read_frame(cap, tracker)
                    if features is not None:
                        features[:3] -= neutral
                    if controller is not None:
                        angle = controller.eye_angle(points)
                        eye_roll = (angle - eye_zero if angle is not None
                                    and eye_zero is not None else None)
                        command, state = controller.update(features, eye_roll)
                    else:
                        if features is None:
                            ready = False
                        gesture, confidence = cv.predict_gesture(model, features, history)
                        command, ready = cv.game_command(gesture, ready)
                        label = str(gesture) if gesture is not None else (
                            "No face" if features is None else "Tracking")
                        state = dict(gesture=label, confidence=float(confidence), ready=ready)
                frame_id += 1
                state["frame_id"] = frame_id
                transition = (state["gesture"], state["ready"])
                if debug:
                    print("[CV prediction]", state, command, flush=True)
                if command and command != "RUN":
                    events.put(dict(command=command, **state))
                elif previous != transition:
                    events.put(state)
                previous = transition
                publish(frame, points, **state)
    except Exception:
        app.logger.exception("Vision unavailable")
        events.put(dict(error="Check camera access and Python dependencies."))
    finally:
        camera.release()
        events.put(None)


def stream(controller, debug=False):
    events, stopped = Queue(), Event()
    Thread(target=capture, args=(events, stopped, debug, controller), daemon=True).start()
    seq = 0
    try:
        while True:
            try:
                item = events.get(timeout=.4)
            except Empty:
                yield ": heartbeat\n\n"
                continue
            if item is None:
                break
            if "command" in item:
                seq += 1
                item["seq"] = seq
            if debug and "frame" not in item:
                print("[CV SSE]", item, flush=True)
            yield f"data: {json.dumps(item)}\n\n"
    finally:
        stopped.set()


@app.get("/camera")
def camera_stream():
    if request.headers.get("Sec-Fetch-Site") != "same-origin" or request.host not in (
            "localhost:5000", "127.0.0.1:5000"):
        return "Local game only", 403
    mode = request.args.get("mode", "hand")
    if mode not in ("hand", "direct", "forest"):
        return "Unknown control mode", 400
    controller = HandGesture() if mode == "hand" else None
    if mode == "direct":
        roll = request.args.get("roll", 4, type=int)
        pitch = request.args.get("pitch", 8, type=int)
        down = request.args.get("down", pitch if "pitch" in request.args else 6, type=int)
        if not all(3 <= angle <= 20 for angle in (roll, pitch, down)):
            return "Angles must be between 3 and 20 degrees", 400
        controller = DirectCamera(roll, pitch, down)
    return Response(stream(controller, request.args.get("cvdebug") == "1"),
                    mimetype="text/event-stream",
                    headers={"Cache-Control": "no-store"})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, threaded=True, use_reloader=False)
