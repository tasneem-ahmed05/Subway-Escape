# Subway Escape AI

A three-lane WebGL railway runner with local head-gesture control. Launch the game from the project root. Keep your existing dataset, trusted model and results in place. No training or evaluation is needed to play.

## Run on Windows

Use 64-bit Python 3.12 and a WebGL-enabled browser. Skip the first command if you already have a compatible virtual environment.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe GUI\app.py
```

Open **http://127.0.0.1:5000/** on the same computer. Keep the terminal open. For keyboard-only testing in a clean environment, installing Flask 3.1.2 alone is enough.

- The menu opens with Hand Gesture Control selected. For head control choose the entry labelled **Random Forest**. This entry currently selects the direct angle controller and does not load a classifier.
- Select **Start Game**. Allow Python camera access in Windows privacy settings. For head control, face forward naturally through the countdown and 15 calibration samples. Head control uses 3° of roll for steering, 7° of upward pitch for jumping and 8° of downward pitch for sliding. Keep your head level sideways when raising or lowering your chin. To use the previous controller for a session, open http://127.0.0.1:5000/?classic=1 and select the same head-control entry. The plain URL restores the new controller. Tilt toward a shoulder to move, raise your chin to jump or lower it to slide. A new direction can trigger immediately. Return to center before repeating the same gesture.
- Press **P** or **Escape** to pause or resume. Pause keeps tracking active and ignores actions. Returning to the menu, losing, or leaving the page disconnects the stream. Restart runs calibration again. Stop Flask with **Ctrl+C**.
- Each meter earns 10 points and each coin earns 50. The browser stores your best score locally. Use the speaker and slider to adjust sound.
- If vision is unavailable the game reports it and switches to arrows. Check the terminal for import or camera errors. Close other camera apps. Only Random Forest mode loads `models/head_gesture_model.joblib` once on demand. Use only a trusted model. Restart Flask after replacing a model.

### Temporary gesture diagnostics

Direct head control automatically appends to `GUI/camera_debug.csv` from calibration onward. No extra packages or debug URL are needed. Keep Excel closed during play. Each run has a unique session ID. Press **B** during an unexpected movement to add an optional marker. After game over or returning to the menu, allow a second for the writer to finish. The file stays local and is excluded from Git. It contains head movement measurements and timestamps. Share it only intentionally. Delete or move it between tests to start a fresh file.

- Calibration rows show progress and the final median angles. Frame rows include tracking failures, intervals, raw and relative roll, pitch and yaw in degrees, thresholds, previous gesture, current gesture and issued command. Blank command cells indicate no new action.
- Match frame, dispatch and action rows by session and frame ID. The sequence number joins dispatch to browser acknowledgement. An action row shows whether the game accepted it and the target lane and movement timers at that instant. Missing acknowledgement means unknown delivery. Server elapsed time and browser time use different clocks. Keyboard, pause, resume, marker, game over and exit events provide context.
- No pictures, video or landmark coordinates are written. Browser events are best effort on tab closure. If the file cannot be written, check the Flask terminal for warnings.

Open http://127.0.0.1:5000/?cvdebug=1 and the browser console (F12). Compare the Python terminal's `[CV prediction]` and `[CV SSE]` messages with `[CV received]`, `[CV action]` and `[CV pose]` in the console. Match predictions by frame ID and movements by sequence number. A movement consumes readiness, so its own message shows ready=false. Hold neutral until Ready returns. The next rendered pose shows horizontal position, jump height and hip height. Diagnostics exclude images. Reload the plain URL to disable them.

## How the game works

`GUI/app.py` serves one page and starts a single camera worker for the local event stream. The worker uses `computer_vision.py` to open the camera without a desktop window, calibrate, read features and subtract the neutral angles. Direct Camera compares calibrated angles on each frame. A turn requires at least 70% as much roll as pitch in absolute degrees. A jump or slide requires roll within 2° of center. Each axis independently rearms at half its threshold. Classic mode retains the original 3° thresholds and diagonal handling. Random Forest mode uses the original prediction function, two-frame history and `game_command`. The preview is mirrored and rate-limited. Movement events bypass preview encoding. Frames stay in memory. No images go to an external service.

`GUI/game.js` consumes numbered actions, updates physics in short steps and recycles three-dimensional street sections, coins and hazards. Speed rises from 9 to 15 m/s. Rows are at least 34 m apart, leaving 24 m after a train. The character, models, textures and sky are generated locally. `GUI/index.html` and `GUI/style.css` provide the menu, HUD and overlays.

`GUI/assets/` includes Three.js 0.160.1 and its RoundedBoxGeometry with a local import (MIT, LICENSE), Lilita One (OFL.txt), and original synthesized WAV music and effects.

## Independent computer vision CLI

The following sections describe the separate research workflow. Collection, training and evaluation can write local files. Skip them when running the game.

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

The existing **2. Train Model** action uses all participants and mirrored features and writes a model with `test_id=None`. **3. Evaluate Model** expects a saved model with a held-out participant ID. With a newly trained all-participant model its test selection is empty. Keep the existing results and avoid running evaluation with that model. These commands are independent of gameplay.

Existing evaluation file formats follow.

| File | Contents |
| --- | --- |
| `metrics.json` | Accuracy, macro precision, macro recall, macro F1, and participant split |
| `classification_report.txt` | Precision, recall, F1, and support for each gesture |
| `confusion_matrix.csv` | Counts by actual gesture (rows) and predicted gesture (columns) |
| `confusion_matrix.png` | A visual version of the same matrix |

Macro scores give each gesture equal weight. The results measure frame-level recognition on one unseen participant after per-session neutral calibration. Frames within a session are related, and five participants give a small sample of how the system may work on other people. The report scores the classifier itself. Live control adds smoothing and command rules.

## 5. Test the live camera

On a laptop with the trained project, select **4. Live Camera Test**. Complete neutral calibration and hold NEUTRAL until the window says **Ready for a gesture**. Try a gesture, then return to NEUTRAL before trying the next one. The window shows landmarks, the stable prediction, Random Forest confidence, neutral-relative roll and pitch, FPS, and game commands. A movement command is sent once. The last movement stays visible so you can read it. Press **C** to recalibrate if you change position, or **Q** or **Esc** to return to the menu.

## How the main functions work

| Function | What it does |
| --- | --- |
| `extract_features` | Converts OpenCV's frame from BGR to RGB for MediaPipe. It selects landmarks and scales them using the distance between the outer eye corners. |
| `extract_features (pose)` | Uses OpenCV's `solvePnP` to fit six points from MediaPipe's 3D face template to the detected 2D points. Roll measures sideways tilt, pitch measures chin movement, and yaw measures turning left or right. Lens parameters are approximate. Mirroring happens after this calculation. |
| `calibrate` | Takes the median of a short series of upright frames. Subtracting that baseline makes the angles relative to your relaxed pose. Calibration frames are separate from the saved gesture samples. |
| `collect_dataset` | Guides both sessions and appends validated feature rows to the correct CSV. |
| `train_model` and `evaluate_model` | See the test ID limitation in section 4. |
| `predict_gesture` | Takes the model, a calibrated feature vector, and a per-player deque. It checks the existing confidence thresholds and requires two consistent frames in live play. |
| `game_command` | Maps a stable gesture to a command. A stable NEUTRAL re-arms movement. The live loops disarm movement on a missing face. |

The six template coordinates come from the MediaPipe canonical face model (Apache 2.0). [MediaPipe source](https://github.com/google-ai-edge/mediapipe/blob/v0.10.21/mediapipe/modules/face_geometry/data/canonical_face_model.obj)
