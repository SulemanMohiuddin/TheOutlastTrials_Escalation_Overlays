MURKOFF TRIAL TERMINAL — WINDOWS / STEAM / OBS
===================================================

WHAT'S INCLUDED
- Compact Murkoff / Outlast Trials-inspired trial monitor overlay.
- Live trial counter with restrained signal-lock, scan sweep, and reset animations when the number changes.
- Manual trial-name entry through the local control page.
- Global hotkeys: F8 next, F9 previous, F10 reset, F11 hide/show.
- Remembers the current number and trial name in state.json.
- OCR is completely removed. No Tesseract, screen capture, or automatic reading.

INSTALLATION
1. Extract this ZIP to a permanent folder, for example:
   Documents\OutlastEscalationTerminal
2. Install Python 3.10 or newer for Windows. Enable "Add Python to PATH".
3. Double-click start_counter.bat.
   The first launch installs the small keyboard dependency automatically.
4. Keep the black console window open while using the overlay.

CONTROL PANEL
Open:
http://127.0.0.1:8765/control

Enter the current trial name manually and press "Update trial name".
You can also set the trial number, increment/decrement, reset, and hide/show
the overlay from this page.

OBS SETUP
1. In OBS, add a Browser source.
2. URL:
   http://127.0.0.1:8765/
3. Set Width: 520
   Set Height: 154
4. Enable "Shutdown source when not visible": OFF.
5. Enable "Refresh browser when scene becomes active": optional.
6. Resize and position the terminal in your scene. The overlay is designed as a compact horizontal panel (520 × 154) so it stays legible without occupying a large portion of the stream. Resize proportionally in OBS.

HOTKEYS
F8  = Next trial (+1)
F9  = Previous trial (-1; minimum is 1)
F10 = Reset to trial 1 and clear the trial name
F11 = Hide/show the terminal overlay

If global hotkeys are blocked, close the app and run start_counter.bat as
Administrator. The control page buttons will still work without hotkeys.

CUSTOMIZATION
- Edit config.json to change the server port or hotkeys.
- Restart the app after editing config.json.
- The server binds to 127.0.0.1 only (your own computer).

NOTES
- This is a visual counter, not a game integration.
- It does not read game memory or capture the game screen.
- Trial names are manual by design.
- The overlay uses local/system fonts and does not require an internet connection.
