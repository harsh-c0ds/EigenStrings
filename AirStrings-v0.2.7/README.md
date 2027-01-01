# AirStrings · v0.2.7

Build a floating instrument with two pinches and play it with a sweep. This is a modular Python desktop prototype for Windows x64. The app opens in Play mode with eight strings and tries the default webcam. You can play with a mouse and keyboard even if there is no camera.

![Chromatic octave in Play](docs/studio.png)

## Changes in 0.2.7

* **Retune and pluck together.** The two string ends have matching dots again. Pinch the right end to tune. Your left hand can play during pickup, movement and release. A pluck starts its own piano attack even with pitch previews turned off.
* **Faster repeated notes.** The detector accepts shorter return strokes and lighter pulls. A 48 ms guard helps prevent duplicate strikes. If your hand trembles near the string, lower **Pluck sensitivity** in Settings.
* **Crash recovery.** The app keeps the latest nonempty Draw layout in **AirStrings-recovery.json** in the extracted folder. After a restart, use **Layout → Recover last layout** before creating another arrangement. Press **A** to edit it. Each new nonempty layout replaces the recovery copy. Save permanent layouts with **Ctrl+S**. Only positions, pitches and the scale are stored.
* **Stability.** Hand inference and sound playback run in separate local processes. If the detector stops unexpectedly, the app tries the other engine. If the audio process stops, the next playback request tries the local mixer. The startup log from the previous launch is kept as **AirStrings-previous.log**.

## Quick start for returning players

* **Draw** opens an empty layout with the chromatic scale. It includes all 12 notes per octave, including C♯, D♯, F♯, G♯ and A♯. **Play** has the original eight starter strings. Press **K** for the chromatic octave pictured above. Switch tabs with **Space**. Each tab remembers its strings and has its own undo history.
* **Calibrate first.** Once the camera is live, press **P**. Keep both wrists visible and your hands separated. Pinch each thumb to its index finger, then spread your fingers when prompted. Hold each pose for about 2.6 seconds. Esc cancels. An unclear reading keeps the previous setting. Calibration lasts for this session.
* **Start a new string.** Choose **Draw**. With the two pinch points close together, pinch both hands when you see **Pinch now**. A mint ring marks the starting point. Open your left hand to fix that end. Keep pinching with the right and stretch to the right. You can also spread both hands first to position the string, then let go with the left. The app uses screen position in the mirrored view to identify the right hand at pickup. Keep hands uncrossed.
* **Play as you tune.** Sweep your left index finger across the new string or one you placed earlier. You can also pinch, pull and release with your left hand. Keep holding the right pinch. Shortening raises the pitch and lengthening lowers it. The piano sound glides continuously while ringing. Pluck again after it fades. Turn off **Hear the pitch while stretching** in Settings if you prefer to pluck every preview yourself.
* **Keep the note.** The ring fills once after the first playable length, in half a second by default. Change this under **Settings → Note hold (ms)**. After **Ready**, keep experimenting as long as you like. Open the **right** pinch briefly to save the displayed note. The label shows the destination note in your selected scale. The default is chromatic. Esc cancels a preview and Ctrl+Z undoes a placement.
* **Retune an existing string.** In Draw, check for **EDITING**. Press **A** to unlock if needed. With your right hand, pinch the **glowing dot at the right end** and hold for about 0.16 seconds until the pitch appears. Slide along the string, pluck with your left hand, then open the right pinch. The left end and angle stay fixed. A long loss of right-hand tracking cancels the unsaved edit. This also works for presets copied into Draw.
* **More room for semitones.** Standard spans and all three Play presets are twice their previous length. E6 appears first. Start toward the left to leave room for lower notes. Press **B** or click **2× Standard** for **Bass** (C3 to C4). This range shifts the required span down by a fixed amount so very low notes fit the frame while keeping the doubled distance between semitones. Switching ranges affects only new strings.
* **Resize older layouts.** Saved files open at their original size. Use **Layout → Double string lengths** to expand them as far as the frame allows without changing their pitches. Check for overlaps and drag to reposition. Ctrl+Z reverses the expansion. Save under a new name to keep the original.
* **Move a string.** Drag its middle with the mouse. For the previous gestures, press **L** for **Classic**. Pinch a string anywhere and wait for the gold ring. Move that hand up or down for pitch, and pinch and drag with the other hand to move the string. Release the gold pinch to save. Classic drawing needs two pinches throughout and a steady pitch before either hand can release. Press **L** again for Live.
* **Avoid unwanted draws.** If the two pinches start too far apart, relax both hands before trying again. Lock the layout during a performance.
* **Lock & play** before using both hands to perform. Point an open index finger at the upper-right button for just over half a second. Wait for the purple **LOCKED** indicator. The layout stays in Draw and both hands can sweep or pull without editing. The Play tab is still for presets.
* **Unlock to edit** by moving away from the button, then holding a pinch over it for 0.8 seconds with only one hand in view. Release the pinch to resume editing. A click or **A** also toggles the lock. A loaded, nonempty layout opens locked.
* **Skip a string** in Play or when locked. Make a loose fist. Once **MUTED** appears, glide past the unwanted string. Open beside the target, then sweep across it. Each hand works independently. Hold **Shift** to silence both hands while moving.
* **Older layouts** keep their saved scale. Press **C** to draw chromatically without changing the existing notes. **N** starts a blank chromatic layout. You can choose a different scale under **Settings → New string scale**.
* Use **Ctrl+S** before quitting to save your layout. **Ctrl+O** opens saved JSON layouts in Draw. Earlier version 1 JSON layouts remain compatible.

