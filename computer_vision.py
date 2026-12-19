"""Subway Escape AI: collect, train, evaluate and test five head gestures."""

import csv
import time
import json
from pathlib import Path
from collections import deque
from contextlib import contextmanager

import cv2
import mediapipe as mp
import numpy as np
import pandas as pd
import joblib
from matplotlib.figure import Figure
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, ConfusionMatrixDisplay

ROOT = Path(__file__).resolve().parent
DATASET, MODELS, RESULTS = [ROOT / name for name in ("dataset", "models", "results")]
MODEL_PATH = MODELS / "head_gesture_model.joblib"
PEOPLE = ["01", "02", "03", "04", "05"]
GESTURES = ["NEUTRAL", "LEFT", "RIGHT", "UP", "DOWN"]
INSTRUCTIONS = ["Face forward", "Tilt toward YOUR left shoulder",
                "Tilt toward YOUR right shoulder", "Raise your chin", "Lower your chin"]
COMMANDS = dict(zip(GESTURES, ["RUN", "MOVE_LEFT", "MOVE_RIGHT", "JUMP", "SLIDE"]))
N_SAMPLES, INTERVAL, SEED = 50, 0.2, 42
WINDOW = "Subway Escape AI - Computer Vision"

# 1. Facial landmarks and head pose
# The same six canonical MediaPipe face points as the original project.
POSE_IDS = [1, 152, 33, 263, 61, 291]
FACE_MODEL = np.array([
    [0, 1.126865, -7.475604], [0, 9.403378, -4.264492],
    [-4.445859, -2.663991, -3.173422], [4.445859, -2.663991, -3.173422],
    [-2.456206, 4.342621, -4.283884], [2.456206, 4.342621, -4.283884],
], dtype=np.float64)
FEATURE_IDS = POSE_IDS + [168, 10]
FEATURE_COLUMNS = ["roll", "pitch", "yaw"] + [
    f"landmark_{i}_{axis}" for i in FEATURE_IDS for axis in "xyz"
]
CSV_COLUMNS = ["participant_id", "session_id", "sample_id", *FEATURE_COLUMNS, "gesture"]


def extract_features(frame, mesh):
    """BGR to RGB, detect landmarks, estimate pose, normalize coordinates."""
    h, w = frame.shape[:2]
    result = mesh.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    if not result.multi_face_landmarks:
        return None, None
    points = np.array([[p.x*w, p.y*h, p.z*w]
                       for p in result.multi_face_landmarks[0].landmark])
    image_points = points[POSE_IDS, :2].copy()
    eye_a, eye_b = points[33], points[263]
    eye_distance = np.linalg.norm((eye_a - eye_b)[:2])
    if eye_distance < 20 or not np.isfinite(points[FEATURE_IDS]).all():
        return points, None
    if ((image_points < 0) | (image_points >= [w, h])).any():
        return points, None

    # Approximate webcam intrinsics; pose angles are estimates.
    camera_matrix = np.array([[w, 0, w/2], [0, w, h/2], [0, 0, 1]], dtype=float)
    ok, rvec, tvec = cv2.solvePnP(FACE_MODEL, image_points, camera_matrix, None)
    if not ok or tvec[2, 0] <= 0:
        return points, None
    projected, _ = cv2.projectPoints(FACE_MODEL, rvec, tvec, camera_matrix, None)
    error = np.linalg.norm(projected.reshape(-1, 2) - image_points, axis=1).mean()
    if error > 0.25 * eye_distance:
        return points, None
    rotation, _ = cv2.Rodrigues(rvec)
    pitch_down, yaw, roll = cv2.RQDecomp3x3(rotation)[0]
    angles = np.array([roll, -pitch_down, yaw])  # +roll LEFT, +pitch UP
    if not np.isfinite(angles).all() or np.max(np.abs(angles)) > 65:
        return points, None
    normalized = (points[FEATURE_IDS] - (eye_a + eye_b)/2) / eye_distance
    return points, np.r_[angles, normalized.ravel()]


