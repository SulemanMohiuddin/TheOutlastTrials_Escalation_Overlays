MURKOFF ESCALATION COUNTER — Windows / Steam / OBS
=================================================

WHAT THIS PACKAGE DOES
- Transparent Outlast Trials-inspired OBS Browser Source overlay.
- Trial number counter and detected trial-name line.
- Global hotkeys: F8 next, F9 previous, F10 reset to Trial 1, F11 hide/show.
- Local control page for manual trial-number and highest-trial correction, trial-name correction, and editing the OCR name dictionary.
- Saves the current counter state and manually adjustable highest-trial record in state.json.

IMPORTANT LIMITATION
This is a screen-OCR prototype, not game telemetry. It does not read game memory,
inject into the game, or guarantee that a trial name is always visible. OCR can only
recognize a title that is visibly rendered on screen. It matches against the editable
trial-name list in config.json / the Control page. Add the exact names that appear
in your game. If the objective screen only shows an objective sentence and not the
trial title, OCR cannot infer the title from that sentence unless you add a matching
alias or use the manual correction field.

INSTALL
1. Extract this folder somewhere permanent, e.g. Documents\OutlastCounter.
2. Install Python 3.10+ for Windows (enable "Add Python to PATH").
3. Install Tesseract OCR for Windows. The Tesseract documentation links to the
   UB Mannheim Windows installer:
   https://tesseract-ocr.github.io/tessdoc/Installation.html
4. If Tesseract installs somewhere else, edit config.json and change
   ocr.tesseract_cmd to the full path of tesseract.exe.
5. Double-click start_counter.bat. Allow the first pip install to finish.
   Keep the console window open while using the overlay.
6. Open the Control page at http://127.0.0.1:8765/control to test the counter
   and correct/add trial names.
7. In OBS: Sources > + > Browser.
   URL: http://127.0.0.1:8765/
   Width: 900
   Height: 220
   Enable Shutdown source when not visible: OFF
   Use custom frame rate: ON, 30 FPS
8. Place/resize the Browser Source where you want it in your scene.

HOTKEYS
F8 = +1 trial
F9 = -1 trial (minimum is Trial 1)
F10 = reset to Trial 1 and clear current name
F11 = hide/show overlay
The overlay displays the highest-trial record. You can set it manually from the Control page; it is retained when the current trial is reset.

If your keyboard does not have F8-F11, change the values in config.json to keys
you can press (for example ctrl+alt+up, ctrl+alt+down, ctrl+alt+home, ctrl+alt+end).
Avoid keys already used by the game or OBS. Restart the app after changing config.

MANUAL HIGHEST TRIAL
The Control page includes a separate Highest trial field. Enter a value from 1 to 9999
and select Set highest trial to update the overlay record. This value is saved in
state.json independently of the current trial number. Advancing beyond the saved
highest value automatically updates the record again.

OCR CALIBRATION
By default OCR scans the primary monitor. For better performance/reliability:
- Edit config.json > ocr > region.
- Set left/top/width/height to the rectangle containing the trial title area.
- Keep width and height at 0 to scan the full primary display.
- monitor is 1 for the primary monitor in mss.
- If using more than one display, confirm the correct monitor in config.json.

The Control page lets you maintain a list of exact trial names. The starter list is
only a convenience, not a complete or verified catalogue of every trial in the
current Escalation pool. Add/adjust entries to match the wording shown in your game.

TROUBLESHOOTING
- OCR does not start: verify Tesseract path and run "py -m pip install -r requirements.txt".
- Hotkeys do not work: try running the app normally first; if your system blocks
  global keyboard hooks, close it and run start_counter.bat as Administrator.
- Overlay not loading: ensure the console is still open and visit the URL in a browser.
- OCR false match: use a smaller OCR region, add exact trial names, or raise
  min_match_score in config.json (e.g. 0.82).
- Trial name not shown: use the Control page manual field.

PRIVACY / SAFETY
The app binds only to 127.0.0.1 (your own PC). It captures screen pixels locally
for OCR and does not upload screenshots or game data.

OCR RE-ARMING
- OCR automatically re-arms after the trial number is increased by the +1 button, F8, or manual number entry. It avoids re-reading the previous title until that title disappears or a different title appears.