### Choose a note

![Ready to place a note using simulated pinch points](docs/ready.png)

### Pluck while retuning

The right hand lengthens the string from F♯4 to E4. The left index finger plucks it. The gold label shows a change of two semitones.

![Tuning an existing string by two semitones with a simulated pinch](docs/tune.png)

### Lock the layout

![The locked custom layout and the upper-right unlock control](docs/locked.png)

## Webcam setup in 0.2.7

Camera preview and hand inference run independently. Only the latest submitted camera frame is shared with the local detector. Your mirrored picture should appear even while the models are loading. Windows tries DirectShow first and then Media Foundation if the first driver reports an error. The default OpenCV engine reads both TFLite models from the bundled hands.task file. It can recognize hands without loading the MediaPipe DLL. If an engine raises an exception, the app tries the other engine.

1. Launch **Start_AirStrings.bat**. Wait for **Live / OpenCV** or **Live / MediaPipe** at the upper left. If you have no picture, open **Settings**, choose a different **Video input** or **Camera driver**, then click **Start / restart camera**. Camera numbers are candidate device indices. They do not indicate that a specific device is connected. Camera settings apply to the current session.
2. Press **P** to calibrate. Select **Draw**, start two close pinches and open the left. Stretch the right pinch to tune. Pluck with the left hand. After **Ready**, open the right pinch to place the string.
3. If the preview works but tracking stalls, try switching **Preferred tracker** in **Settings**, then restart the camera there. If you see **0 hands**, improve lighting, make both hands larger in the frame and keep your wrists visible. Sensitivity affects gesture thresholds once the hands have been found.
4. If neither driver opens your camera, close other camera apps and test the device in the Windows Camera app. Close that app again before retrying. Check desktop camera access in Windows privacy settings. The Settings panel includes the latest failure and the startup log includes lines beginning with [video] and [hands]. The log contains no frames or hand coordinates.

## First launch on Windows