@contextmanager
def camera_feed(*, desktop=True):
    """Always release the webcam, including on exit or error."""
    cap = cv2.VideoCapture(0)
    try:
        if not cap.isOpened():
            raise RuntimeError("Cannot open webcam. Check camera permissions.")
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        if desktop:  # Flask streams frames without an OpenCV window.
            cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
        with mp.solutions.face_mesh.FaceMesh(max_num_faces=1,
                min_detection_confidence=0.6, min_tracking_confidence=0.6) as mesh:
            yield cap, mesh
    finally:
        cap.release()
        if desktop:
            cv2.destroyAllWindows()


def read_frame(cap, mesh):
    ok, frame = cap.read()
    if not ok:
        raise RuntimeError("Could not read the webcam.")
    points, features = extract_features(frame, mesh)
    return frame, points, features


def show_camera(frame, points, *lines):
    if points is not None:
        for x, y in points[:, :2]:
            if np.isfinite([x, y]).all() and 0 <= x < frame.shape[1] and 0 <= y < frame.shape[0]:
                cv2.circle(frame, (int(x), int(y)), 1, (60, 230, 130), -1)
    view = cv2.flip(frame, 1)  # Mirror display ONLY, never the model input.
    if view.shape[1] < 640:
        view = cv2.resize(view, (640, round(640*view.shape[0]/view.shape[1])))
    cv2.rectangle(view, (0, 0), (view.shape[1], 25*len(lines)+10), (25, 25, 25), -1)
    for i, line in enumerate(lines):
        cv2.putText(view, line, (10, 23+i*25), cv2.FONT_HERSHEY_SIMPLEX,
                    0.58, (255, 255, 255), 1, cv2.LINE_AA)
    cv2.imshow(WINDOW, view)
    key = cv2.waitKey(1) & 255
    if key in (ord("q"), ord("Q"), 27) or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
        return -1
    return key


def calibrate(cap, mesh, display=show_camera):
    """Measure a relaxed neutral position before each session or live test."""
    samples = []
    start, last = time.monotonic() + 3, 0
    while len(samples) < 15:
        frame, points, features = read_frame(cap, mesh)
        now = time.monotonic()
        if now >= start and features is not None and now-last >= 0.1:
            samples.append(features[:3])
            last = now
        status = f"Get ready: {int(np.ceil(start-now))}" if now < start else f"Samples: {len(samples)}/15"
        # The game supplies a streaming display with the same cancel signal.
        if display(frame, points, "Calibration: head upright, face forward",
                       status, "Q / Esc to exit") == -1:
            return None
    return np.median(samples, axis=0)


# 2. Automatic dataset collection
def session_path(person, session):
    return DATASET / f"person_{person}_session_{session}.csv"


def read_session(path, person, session):
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame(columns=CSV_COLUMNS)
    data = pd.read_csv(path, dtype={"participant_id": str, "session_id": str})
    if list(data.columns) != CSV_COLUMNS:
        raise ValueError(f"Wrong CSV format: {path.name}")
    if (not data["participant_id"].eq(person).all() or not data["session_id"].eq(session).all()
            or list(data["sample_id"]) != list(range(1, len(data)+1))
            or not data["gesture"].isin(GESTURES).all()
            or (data["gesture"].value_counts() > N_SAMPLES).any()
            or not np.isfinite(data[FEATURE_COLUMNS].to_numpy(dtype=float)).all()):
        raise ValueError(f"Invalid data in {path.name}")
    return data


