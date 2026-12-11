import json, threading, time, re, difflib, os, sys
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse
from io import BytesIO

BASE = Path(__file__).resolve().parent
CONFIG_PATH = BASE / "config.json"
STATE_PATH = BASE / "state.json"

def load_json(path, fallback):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return fallback

config = load_json(CONFIG_PATH, {})
state_lock = threading.RLock()
state = load_json(STATE_PATH, {
    "trial": int(config.get("initial_trial", 1)),
    "trial_name": "", "detected": False, "visible": True, "revision": 1
})
state.setdefault("revision", 1)
state.setdefault("visible", True)
state.setdefault("detected", False)
state.setdefault("trial_name", "")
state.setdefault("trial", int(config.get("initial_trial", 1)))
state.setdefault("ocr_waiting_for_clear", False)
state.setdefault("ocr_rearm_from", "")
state["highest_trial"] = max(1, min(9999, int(state.get("highest_trial", state.get("trial", 1)))))
stop_event = threading.Event()

def save_state():
    with state_lock:
        STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")

def update(**kwargs):
    with state_lock:
        state.update(kwargs)
        state["revision"] += 1
        snapshot = dict(state)
    save_state()
    return snapshot

def rearm_ocr_locked():
    """Prepare OCR to identify the next title without reusing the old one."""
    previous_name = str(state.get("trial_name", "")).strip()
    # Preserve the original blocked title if the user increments more than once
    # before the game transitions away from that title screen.
    already_waiting = bool(state.get("ocr_waiting_for_clear"))
    blocked_name = str(state.get("ocr_rearm_from", "")).strip() if already_waiting else ""
    if not blocked_name and state.get("detected"):
        blocked_name = previous_name
    state["ocr_rearm_from"] = blocked_name
    state["ocr_waiting_for_clear"] = bool(blocked_name)
    state["trial_name"] = ""
    state["detected"] = False

def action(name):
    with state_lock:
        old_n = int(state.get("trial", 1))
        n = old_n
        if name == "up": n += 1
        elif name == "down": n = max(1, n - 1)
        elif name == "reset":
            n = 1
            state["trial_name"] = ""
            state["detected"] = False
            state["ocr_waiting_for_clear"] = False
            state["ocr_rearm_from"] = ""
        elif name == "toggle": state["visible"] = not state.get("visible", True)
        if n > old_n:
            rearm_ocr_locked()
        state["trial"] = n
        state["highest_trial"] = max(int(state.get("highest_trial", 1)), n)
        state["revision"] += 1
    save_state()

