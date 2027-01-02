<img src="docs/EigenStrings.png" alt="EigenStrings logo" width="72">

# EigenStrings

**Draw. Tune. Pluck.**

EigenStrings is a Python desktop instrument that turns your webcam into a playable set of virtual strings. Pinch to draw a string in mid-air, stretch it to choose a pitch, and sweep your index finger across it to hear a sampled piano note. You can even pluck with your left hand while your right hand bends the pitch of a ringing note.

![Chromatic strings and piano keyboard in Play mode](docs/studio.png)

**Version 0.2.8** · Windows x64 · Built by [harsh-c0ds](https://github.com/harsh-c0ds)

## Quick start

You'll need 64-bit Windows, 64-bit Python 3.11–3.14 and an audio output. A webcam enables gesture control. You can also play with a mouse and keyboard.

1. Clone the repository or download and extract the ZIP. Keep the folders together.
2. Open the folder containing `main.py` and double-click **`Start_EigenStrings.bat`**.
3. Stay online for the first launch. The launcher creates a local `.venv` and installs the dependencies.
4. Allow desktop apps to access the camera if prompted. Click a string in **Play** to check your sound, then sweep your index finger across it.

If the launcher cannot find Python, install [Python for Windows](https://www.python.org/downloads/windows/) with the Python launcher enabled. A WSL-only installation won't work with the Windows launcher.

## Quick user manual

### 1. Calibrate your pinches

Once the camera is live, press **P**. Keep both hands apart with your wrists visible. Touch each thumb to its index finger, then spread your fingers when prompted. Hold each pose for about 2.6 seconds. Calibration lasts for the current session.

### 2. Choose a mode

- **Play** opens with eight preset strings. Press **K** for all 12 notes from C4 to B4, **T** for twin banks or **R** for the starter layout.
- **Draw** starts empty. Create, edit and play up to 24 strings here. Press **Space** to switch tabs without losing your layout.

### 3. Draw your first string

These steps use **Live**, the default gesture mode.

1. In **Draw**, bring your two thumb–index pairs close together near the left side of the screen. When **Pinch now** appears, pinch both hands.
2. Open your **left** pinch to fix the starting point. Keep your **right** pinch closed and stretch to the right.
3. Watch the note label. A shorter string gives a higher pitch. A longer string gives a lower pitch. Sweep your left index finger across the string to hear it.
4. Wait for **Ready**, then open your **right** pinch to place the string. You can keep adjusting for as long as you like before releasing.
5. Relax both hands and start close together again to add another string.

![A new F-sharp 4 string ready to place](docs/ready.png)

**Try this:** Draw an E4 string, pluck it, then shorten it slowly until the label reads F4. Listen for the continuous pitch change between the two notes. Release your right pinch to save F4.

Press **C** for chromatic drawing, including sharps. Press **B** to switch between Standard and Bass. Bass makes C3 through C4 reachable with less hand travel. Changing range leaves existing strings untouched.

### 4. Retune or move a string

In **Draw**, check that the status says **EDITING**. Press **A** to unlock if needed.

- **Retune** by pinching the right endpoint with your right hand. Hold briefly until the pitch label appears, then slide along the string. The left end stays fixed. Pluck with your left hand while tuning and open your right pinch to save.
- **Move** a string by dragging its middle with the mouse. Scroll over it to tune in semitones. Right-click near the middle to remove it.
- **Cancel** an active edit with **Esc**. Undo a completed change with **Ctrl+Z**.

![Left-hand pluck during a right-hand pitch adjustment](docs/tune.png)

The camera view is mirrored. Keep your hands uncrossed so the app can identify the tuning hand. For the earlier two-hand editing gesture, press **L** for **Classic**. Pinch a string, wait for the gold ring to fill, then move vertically to tune. Pinch and drag with the other hand to reposition it. Release the gold pinch to save.

### 5. Perform with both hands

Press **A** or point an open index finger at **Lock & play** for just over half a second. Once **LOCKED** appears, stay in Draw and play without accidentally creating or retuning strings.

| Gesture | Result |
| --- | --- |
| Sweep an index finger across a string | Play a note. Faster sweeps sound louder. |
| Pinch near the string, pull away and release | Pluck with a strength determined by the pull distance. |
| Make a loose fist and wait for **MUTED** | Move past other strings silently. Reopen beside the target. |
| Hold **Shift** | Mute both hands while repositioning. |

To unlock hands-free, move away from the corner control, then hold a pinch over **Unlock** for about 0.8 seconds with only one hand visible. Release to resume editing.

### 6. Save and recover layouts

Use **Ctrl+S** to save a JSON layout and **Ctrl+O** to reopen it. Saved layouts include string positions, notes and the selected scale. They open locked in Draw.

After an unexpected exit, choose **Layout → Recover last layout** before creating another arrangement. The app keeps one local recovery copy of the latest nonempty Draw layout in `EigenStrings-recovery.json`. Save separate files for arrangements you want to keep.

## Other shortcuts

| Key | Action |
| --- | --- |
| **N** | Start a blank chromatic layout |
| **↑ / ↓** | Raise or lower the last string by one semitone while editing |
| **1–9, 0** | Play the first ten strings in creation order |
| **F11** | Toggle full screen |
| **H** | Hide or restore controls |

## Troubleshooting

| Problem | What to try |
| --- | --- |
| No camera image | Close other camera apps. In **Settings**, change **Video input** or **Camera driver**, then click **Start / restart camera**. |
| Camera works but hands aren't detected | Use even front lighting and keep both wrists visible. Try the other **Preferred tracker** in Settings and restart the camera. |
| Pinches drop or trigger accidentally | Press **P** to recalibrate. Raise **Pinch sensitivity** for missed pinches or lower it for false ones. |
| Can't draw another string | Check for **EDITING**, open both hands fully, then bring the fingertips close together before pinching again. |
| Plucks are missed | Sweep across the string between its endpoints. Try **Pluck sensitivity** around 65–75. |
| No sound | Click the on-screen piano. Check the app volume and Windows default output, then restart after changing devices. |
| App closes unexpectedly | Check `EigenStrings-startup.log` and `EigenStrings-previous.log`. Use `Safe_Mode.bat` to test the interface with camera and audio disabled. |

## Development

To run from source without the launcher, open PowerShell in the project root and use an installed Python version.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Run the test suite or launch without a webcam using the following commands.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe main.py --no-camera
```

| Directory | Responsibility |
| --- | --- |
| `core/` | Camera capture, OpenCV and MediaPipe tracking, calibration and gesture recognition |
| `instrument/` | String geometry, pitch mapping, piano samples and continuous pitch bends |
| `graphics/` | Glowing strings, hand overlays, vibrations and pluck effects |
| `ui/` | PySide6 window, settings and playable keyboard |
| `presets/` | Built-in JSON layouts |
| `assets/` | Hand models, piano samples and third-party notices |
| `tests/` | Gesture, audio, camera and desktop integration tests |

## Privacy and credits

Camera frames are processed locally. EigenStrings does not upload camera frames or record video or audio. The tracking models and piano samples are bundled with the project.

The piano samples were rendered from the TimGM6mb SoundFont. See the [SoundFont copyright notice](assets/TimGM6mb-COPYRIGHT.txt), [GPL v2 text](assets/GPL-2.txt), [model credits](assets/MODELS.txt) and [MediaPipe license](assets/MediaPipe-LICENSE.txt) for third-party terms and attribution.