def collect_dataset():
    person = input("Participant ID (01-05): ").strip()
    if person not in PEOPLE:
        print("Choose a unique ID from 01 to 05.")
        return
    for session in ("01", "02"):
        path = session_path(person, session)
        data = read_session(path, person, session)
        if len(data) == N_SAMPLES * len(GESTURES):
            print(f"Session {session} already complete; keeping existing file.")
            continue
        if session == "02":
            if input("Change lighting/distance slightly. Enter to continue, Q to stop: ").lower() == "q":
                return
        counts = data["gesture"].value_counts().to_dict()
        total = len(data)
        with camera_feed() as (cap, mesh):
            neutral = calibrate(cap, mesh)
            if neutral is None:
                return
            # Append, rather than overwrite, and save each accepted sample.
            with path.open("a", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                if path.stat().st_size == 0:
                    writer.writerow(CSV_COLUMNS)
                    file.flush()
                for gesture, instruction in zip(GESTURES, INSTRUCTIONS):
                    count = counts.get(gesture, 0)
                    start, last = time.monotonic()+3, 0
                    while count < N_SAMPLES:
                        frame, points, features = read_frame(cap, mesh)
                        now = time.monotonic()
                        status = "Recording" if features is not None else "Face not detected - waiting"
                        if now < start:
                            status = f"Get ready: {int(np.ceil(start-now))}"
                        elif features is not None and now-last >= INTERVAL:
                            features[:3] -= neutral
                            writer.writerow([person, session, total+1, *features, gesture])
                            file.flush()
                            count, total, last = count+1, total+1, now
                        key = show_camera(frame, points, f"Person {person} | Session {session}/02",
                            f"{gesture}: {instruction}", f"{count}/{N_SAMPLES} | {status}",
                            "Q / Esc to pause (samples are saved)")
                        if key == -1:
                            print(f"Paused. Saved {total} samples in {path.name}")
                            return
        print(f"Session {session} saved: {path}")
    print("Both sessions complete: 500 samples. Send your two CSV files.")


# 3. Training and evaluation
def load_dataset():
    sessions = []
    for person in PEOPLE:
        for session in ("01", "02"):
            path = session_path(person, session)
            data = read_session(path, person, session)
            counts = data["gesture"].value_counts().reindex(GESTURES, fill_value=0)
            if not (counts == N_SAMPLES).all():
                raise ValueError(f"Missing or incomplete {path.name}. Collect all sessions first.")
            sessions.append(data)
    data = pd.concat(sessions, ignore_index=True)
    print(pd.crosstab(data["participant_id"], data["gesture"]))
    print(f"Total original samples: {len(data)}")
    return data


def augment_training(X, y):
    """Horizontal reflection in feature space; swap LEFT/RIGHT labels correctly."""
    mirrored = X.copy()
    mirrored["roll"] = -X["roll"]
    mirrored["yaw"] = -X["yaw"]
    pairs = {33: 263, 263: 33, 61: 291, 291: 61}
    for idx in FEATURE_IDS:
        other = pairs.get(idx, idx)
        for axis in "xyz":
            mirrored[f"landmark_{idx}_{axis}"] = X[f"landmark_{other}_{axis}"] * (-1 if axis == "x" else 1)
    mirrored_labels = y.replace({"LEFT": "RIGHT", "RIGHT": "LEFT"})
    return (pd.concat([X, mirrored], ignore_index=True),
            pd.concat([y, mirrored_labels], ignore_index=True))


def train_model():
    data = load_dataset()
    test_id = "01"
    train = data[data.participant_id != test_id]
    X, y = augment_training(train[FEATURE_COLUMNS], train["gesture"])
    model = RandomForestClassifier(n_estimators=150, random_state=SEED, n_jobs=-1)
    model.fit(X, y)
    joblib.dump({"model": model, "test_id": test_id, "feature_columns": FEATURE_COLUMNS}, MODEL_PATH)
    print(f"Trained on {len(train)} original + {len(train)} mirrored samples.")
    print(f"Held-out participant: {test_id}. Model saved to {MODEL_PATH}")


def load_model():
    if not MODEL_PATH.exists():
        raise ValueError("Train the model first.")
    bundle = joblib.load(MODEL_PATH)
    if bundle.get("feature_columns") != FEATURE_COLUMNS or bundle.get("test_id") not in PEOPLE + [None] :
        raise ValueError("Incompatible model. Train again using this code.")
    return bundle


def evaluate_model():
    bundle = load_model()
    if bundle.get("test_id") is None:
        raise ValueError("Cannot evaluate this model (test_id=None). No participant was held out for testing.")
    data = load_dataset()
    test = data[data.participant_id == bundle["test_id"]]
    actual = test["gesture"]
    predicted = bundle["model"].predict(test[FEATURE_COLUMNS])
    report = classification_report(actual, predicted, labels=GESTURES, zero_division=0)
    scores = classification_report(actual, predicted, labels=GESTURES, output_dict=True, zero_division=0)
    (RESULTS / "classification_report.txt").write_text(report, encoding="utf-8")
    summary = {"accuracy": scores["accuracy"], "macro_precision": scores["macro avg"]["precision"],
               "macro_recall": scores["macro avg"]["recall"], "macro_f1": scores["macro avg"]["f1-score"],
               "test_participant": bundle["test_id"], "test_samples": len(test),
               "training_participants": [p for p in PEOPLE if p != bundle["test_id"]]}
    (RESULTS / "metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    figure = Figure(figsize=(7, 6))
    display = ConfusionMatrixDisplay.from_predictions(actual, predicted, labels=GESTURES,
                    cmap="Blues", colorbar=False, ax=figure.subplots())
    figure.tight_layout()
    figure.savefig(RESULTS / "confusion_matrix.png", dpi=150)
    pd.DataFrame(display.confusion_matrix, index=GESTURES, columns=GESTURES).to_csv(
        RESULTS / "confusion_matrix.csv", index_label="actual / predicted")
    print(report)
    print(f"Evaluation on unseen participant {bundle['test_id']}; saved to {RESULTS}")


# 4. Live predictions and commands (independent of the future game)
def predict_gesture(model, features, history):
    if features is None:
        history.clear()
        return None, 0.0
    probabilities = model.predict_proba(pd.DataFrame([features], columns=FEATURE_COLUMNS))[0]
    index = probabilities.argmax()
    label, confidence = model.classes_[index], float(probabilities[index])
    if confidence < (0.40 if label == "DOWN" else 0.55):
        history.clear()
        return None, confidence
    history.append(label)
    stable = len(history) == history.maxlen and all(item == label for item in history)
    return (label if stable else None), confidence


def game_command(gesture, ready):
    """A neutral pose re-arms one action. Holding a tilt cannot repeat it."""
    if gesture == "NEUTRAL":
        return "RUN", True
    if gesture in COMMANDS and ready:
        return COMMANDS[gesture], False
    return None, ready


def live_camera_test():
    model = load_model()["model"]
    model.n_jobs = 1
    history = deque(maxlen=2)
    with camera_feed() as (cap, mesh):
        neutral = calibrate(cap, mesh)
        if neutral is None:
            return
        ready, last_move, previous = False, "--", time.monotonic()
        while True:
            frame, points, features = read_frame(cap, mesh)
            if features is not None:
                features[:3] -= neutral
            else:
                ready = False  # Require neutral again after tracking is lost.
            gesture, confidence = predict_gesture(model, features, history)
            command, ready = game_command(gesture, ready)
            if command and command != "RUN":
                last_move = command
            now = time.monotonic()
            fps = 1/max(now-previous, 0.001)
            previous = now
            angles = "No face / invalid pose" if features is None else (
                f"Roll: {features[0]:+.1f} | Pitch: {features[1]:+.1f}")
            key = show_camera(frame, points, f"Gesture: {gesture or '--'} | Confidence: {confidence:.0%}",
                f"{angles} | FPS: {fps:.1f}", f"Command: {command or '--'} | Last: {last_move}",
                "Ready" if ready else "Return to NEUTRAL", "C to recalibrate | Q to exit")
            if key == -1:
                return
            if key in (ord("c"), ord("C")):
                neutral = calibrate(cap, mesh)
                if neutral is None:
                    return
                history.clear()
                ready, last_move, previous = False, "--", time.monotonic()


def main():
    for folder in (DATASET, MODELS, RESULTS):
        folder.mkdir(exist_ok=True)
    actions = {"1": collect_dataset, "2": train_model, "3": evaluate_model, "4": live_camera_test}
    while True:
        print("\nSubway Escape AI\n1. Collect Dataset\n2. Train Model\n"
              "3. Evaluate Model\n4. Live Camera Test\n5. Exit")
        try:
            choice = input("Select: ").strip()
            if choice == "5":
                return
            if choice in actions:
                actions[choice]()
            else:
                print("Choose 1-5.")
        except (ValueError, RuntimeError, OSError, cv2.error) as error:
            print(f"Error: {error}")
        except (KeyboardInterrupt, EOFError):
            print("\nStopped. Collected samples remain saved.")
            return


if __name__ == "__main__":
    main()
