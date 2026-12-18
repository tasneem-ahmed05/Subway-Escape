"""Local game server. Only the camera worker imports the CV dependencies."""
import base64
from collections import deque
import json
from pathlib import Path
from queue import Queue, Empty
import sys
from threading import Event, Lock, Thread
from time import monotonic

from flask import Flask, Response, request, send_from_directory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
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


def capture(events, stopped, debug):
    global model
    if not camera.acquire(timeout=2):
        events.put(dict(error="Camera busy."))
        return
    try:
        if stopped.is_set():
            return
        if not (ROOT / "models/head_gesture_model.joblib").is_file():
            events.put(dict(error="Gesture model unavailable."))
            return
        import computer_vision as cv
        if model is None:
            model = cv.load_model()["model"]
            model.n_jobs = 1
        last = 0

        def publish(frame, **data):
            nonlocal last
            if stopped.is_set():
                return -1
            # Only camera previews are disposable. Control transitions have
            # their own messages, independent of JPEG timing and queue depth.
            if monotonic() - last >= .08:
                last = monotonic()
                small = cv.cv2.resize(cv.cv2.flip(frame, 1), (192, 144))
                ok, jpeg = cv.cv2.imencode(".jpg", small, [cv.cv2.IMWRITE_JPEG_QUALITY, 72])
                if ok and events.qsize() < 2:
                    events.put(dict(frame=base64.b64encode(jpeg).decode(), **data))
            return 0

        def preview(frame, points, instructions, status, keys):
            return publish(frame, status=status)

        if stopped.is_set():
            return
        with cv.camera_feed(desktop=False) as (cap, mesh):
            neutral = cv.calibrate(cap, mesh, display=preview)
            if neutral is None:
                return
            history = deque(maxlen=2)
            ready = False
            previous = None
            frame_id = 0
            while not stopped.is_set():
                frame, _, features = cv.read_frame(cap, mesh)
                if features is None:
                    ready = False
                else:
                    features[:3] -= neutral
                gesture, confidence = cv.predict_gesture(model, features, history)
                command, ready = cv.game_command(gesture, ready)
                frame_id += 1
                label = str(gesture) if gesture is not None else (
                    "No face" if features is None else "Tracking")
                state = dict(gesture=label, confidence=float(confidence),
                             ready=ready, frame_id=frame_id)
                if debug:
                    print(f"[CV prediction] frame={frame_id} gesture={label} "
                          f"confidence={confidence:.3f} ready={ready} command={command}",
                          flush=True)
                # RUN arms controls, including the first time after calibration.
                # Never let a preview throttle suppress this transition.
                if command and command != "RUN":
                    events.put(dict(command=command, **state))
                elif previous != (label, ready):
                    events.put(state)
                previous = (label, ready)
                publish(frame, **state)
    except Exception:
        app.logger.exception("Vision unavailable")
        events.put(dict(error="Check camera, model and Python dependencies."))
    finally:
        camera.release()
        events.put(None)


def stream(debug=False):
    events, stopped = Queue(), Event()
    Thread(target=capture, args=(events, stopped, debug), daemon=True).start()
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
    return Response(stream(debug=request.args.get("cvdebug") == "1"), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-store"})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, threaded=True, use_reloader=False)
