# Subway Escape AI — Head Gesture Recognition for Real-Time Game Control

This is the computer vision phase of a university project. A laptop webcam captures head gestures, MediaPipe locates the face, and a Random Forest trained on the team's own recordings recognizes five gestures. The project includes a terminal menu and an OpenCV camera window. All project logic is in `computer_vision.py`.

## 1. Set up in VS Code

Use **64-bit Python 3.12** and a laptop with a webcam. The pinned dependencies use MediaPipe Face Mesh and the OpenCV package that supports camera windows. Open the extracted `Subway_Escape_AI` folder in VS Code. In the VS Code terminal, run the commands for your system.

**Windows (PowerShell)**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe computer_vision.py
```

**macOS / Linux**

```bash
python3.12 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python computer_vision.py
```

If you use VS Code's Run button, choose the `.venv` interpreter with **Python: Select Interpreter**. Allow camera access for your terminal or VS Code if your system asks. If the camera is busy, close other apps using it. Linux camera modes require a local graphical session and the system libraries used by OpenCV and MediaPipe, including OpenGL and PortAudio.

## 2. Collect both sessions

Assign each of the five team members a unique ID from **01** to **05**. Everyone should use the same project version on her own laptop.

1. Run the script, select **1. Collect Dataset**, and enter your two-digit ID.
2. Sit comfortably with your face well lit and near the center of the frame. Hold a relaxed, upright pose through the neutral calibration.
3. Follow the displayed gesture after each three-second countdown. Keep your eyes on the screen and vary the amount of tilt or chin movement slightly while holding the requested direction. The program saves 50 valid samples per gesture at up to five per second, then advances automatically. Keep recording until all five gestures finish.
4. When prompted in the terminal, slightly change the lighting or your distance from the camera. Press **Enter** to start session 02. Calibrate again and follow the same prompts.
5. Check the two printed paths. For participant 02 they are `dataset/person_02_session_01.csv` and `dataset/person_02_session_02.csv`.

| Gesture | What to do | Game command |
| --- | --- | --- |
| NEUTRAL | Face forward with your head upright. | RUN |
| LEFT | Tilt your head toward your own left shoulder. | MOVE_LEFT |
| RIGHT | Tilt your head toward your own right shoulder. | MOVE_RIGHT |
| UP | Raise your chin slightly without looking away from the screen. | JUMP |
| DOWN | Lower your chin slightly without looking away from the screen. | SLIDE |

Think of bringing your ear toward your shoulder for LEFT and RIGHT. Keep your nose facing the screen. The preview is mirrored like a bathroom mirror. The gesture labels always use **your** left and right.

Press **Q** or **Esc** in the camera window to pause. Every accepted row is saved immediately. Rerun option 1 with the same ID to recalibrate and resume from the saved counts. Completed sessions stay intact. When resuming session 02, use the lighting or distance you chose for that session. Only derived landmarks, angles, IDs, and labels go into the CSVs. Camera images stay in memory.

## 3. Share and combine the dataset

Send your **two completed CSV files** to the team leader using your team's usual file-sharing method. Keep the original names. The team leader copies all ten CSVs into the `dataset/` folder of one project copy. Keep each file separate. The program combines them in memory automatically.

| Unit | Samples |
| --- | ---: |
| One gesture in one session | 50 |
| One session | 250 |
| One participant | 500 |
| Five participants combined | 2,500 |

## 4. Train and evaluate

1. Choose **2. Train Model**. The program checks all ten CSVs and prints the sample counts by participant and gesture. It chooses the held-out participant using a fixed seed and trains on 2,000 samples from the other four participants. The model and feature configuration are saved together in `models/head_gesture_model.joblib`.
2. Choose **3. Evaluate Model**. The program loads the saved model and predicts on the 500 samples from the unseen participant. Both sessions of that person stay together. If any CSV changes, rerun training before evaluating.
3. Open the generated files in `results/`.

| File | Contents |
| --- | --- |
| `metrics.json` | Accuracy, macro precision, macro recall, macro F1, and participant split |
| `classification_report.txt` | Precision, recall, F1, and support for each gesture |
| `confusion_matrix.csv` | Counts by actual gesture (rows) and predicted gesture (columns) |
| `confusion_matrix.png` | A visual version of the same matrix |

Macro scores give each gesture equal weight. The results measure frame-level recognition on one unseen participant after per-session neutral calibration. Frames within a session are related, and five participants give a small sample of how the system may work on other people. The report scores the classifier itself. Live control adds smoothing and command rules. The project starts with empty data, model, and results folders.

## 5. Test the live camera

On a laptop with the trained project, select **4. Live Camera Test**. Complete neutral calibration and hold NEUTRAL until the window says **Ready for a gesture**. Try a gesture, then return to NEUTRAL before trying the next one. The window shows landmarks, the stable prediction, Random Forest confidence, neutral-relative roll and pitch, FPS, and game commands. A movement command is sent once. The last movement stays visible so you can read it. Press **C** to recalibrate if you change position, or **Q** or **Esc** to return to the menu.

## How the main functions work

| Function | What it does |
| --- | --- |
| `extract_face_features` | Converts OpenCV's frame from BGR to RGB for MediaPipe. It selects landmarks and scales them using the distance between the outer eye corners. |
| `estimate_pose` | Uses OpenCV's `solvePnP` to fit six points from MediaPipe's 3D face template to the detected 2D points. Roll measures sideways tilt, pitch measures chin movement, and yaw measures turning left or right. Lens parameters are approximate. Mirroring happens after this calculation. |
| `calibrate_neutral` | Takes the median of a short series of upright frames. Subtracting that baseline makes the angles relative to your relaxed pose. Calibration frames are separate from the saved gesture samples. |
| `collect_dataset` | Guides both sessions and appends validated feature rows to the correct CSV. |
| `train_model` and `evaluate_model` | Train on four participant IDs, then measure performance on the remaining ID using the saved model. |
| `predict_gesture` | Takes the model, a calibrated feature vector, and a per-player deque. It checks confidence and roll or pitch direction, then requires five consistent frames. It can be called from future game code without opening a camera window. |
| `game_command` | Maps a stable gesture to a command. A stable NEUTRAL re-arms movement. An uncertain prediction or missing face leaves the movement latch in its current state. |

The six template coordinates come from the MediaPipe canonical face model (Apache 2.0). [MediaPipe source](https://github.com/google-ai-edge/mediapipe/blob/v0.10.21/mediapipe/modules/face_geometry/data/canonical_face_model.obj)
