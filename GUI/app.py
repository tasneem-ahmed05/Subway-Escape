"""Local game server. Only the camera worker imports the CV dependencies."""
import base64
import csv
from datetime import datetime, timezone
from uuid import uuid4
from collections import deque
import json
from pathlib import Path
from queue import Queue, Empty, Full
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


# Local diagnostics for DirectCamera only. Never enqueue images or landmarks.
CSV_PATH = ROOT / "GUI" / "camera_debug.csv"
COLUMNS = """session utc elapsed_ms event frame_id seq frame_gap_ms tracking
raw_roll raw_pitch raw_yaw neutral_roll neutral_pitch neutral_yaw roll pitch yaw
roll_limit pitch_limit held_before gesture command game_state accepted
lane_before lane x y jump_s slide_s distance_m browser_ms status""".split()
records = Queue(maxsize=4096)
sessions = {}
writer_lock = Lock()
writer_thread = None


def write_records():
    """Batch disk access off the camera thread. Close between batches."""
    while True:
        batch = [records.get()]
        deadline = monotonic() + .2
        while len(batch) < 128 and monotonic() < deadline:
            try:
                batch.append(records.get(timeout=max(0, deadline - monotonic())))
            except Empty:
                break
        try:
            with CSV_PATH.open("a", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(file, fieldnames=COLUMNS)
                if file.tell() == 0:
                    writer.writeheader()
                writer.writerows(batch)
        except (OSError, ValueError) as error:
            app.logger.warning("Cannot save camera_debug.csv: %s", error)
        finally:
            for _ in batch:
                records.task_done()


class CameraLog:
    def __init__(self, limits):
        global writer_thread
        self.session = uuid4().hex
        self.start = monotonic()
        self.last = None
        self.limits = limits
        with writer_lock:
            if writer_thread is None:
                writer_thread = Thread(target=write_records, daemon=True)
                writer_thread.start()
            # Allow late game-over acknowledgements from a closing page.
            if len(sessions) >= 4:
                sessions.pop(next(iter(sessions)))
            sessions[self.session] = self
        self.add("start")

    def add(self, event, **fields):
        row = dict(session=self.session, utc=datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                   elapsed_ms=round((monotonic() - self.start) * 1000), event=event,
                   roll_limit=self.limits[0], pitch_limit=fields.pop("pitch_limit", self.limits[1]), **fields)
        try:
            records.put_nowait(row)
        except Full:
            app.logger.warning("Camera diagnostic queue full, skipped row")

    def frame(self, frame_id, features, neutral, points, held, state, command):
        now = monotonic()
        gap = round((now - self.last) * 1000, 1) if self.last is not None else None
        self.last = now
        tracking = "ok" if features is not None else ("no_face" if points is None else "invalid_pose")
        angles = {}
        for i, axis in enumerate(("roll", "pitch", "yaw")):
            angles["neutral_" + axis] = round(float(neutral[i]), 3)
            if features is not None:
                angles[axis] = round(float(features[i]), 3)
                angles["raw_" + axis] = round(float(features[i] + neutral[i]), 3)
        if len(self.limits) == 3 and features is not None and features[1] < 0:
            angles["pitch_limit"] = self.limits[2]
        self.add("frame", frame_id=frame_id, frame_gap_ms=gap, tracking=tracking,
                 held_before=held, gesture=state["gesture"], command=command, **angles)


@app.post("/camera/event")
def game_event():
    # Only accept known local sessions and a fixed set of non-image fields.
    if request.headers.get("Sec-Fetch-Site") != "same-origin" or not request.content_length or request.content_length > 1024:
        return "", 403
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("session"), str):
        return "", 400
    log = sessions.get(data["session"])
    if log is None:
        return "", 404
    event = data.get("event")
    if event not in ("action", "keyboard", "marker", "pause", "resume", "game_over", "exit", "running"):
        return "", 400
    if data.get("game_state") not in ("calibrate", "run", "pause", "over"):
        return "", 400
    if data.get("command") not in (None, "MOVE_LEFT", "MOVE_RIGHT", "JUMP", "SLIDE"):
        return "", 400
    numeric = ("frame_id", "seq", "accepted", "lane_before", "lane", "x", "y",
               "jump_s", "slide_s", "distance_m", "browser_ms")
    fields = {k: data[k] for k in numeric if isinstance(data.get(k), (float, int))}
    log.add(event, game_state=data["game_state"], command=data.get("command"), **fields)
    return "", 204