def normalize(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()

def find_trial_name(ocr_text, names, threshold=0.72):
    text = normalize(ocr_text)
    if not text:
        return None
    best, best_score = None, 0.0
    for name in names:
        target = normalize(name)
        if not target:
            continue
        if target in text:
            return name
        # Compare OCR words in short windows to tolerate OCR punctuation/errors.
        words = text.split()
        target_words = target.split()
        span = max(1, len(target_words))
        for i in range(max(1, len(words) - span + 1)):
            chunk = " ".join(words[i:i + span + 2])
            score = difflib.SequenceMatcher(None, target, chunk).ratio()
            if score > best_score:
                best, best_score = name, score
    return best if best_score >= threshold else None

def ocr_loop():
    ocr_cfg = config.get("ocr", {})
    if not ocr_cfg.get("enabled", True):
        print("[OCR] Disabled in config.json")
        return
    try:
        import mss
        import pytesseract
        from PIL import Image, ImageOps, ImageEnhance
    except Exception as e:
        print("[OCR] Dependencies unavailable:", e)
        return
    tess = ocr_cfg.get("tesseract_cmd", "")
    if tess and Path(tess).exists():
        pytesseract.pytesseract.tesseract_cmd = tess
    elif os.name == "nt":
        print("[OCR] Tesseract not found at configured path. Install it or update config.json.")
        return
    region = ocr_cfg.get("region", {})
    monitor_index = int(ocr_cfg.get("monitor", 1))
    interval = float(ocr_cfg.get("interval_seconds", 1.4))
    threshold = float(ocr_cfg.get("min_match_score", 0.72))
    last_match, same_count = "", 0
    print("[OCR] Watching screen for known trial names. Use control page to add names.")
    while not stop_event.is_set():
        try:
            with mss.mss() as sct:
                monitors = sct.monitors
                idx = min(max(monitor_index, 1), len(monitors)-1)
                mon = dict(monitors[idx])
                if int(region.get("width", 0)) > 0 and int(region.get("height", 0)) > 0:
                    mon = {"left":int(region["left"]), "top":int(region["top"]),
                           "width":int(region["width"]), "height":int(region["height"])}
                shot = sct.grab(mon)
                img = Image.frombytes("RGB", shot.size, shot.rgb)
                img = ImageOps.grayscale(img)
                img = ImageEnhance.Contrast(img).enhance(1.8)
                # OCR both normal and enlarged frame; title text may be small.
                img = img.resize((img.width*2, img.height*2))
                txt = pytesseract.image_to_string(img, config="--psm 11")
                names = config.get("trial_names", [])
                match = find_trial_name(txt, names, threshold)

                # After a trial increase, do not immediately rediscover the title
                # that was on screen before the increase. Wait for it to disappear,
                # or accept a different title as soon as it is stable.
                with state_lock:
                    waiting_for_clear = bool(state.get("ocr_waiting_for_clear"))
                    blocked_match = str(state.get("ocr_rearm_from", ""))

                if waiting_for_clear:
                    if match is None:
                        update(ocr_waiting_for_clear=False, ocr_rearm_from="")
                        last_match, same_count = "", 0
                        stop_event.wait(interval)
                        continue
                    if blocked_match and normalize(match) == normalize(blocked_match):
                        last_match, same_count = "", 0
                        stop_event.wait(interval)
                        continue
                    # A different trial title is already visible; begin matching it.
                    update(ocr_waiting_for_clear=False, ocr_rearm_from="")
                    last_match, same_count = "", 0

                if match:
                    if match == last_match:
                        same_count += 1
                    else:
                        last_match, same_count = match, 1
                    # Require two consecutive reads to avoid a one-frame false match.
                    if same_count >= 2:
                        with state_lock:
                            changed = state.get("trial_name") != match or not state.get("detected")
                        if changed:
                            update(trial_name=match, detected=True)
                            print("[OCR] Trial name:", match)
                else:
                    last_match, same_count = "", 0
        except Exception as e:
            print("[OCR] Capture/read error:", e)
            time.sleep(2)
        stop_event.wait(interval)

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def send(self, code, body, content_type="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/state":
            with state_lock: data = dict(state)
            return self.send(200, json.dumps(data))
        if path == "/api/config":
            safe = {"trial_names":config.get("trial_names",[])}
            return self.send(200, json.dumps(safe))
        if path in ("/", "/overlay.html"):
            return self.send(200, (BASE/"overlay.html").read_bytes(), "text/html; charset=utf-8")
        if path == "/control":
            return self.send(200, (BASE/"control.html").read_bytes(), "text/html; charset=utf-8")
        return self.send(404, "Not found", "text/plain")
    def do_POST(self):
        path = urlparse(self.path).path
        try:
            length = int(self.headers.get("Content-Length","0"))
            data = json.loads(self.rfile.read(length) or b"{}")
        except Exception:
            return self.send(400, '{"error":"invalid json"}')
        if path == "/api/action":
            action(data.get("action",""))
        elif path == "/api/name":
            update(trial_name=str(data.get("name",""))[:100], detected=False)
        elif path == "/api/trial":
            new_trial = max(1, min(9999, int(data.get("trial",1))))
            with state_lock:
                old_trial = int(state.get("trial", 1))
                highest = max(int(state.get("highest_trial", 1)), new_trial)
                if new_trial > old_trial:
                    rearm_ocr_locked()
            update(trial=new_trial, highest_trial=highest)
        elif path == "/api/highest":
            highest_trial = max(1, min(9999, int(data.get("highest_trial", 1))))
            update(highest_trial=highest_trial)
        elif path == "/api/names":
            names = [str(x).strip()[:100] for x in data.get("trial_names",[]) if str(x).strip()]
            config["trial_names"] = names
            CONFIG_PATH.write_text(json.dumps(config, indent=2), encoding="utf-8")
        else:
            return self.send(404, '{"error":"not found"}')
        with state_lock: snapshot = dict(state)
        return self.send(200, json.dumps(snapshot))

def hotkey_loop():
    try:
        import keyboard
    except Exception as e:
        print("[HOTKEY] keyboard package unavailable:", e)
        return
    keys = config.get("hotkeys", {})
    mapping = {
        keys.get("next","F8"): lambda: action("up"),
        keys.get("previous","F9"): lambda: action("down"),
        keys.get("reset","F10"): lambda: action("reset"),
        keys.get("toggle","F11"): lambda: action("toggle")
    }
    for key, fn in mapping.items():
        try:
            keyboard.add_hotkey(key, fn, suppress=False, trigger_on_release=False)
            print("[HOTKEY]", key, "registered")
        except Exception as e:
            print("[HOTKEY] Could not register", key, ":", e)
    stop_event.wait()
    keyboard.unhook_all()

def main():
    host = config.get("host","127.0.0.1")
    port = int(config.get("port",8765))
    print("MURKOFF ESCALATION COUNTER")
    print("OBS overlay: http://127.0.0.1:%d/" % port)
    print("Control panel: http://127.0.0.1:%d/control" % port)
    threading.Thread(target=hotkey_loop, daemon=True).start()
    threading.Thread(target=ocr_loop, daemon=True).start()
    server = ThreadingHTTPServer((host,port), Handler)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally:
        stop_event.set()
        server.server_close()

if __name__ == "__main__":
    main()