1. If you have 64-bit Windows Python 3.11, 3.12, 3.13 or 3.14, try launching directly. Otherwise install [Python 3.12 x64](https://www.python.org/downloads/release/python-31210/) with the Python launcher enabled. A WSL-only install does not provide Windows Python. Extract the entire ZIP into a writable folder, for example under Documents.
2. Double-click **Start_AirStrings.bat**. It creates a private .venv alongside the source and installs dependencies using pip. Internet is required on the first launch. The window stays open if setup fails.
3. Allow camera access for desktop apps if Windows prompts you. Click the C4 string to check audio, then sweep your index finger up through the left bank. Press **K** to try all 12 notes in the screenshot above.
4. Use the same launcher next time. The camera models and pre-rendered piano keys are bundled in assets. No camera frames leave your computer. The app does not record video or audio.

To skip the webcam on first launch, open PowerShell in the extracted folder containing main.py and run the following command.

```powershell
.\Start_AirStrings.bat --no-camera
```

## Startup help for v0.2.7

* Extract into a **fresh** folder. Do not copy the old .venv. The launcher checks the Python launcher, common installation folders and PATH. From a Windows command prompt, run `py --list` to see registered interpreters.
* If you see “Windows could not find a supported 64-bit Python”, use the installer in step 1. Run `py -3.12 --version` in a new terminal to confirm it worked.
* The Python bootstrap writes **AirStrings-startup.log** in this folder on each attempt. Copy the last lines before trying again. Redact personal paths before sharing diagnostics.
* If setup completes but the window closes, open **Safe_Mode.bat**. It starts without camera, audio or OpenGL. The normal launcher uses software rendering with audio and camera on.
* OpenCV is the default hand tracker. MediaPipe Tasks is available as a second engine. JAX and TinySoundFont are not required at runtime.

## Edit and perform

* Keep both wrists in frame. A longer string gives a lower pitch. Place a string at any angle. Loss of tracking during creation does not count as a release.
* During playback, sweep either index finger across the string between its endpoints. A light touch within the contact zone is enough. You can also pinch near the string, pull perpendicular to it and release. A faster sweep or longer pull gives a louder strike.
* While editing, drag a string with the mouse to move it. Scroll over it or while dragging to retune by semitones. Release the mouse to keep the edit. Right-click near its middle to remove it. Select **Layout → Copy preset into Draw** to edit a copy of the Play layout. Undo restores the previous custom arrangement.
* While drawing, drag from empty space with the mouse to add a string. Click a string to play it. In Play you can also sweep across several strings by dragging.
* Saved layouts include string positions, notes and the selected scale. The app opens on the starter layout after restart. Sensitivity settings last only for the current session. Layout recovery covers committed edits in Draw.

## Controls

| Key or control | Action |
| --- | --- |
| Space | Switch between the preset and custom layouts |
| Hold Shift | Move both hands without triggering new notes |
| P | Calibrate both pinches with the webcam |
| B | Switch Standard and Bass for new strings |
| L | Switch Live and Classic gestures |
| A | Lock or unlock the custom layout |
| C | Enable chromatic drawing, keeping all existing notes |
| K | Open the chromatic preset in Play, C4 through B4 |
| ↑ / ↓ | Raise or lower the last string in Draw by one semitone |
| N / R / T | Blank stage / C major starter / Twin banks |
| 1 through 9, then 0 | Strike the first ten strings in creation order |
| On-screen piano | Play individual notes. The keyboard shifts to show the last note. |
| Ctrl+Z | Undo a layout change |
| Ctrl+S / Ctrl+O | Save / open JSON layout |
| F11 / H | Toggle fullscreen / hide or restore controls |
| Esc | Cancel an active edit, lock the layout, restore hidden controls or exit fullscreen |
| Settings | Pinch sensitivity, note hold, pluck sensitivity, new-string scale, video dimming, all-finger sweeps, skeleton, trails and pitch previews |
| Stop camera / Start camera | Switch between webcam and mouse-only operation |

## Calibration and troubleshooting

* **No tracking** — use even front lighting, show both wrists, separate your hands and avoid overlapping fingers. Check Windows camera privacy permissions and close other apps using the device. Retry the camera, or try a different camera index with the command below.
* **Missed notes** — move your index finger across the string rather than along it. Set pluck sensitivity to 65–75 if needed. Use **Lock & play** for two-handed performance.
* **Pinch problems** — raise **Pinch sensitivity** if the rings fail to appear, or lower it if relaxed fingers count as pinches. Start at 50 and change in steps of 5. This control is independent of pluck sensitivity. Keep both wrists visible and avoid crossing hands. Small jitter in the gap between your fingers is filtered. A short interruption pauses editing and a longer loss of the tuning hand cancels the unsaved edit.
* **No second string** — look for **EDITING**. Open both hands and bring the pinch points within about 7.5% of the stage width. Pinch again and stretch. Start away from two separate strings. Pinching two different strings at once cancels the draw gesture to avoid adding an unwanted string.
* **Corner control** — keep the index fingertip inside the button until the ring fills. Move away before switching again. For unlocking, keep your other hand out of frame. Press **H** to restore hidden controls, or use **A**. When the layout reaches 24 strings, unlock it to tune or remove a string.
* **False notes** — decrease sensitivity. Start with index-only sweeps. Higher pluck sensitivity accepts slower sweeps. A stationary fingertip should not repeat a note. Hand occlusion, low frame rates and fast movement can still produce missed or extra notes.
* **Timing** — compare a click with a gesture. Wired headphones or speakers help isolate Bluetooth delay. The UI requests updates every 16 ms. Camera, inference and playback latency depend on your hardware.
* **No sound** — check the system default output and app volume. Restart the app after switching outputs. If the footer shows Audio off, check the launcher console for errors. The app stays usable without an output device.
* **Blank stage or driver issues** — use the default software renderer. OpenGL is now opt-in with --gpu.
* **Package error** — check the interpreter version and Windows x64 architecture. If an import reports missing MSVC libraries, install the Microsoft Visual C++ x64 runtime. Use a short writable extraction path. Run the manual install below to see full errors. A local policy blocking a native Python package may require your administrator.
* **Moving the app** — extract a fresh copy at the new location and copy your saved JSON layouts separately. Virtual environments use machine-specific paths.

```powershell
.\Start_AirStrings.bat --camera 1
.\Start_AirStrings.bat --software
.\Start_AirStrings.bat --no-camera --silent
```

## Developer setup

From the project directory in PowerShell, substitute your Python version for -3.11 if appropriate. No environment activation is required.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe main.py
```

* **core/** handles mirrored video capture, palm association, smoothing, pinch hysteresis and finite-segment crossings. The camera publishes video directly. The tracker processes the most recent frame available and publishes its own time-stamped results. OpenCV uses sparse optical flow to update palm crops between searches. The network measures fingertips anew on each processed frame. Older frames are discarded.
* **instrument/** owns geometry, scale quantisation, strike control, damped string motion, JSON validation and sampled piano output. Coordinates are complex numbers in a fixed 1280 × 720 plane. The two pinches must start within 96 stage units and stretch to at least 240. Standard uses inverse length up to A4 at 480 units, then 12 units per semitone to E6 at 252. Bass adds 560 units to the measured span before pitch conversion. The live voice interpolates the stereo piano sample at a continuously changing rate and keeps its playback position between blocks. Layout loading still accepts strings as short as 72 units. Scale snapping and a small pitch dead band limit jitter. The range is C3 through E6. Presets can set pitch independently of length. There are up to 24 strings.
* **graphics/** draws trails, point glows, reactive waves, particles and rings using Qt's painter. The visible oscillations are slowed for readability. Audio is independent of the animation.
* **ui/** provides Qt desktop controls, the camera stage and a playable keyboard. **config.py** holds defaults. **presets/** includes three editable layouts. **tests/** includes simulated input, real model initialisation, PCM sample checks, SDL dummy audio and offscreen Qt integration tests.
* **Audio** loads 41 pre-rendered keys from the General MIDI acoustic grand piano patch. To rebuild the bank separately, use Python 3.12 with TinySoundFont 0.3.7 and NumPy installed and run python -m dev.build_bank. Pygame-ce mixes 32 regular voices at 44.1 kHz. A pair of reserved channels alternates successive live attacks. Strike strength scales level. Each note has a fixed decay. This version has no pedal, MIDI export or recording.

## Verification and credits

The source was exercised on Linux using Qt offscreen, simulated video capture, both local inference engines, SDL dummy audio and a digital recording of the mixer output. Tests included forced tracker and audio process exits. The Windows heap corruption reported on 0.2.6 could not be reproduced here. Windows x64 wheel resolution was checked for Python 3.11 through 3.14. Live Windows camera operation, GPU rendering, audible output and latency still require a physical hardware check. This release is source with a Windows launcher, not a compiled executable.

The bundled unmodified **TimGM6mb.sf2** instrument bank is credited to Tim Brechbill and David Bolton. See assets/TimGM6mb-COPYRIGHT.txt and assets/GPL-2.txt for its distribution terms and source information. The bank contains instrument samples. No songs are included. Third-party Python packages retain their respective licenses.