class DirectCamera:
    """React immediately, with separate release thresholds for each axis."""

    def __init__(self, roll=3, pitch=7, down=8):
        self.limits = (roll, pitch, down)
        self.held = self.horizontal = self.vertical = None

    def update(self, features):
        if features is None:
            return None, dict(gesture="No face", ready=False)

        roll, pitch = map(float, features[:2])
        turn, up, down = self.limits
        vertical_limit = up if pitch >= 0 else down
        # Re-arm each axis separately. Reversing or switching axes does
        # not require a neutral frame, and a held pose never auto-repeats.
        if abs(roll) <= turn / 2:
            self.horizontal = None
        if abs(pitch) <= vertical_limit / 2:
            self.vertical = None

        command = None
        pose = "NEUTRAL"
        # Natural tilts can move the chin too. Give steering priority,
        # but ignore slight sideways drift during a strong nod.
        if abs(roll) >= turn and abs(roll) >= .70 * abs(pitch):
            pose = "LEFT" if roll > 0 else "RIGHT"
            if self.horizontal != pose:
                command = "MOVE_" + pose
                self.horizontal = pose
        elif abs(roll) <= turn * 2 / 3 and abs(pitch) >= vertical_limit:
            pose = "UP" if pitch > 0 else "DOWN"
            if self.vertical != pose:
                command = "JUMP" if pitch > 0 else "SLIDE"
                self.vertical = pose

        # Report the current pose, not an old action held by hysteresis.
        self.held = pose if pose != "NEUTRAL" else None
        return command, dict(gesture=pose, ready=True,
                             roll=round(roll, 1), pitch=round(pitch, 1))


class ClassicCamera:
    """React on the first qualifying frame after calibration."""

    def __init__(self, roll, pitch):
        self.limits = (roll, pitch)
        self.held = None

    def update(self, features):
        if features is None:
            # Keep the latch through tracking gaps to avoid repeating a hold.
            return None, dict(gesture="No face", ready=False)

        roll, pitch = map(float, features[:2])
        x, y = roll / self.limits[0], pitch / self.limits[1]
        strength = max(abs(x), abs(y))
        command = None
        if strength <= .5:
            self.held = None
        elif strength >= 1:
            # Near a diagonal, keep the active axis until the other clearly wins.
            horizontal = abs(x) >= abs(y)
            if self.held and abs(abs(x) - abs(y)) < .2:
                horizontal = self.held in ("LEFT", "RIGHT")
            if horizontal:
                pose = "LEFT" if x > 0 else "RIGHT"
                action = "MOVE_" + pose
            else:
                pose = "UP" if y > 0 else "DOWN"
                action = "JUMP" if y > 0 else "SLIDE"
            if pose != self.held and abs(x if horizontal else y) >= 1:
                self.held = pose
                command = action
        return command, dict(gesture=self.held or "NEUTRAL", ready=True,
                             roll=round(roll, 1), pitch=round(pitch, 1))


def capture(events, stopped, debug, controller):
    global model
    if not camera.acquire(timeout=2):
        events.put(dict(error="Camera busy."))
        return
    log = None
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

        def preview(frame, points, instructions, status, keys):
            if log:
                log.add("calibration", status=status, tracking="face" if points is not None else "no_face")
            return publish(frame, points, status=status)

        if stopped.is_set():
            return
        feed = hand_feed() if finger else cv.camera_feed(desktop=False)
        with feed as (cap, tracker):
            if isinstance(controller, (DirectCamera, ClassicCamera)):
                log = CameraLog(controller.limits)
                events.put(dict(session=log.session))
            neutral = None if finger else cv.calibrate(cap, tracker, display=preview)
            if not finger and neutral is None:
                return
            if log:
                log.add("calibrated", neutral_roll=neutral[0], neutral_pitch=neutral[1],
                        neutral_yaw=neutral[2])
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
                        held = controller.held
                        command, state = controller.update(features)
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
                if log:
                    log.frame(frame_id, features, neutral, points, held, state, command)
                previous = transition
                publish(frame, points, **state)
    except Exception:
        app.logger.exception("Vision unavailable")
        events.put(dict(error="Check camera access and Python dependencies."))
    finally:
        if log:
            log.add("stop")
        camera.release()
        events.put(None)


def stream(controller, debug=False):
    events, stopped = Queue(), Event()
    Thread(target=capture, args=(events, stopped, debug, controller), daemon=True).start()
    seq = 0
    log = None
    try:
        while True:
            try:
                item = events.get(timeout=.4)
            except Empty:
                yield ": heartbeat\n\n"
                continue
            if item is None:
                break
            if "session" in item:
                log = sessions.get(item["session"])
            if "command" in item:
                seq += 1
                item["seq"] = seq
                if log:
                    log.add("dispatch", frame_id=item["frame_id"], seq=seq, command=item["command"])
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
        roll = request.args.get("roll", 3, type=int)
        classic = request.args.get("classic") == "1"
        pitch = request.args.get("pitch", 3 if classic else 7, type=int)
        if not (3 <= roll <= 20 and 3 <= pitch <= 20):
            return "Angles must be between 3 and 20 degrees", 400
        controller = ClassicCamera(roll, pitch) if classic else DirectCamera(roll, pitch)
    return Response(stream(controller, request.args.get("cvdebug") == "1"),
                    mimetype="text/event-stream",
                    headers={"Cache-Control": "no-store"})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, threaded=True, use_reloader=False)
