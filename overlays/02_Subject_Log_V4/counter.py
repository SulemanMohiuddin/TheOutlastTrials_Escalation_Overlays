import json
import threading
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse

BASE = Path(__file__).resolve().parent
CONFIG_PATH = BASE / "config.json"
STATE_PATH = BASE / "state.json"

def read_json(path, fallback):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return fallback

config = read_json(CONFIG_PATH, {})
state_lock = threading.RLock()
state = read_json(STATE_PATH, {
    "trial": int(config.get("initial_trial", 1)),
    "trial_name": "",
    "visible": True,
    "revision": 1,
})
state.setdefault("trial", int(config.get("initial_trial", 1)))
state.setdefault("trial_name", "")
state.setdefault("visible", True)
state.setdefault("revision", 1)

def save_state():
    with state_lock:
        STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")

def update(**changes):
    with state_lock:
        state.update(changes)
        state["revision"] += 1
        snapshot = dict(state)
    save_state()
    return snapshot

def perform_action(action):
    with state_lock:
        trial = int(state.get("trial", 1))
        if action == "next":
            trial = min(9999, trial + 1)
        elif action == "previous":
            trial = max(1, trial - 1)
        elif action == "reset":
            trial = 1
            state["trial_name"] = ""
        elif action == "toggle":
            state["visible"] = not bool(state.get("visible", True))
        state["trial"] = trial
        state["revision"] += 1
    save_state()

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def send_data(self, status, body, content_type="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/state":
            with state_lock:
                snapshot = dict(state)
            return self.send_data(200, json.dumps(snapshot))
        if path in ("/", "/overlay.html"):
            return self.send_data(200, (BASE / "overlay.html").read_bytes(),
                                  "text/html; charset=utf-8")
        if path == "/control":
            return self.send_data(200, (BASE / "control.html").read_bytes(),
                                  "text/html; charset=utf-8")
        if path == "/preview.png":
            preview = BASE / "terminal_preview.png"
            if preview.exists():
                return self.send_data(200, preview.read_bytes(), "image/png")
        return self.send_data(404, "Not found", "text/plain; charset=utf-8")

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError):
            return self.send_data(400, '{"error":"Invalid JSON"}')

        if path == "/api/action":
            action = payload.get("action", "")
            if action not in {"next", "previous", "reset", "toggle"}:
                return self.send_data(400, '{"error":"Unknown action"}')
            perform_action(action)
        elif path == "/api/name":
            name = str(payload.get("name", ""))[:100].strip()
            update(trial_name=name)
        elif path == "/api/trial":
            try:
                trial = max(1, min(9999, int(payload.get("trial", 1))))
            except (TypeError, ValueError):
                return self.send_data(400, '{"error":"Trial must be a number"}')
            update(trial=trial)
        else:
            return self.send_data(404, '{"error":"Not found"}')

        with state_lock:
            snapshot = dict(state)
        return self.send_data(200, json.dumps(snapshot))

def start_hotkeys():
    try:
        import keyboard
    except Exception as exc:
        print("[HOTKEY] Could not load keyboard support:", exc)
        print("[HOTKEY] You can still use the control page.")
        return

    keys = config.get("hotkeys", {})
    mapping = {
        keys.get("next", "F8"): lambda: perform_action("next"),
        keys.get("previous", "F9"): lambda: perform_action("previous"),
        keys.get("reset", "F10"): lambda: perform_action("reset"),
        keys.get("toggle", "F11"): lambda: perform_action("toggle"),
    }
    for key, callback in mapping.items():
        try:
            keyboard.add_hotkey(key, callback, suppress=False)
            print(f"[HOTKEY] {key} registered")
        except Exception as exc:
            print(f"[HOTKEY] Could not register {key}: {exc}")

    keyboard.wait()

def main():
    host = config.get("host", "127.0.0.1")
    port = int(config.get("port", 8765))
    server = ThreadingHTTPServer((host, port), Handler)

    print("")
    print("MURKOFF // ESCALATION TERMINAL")
    print(f"OBS overlay : http://127.0.0.1:{port}/")
    print(f"Control page: http://127.0.0.1:{port}/control")
    print("F8 next | F9 previous | F10 reset | F11 hide/show")
    print("OCR is not used. Enter trial names manually in the control page.")
    print("Keep this window open while streaming.")
    print("")

    threading.Thread(target=start_hotkeys, daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        server.server_close()

if __name__ == "__main__":
    main()
