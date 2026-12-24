#!/usr/bin/env python3
"""Movix -> Discord Rich Presence (macOS). Stdlib only.

Reads the window title of the Movix Safari web app (via System Events)
and mirrors it to Discord over the local IPC socket.
"""
import json, os, re, socket, struct, subprocess, sys, time, uuid, glob

CONFIG_PATH = os.path.expanduser("~/.config/movix-drp/config.json")
DEFAULTS = {
    "client_id": "",                      # Discord Application ID (required)
    "app_process_name": "Movix",          # process name of the dock web app
    "poll_seconds": 5,
    "title_strip": [r"\s*[-|–—•·]\s*Movix.*$", r"^Movix\s*[-|–—•·]\s*"],
    "idle_titles": ["", "Movix", "Accueil", "Home"],
    "watching_prefix": r"^(Regarder|Watch(ing)?)\s+",
    "large_image": "movix",               # asset key uploaded in the Discord app
    "show_when_closed": False,
}

def load_config():
    cfg = dict(DEFAULTS)
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH) as f:
            cfg.update(json.load(f))
    return cfg

# ---- window title -----------------------------------------------------------
def window_title(proc):
    script = (
        'tell application "System Events"\n'
        f'  if not (exists process "{proc}") then return "__CLOSED__"\n'
        f'  tell process "{proc}"\n'
        '    if (count of windows) is 0 then return ""\n'
        '    return name of front window\n'
        '  end tell\n'
        'end tell')
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=10)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() + "  (Autorise Terminal/Python dans Réglages > Confidentialité > Accessibilité)")
    return r.stdout.strip()

def parse(title, cfg):
    """Return (details, state) or None when idle."""
    t = title
    for pat in cfg["title_strip"]:
        t = re.sub(pat, "", t).strip()
    if t in cfg["idle_titles"]:
        return None
    t = re.sub(cfg["watching_prefix"], "", t, flags=re.I).strip()
    m = re.search(r"\bS(\d{1,2})\s*[ .:-]?\s*E(\d{1,3})\b", t, re.I) or \
        re.search(r"(?:saison|season)\s*(\d+).{0,12}?(?:[ée]pisode|ep\.?)\s*(\d+)", t, re.I)
    if m:
        name = (t[:m.start()] + t[m.end():]).strip(" -–—:|")
        return (name or t)[:128], f"Saison {int(m.group(1))} · Épisode {int(m.group(2))}"
    return t[:128], "Sur Movix"

# ---- Discord IPC ------------------------------------------------------------
class Discord:
    def __init__(self, client_id):
        self.client_id, self.sock = client_id, None

    def _paths(self):
        bases = [os.environ.get("TMPDIR", "/tmp"), "/tmp"]
        for b in bases:
            for i in range(10):
                yield os.path.join(b, f"discord-ipc-{i}")

    def _send(self, op, payload):
        data = json.dumps(payload).encode()
        self.sock.sendall(struct.pack("<II", op, len(data)) + data)

    def _recv(self):
        hdr = self.sock.recv(8)
        if len(hdr) < 8:
            raise ConnectionError("closed")
        op, n = struct.unpack("<II", hdr)
        buf = b""
        while len(buf) < n:
            buf += self.sock.recv(n - len(buf))
        return json.loads(buf)

    def connect(self):
        for p in self._paths():
            if not os.path.exists(p):
                continue
            s = socket.socket(socket.AF_UNIX)
            try:
                s.connect(p)
            except OSError:
                s.close(); continue
            self.sock = s
            self._send(0, {"v": 1, "client_id": self.client_id})
            self._recv()
            return True
        return False

    def set(self, activity):
        self._send(1, {"cmd": "SET_ACTIVITY",
                       "args": {"pid": os.getpid(), "activity": activity},
                       "nonce": str(uuid.uuid4())})
        self._recv()

    def close(self):
        if self.sock:
            try: self.sock.close()
            except OSError: pass
        self.sock = None

# ---- main -------------------------------------------------------------------
def main():
    cfg = load_config()
    if "--debug" in sys.argv:
        t = window_title(cfg["app_process_name"])
        print("title:", repr(t), "->", parse(t, cfg) if t != "__CLOSED__" else "app fermée")
        return
    if not cfg["client_id"]:
        sys.exit(f"client_id manquant dans {CONFIG_PATH}")
    dc, last, started = Discord(cfg["client_id"]), None, None
    while True:
        try:
            title = window_title(cfg["app_process_name"])
            parsed = None if title == "__CLOSED__" else parse(title, cfg)
            if parsed != last:
                last, started = parsed, int(time.time())
            if dc.sock is None and not dc.connect():
                time.sleep(15); continue
            if parsed is None:
                dc.set(None)
            else:
                act = {"details": parsed[0], "state": parsed[1],
                       "timestamps": {"start": started},
                       "assets": {"large_image": cfg["large_image"], "large_text": "Movix"}}
                dc.set(act)
        except (ConnectionError, BrokenPipeError, OSError):
            dc.close()
        except Exception as e:
            print("erreur:", e, file=sys.stderr)
        time.sleep(cfg["poll_seconds"])

if __name__ == "__main__":
    main()
