#!/usr/bin/env python3
"""Movix -> Discord Rich Presence (macOS). Stdlib only.

Reads the window title of the Movix Safari web app (via System Events)
and mirrors it to Discord over the local IPC socket.
"""
from urllib.parse import urlparse, unquote
import json, os, re, socket, struct, subprocess, sys, time, uuid, glob

CONFIG_PATH = os.path.expanduser("~/.config/movix-drp/config.json")
DEFAULTS = {
    "client_id": "1585617184820957287",  # Discord Application ID
    "app_process_name": "Movix",          # process name of the dock web app
    "poll_seconds": 5,
    "title_strip": [r"\s*[-|–—•·]\s*Movix.*$", r"^Movix\s*[-|–—•·]\s*"],
    "idle_titles": ["", "Movix", "Accueil", "Home"],
    "watching_prefix": r"^(Regarder|Watch(ing)?)\s+",
    "name_override": True,                # titre dans l'en-tête « Regarde … » (champ name)
    "generic_title_regex": "streaming gratuit|films et s[ée]ries en streaming",
    "generic_image_regex": "banner|logo|favicon|apple-touch|icon|og[-_]?image|default|placeholder",
    "tmdb_api_key": "",                   # clé gratuite TMDB (v3, ou jeton v4 « eyJ… ») : titre FR + affiche exacts via l'id dans l'adresse
    "poster_lookup": True,                # cherche l'affiche par titre (iTunes Search, sans clé) si la page n'en fournit pas
    "large_image": "",                    # fallback asset key uploaded in the Discord app (optional)
    "source": "auto",                     # auto | extension | webapp (needs Accessibility) | safari (no Accessibility)
    "extension_port": 47321,
    "safari_host": "movix.ninja",
}

def load_config():
    cfg = dict(DEFAULTS)
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH) as f:
            cfg.update(json.load(f))
    return cfg

def log(*a):
    print(time.strftime("%H:%M:%S"), *a, file=sys.stderr, flush=True)

# ---- window title -----------------------------------------------------------
def safari_tab_title(cfg):
    """Title of a Safari tab whose host is Movix. Needs only the Automation prompt, no Accessibility."""
    script = (
        'if application "Safari" is not running then return "__CLOSED__"\n'
        'set out to ""\n'
        'tell application "Safari"\n'
        '  repeat with w in windows\n'
        '    repeat with t in tabs of w\n'
        '      set out to out & (URL of t) & "\\t" & (name of t) & "\\n"\n'
        '    end repeat\n'
        '  end repeat\n'
        'end tell\n'
        'return out')
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=10)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip())
    host = cfg["safari_host"].lower()
    for line in r.stdout.splitlines():
        url, _, name = line.partition("\t")
        h = urlparse(url).hostname or ""
        if h == host or h.endswith("." + host):
            return name.strip()
    return "__CLOSED__"

# ---- Safari extension feed (works with the Dock web app) --------------------
VERSION = "1.5"
LAST = {}
CFG = {}
EXT = {"state": None, "at": 0.0}

def start_extension_server(port):
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    import threading
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            try:
                n = int(self.headers.get("Content-Length", 0))
                EXT["state"], EXT["at"] = json.loads(self.rfile.read(n)), time.time()
                self.send_response(204)
            except Exception:
                self.send_response(400)
            self.send_header("Access-Control-Allow-Origin", "*"); self.end_headers()
        def do_OPTIONS(self):
            self.send_response(204)
            for k, v in (("Access-Control-Allow-Origin", "*"), ("Access-Control-Allow-Headers", "Content-Type"),
                         ("Access-Control-Allow-Methods", "POST")):
                self.send_header(k, v)
            self.end_headers()
        def log_message(self, *a): pass
    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

GOOD = {"title": None}

SLUG_SKIP = {"watch", "tv", "movie", "movies", "film", "films", "serie", "series", "season", "saison", "episode",
             "player", "stream", "streaming", "details", "detail", "title", "media", "show", "shows", "fr"}

def url_slug_title(url):
    try:
        segs = [x for x in urlparse(url or "").path.split("/") if x]
    except Exception:
        return None
    for seg in reversed(segs):
        seg = unquote(seg)
        if seg.isdigit() or seg.lower() in SLUG_SKIP or len(seg) < 3 or re.fullmatch(r"[0-9a-f-]{20,}", seg, re.I):
            continue
        t = re.sub(r"^\d+[-_]", "", seg).replace("-", " ").replace("_", " ").strip()
        if t and not t.isdigit():
            return t.title()
    return None

TMDB = {}

def tmdb_info(url, cfg):
    """(titre, affiche) depuis l'id TMDB présent dans l'adresse /watch/<type>/<id>/... Envoie à TMDB : l'id + la clé."""
    key = cfg.get("tmdb_api_key")
    m = re.search(r"/(?:watch/)?(tv|anime|serie|series|movie|movies|film|films)/(\d+)", url or "")
    if not key or not m:
        return None
    kind = "movie" if m.group(1) in ("movie", "movies", "film", "films") else "tv"
    ck = (kind, m.group(2))
    hit = TMDB.get(ck)
    if hit and (hit[0] or time.time() - hit[1] < 300):
        return hit[0]
    info = None
    try:
        import urllib.request
        req_url = f"https://api.themoviedb.org/3/{kind}/{m.group(2)}?language=fr-FR"
        headers = {}
        if key.startswith("eyJ"):
            headers["Authorization"] = "Bearer " + key
        else:
            req_url += "&api_key=" + key
        with urllib.request.urlopen(urllib.request.Request(req_url, headers=headers), timeout=6) as r:
            d = json.load(r)
        title = d.get("name") or d.get("title")
        date = d.get("first_air_date") or d.get("release_date") or ""
        if title:
            if date[:4]:
                title += f" ({date[:4]})"
            pp = d.get("poster_path")
            info = (title, f"https://image.tmdb.org/t/p/w500{pp}" if pp else None)
        log("TMDB", kind, m.group(2), "->", info)
    except Exception as e:
        log("TMDB échec :", e)
    TMDB[ck] = (info, time.time())
    return info

def extension_title(cfg=None):
    st = EXT["state"]
    alive = bool(st) and time.time() - EXT["at"] <= 20
    if alive != LAST.get("ext_alive"):
        LAST["ext_alive"] = alive
        log("extension Safari : " + ("données reçues" if alive else "plus de données (>20 s)"))
    if not alive:
        return None
    cfg = cfg or CFG
    ti = tmdb_info(st.get("url"), cfg)
    if ti:
        GOOD["title"] = ti[0]
        return ti[0]
    gen = re.compile(cfg["generic_title_regex"], re.I)
    cands = list(st.get("titles") or []) + [st.get("title", "")]
    key = json.dumps(cands + [st.get("url")], ensure_ascii=False)
    if key != LAST.get("title_cands"):
        LAST["title_cands"] = key
        log("titres candidats :", json.dumps(cands, ensure_ascii=False), "| url :", st.get("url"))
    for t in cands:
        if t and not gen.search(t):
            GOOD["title"] = t
            return t
    slug = url_slug_title(st.get("url"))
    if slug:
        log("titre générique -> titre déduit de l'adresse :", slug)
        GOOD["title"] = slug
        return slug
    if GOOD["title"]:
        return GOOD["title"]       # garder le dernier bon titre
    if st.get("playing") or st.get("current") is not None:
        return "Lecture en cours"    # dernier recours : ne pas rester vide pendant une lecture
    log("aucun titre exploitable (tous génériques)")
    return ""

POSTERS = {}

def lookup_poster(title, cfg):
    """Affiche film/série par titre via l'API iTunes Search (publique). Seul le titre est envoyé."""
    if not cfg["poster_lookup"] or not title:
        return None
    name = re.sub(r"\s*\((\d{4})\)\s*$", "", title).strip()
    if name in POSTERS:
        return POSTERS[name]
    url = None
    try:
        import urllib.request, urllib.parse
        for media, entity in (("movie", "movie"), ("tvShow", "tvSeason")):
            q = urllib.parse.urlencode({"term": name, "media": media, "entity": entity, "country": "fr", "limit": 5})
            with urllib.request.urlopen("https://itunes.apple.com/search?" + q, timeout=6) as r:
                res = json.load(r).get("results", [])
            for it in res:
                nm = (it.get("trackName") or it.get("collectionName") or "").lower()
                if name.lower() in nm and it.get("artworkUrl100"):
                    url = re.sub(r"/\d+x\d+bb", "/600x600bb", it["artworkUrl100"]); break
            if url: break
    except Exception as e:
        log("recherche d'affiche échouée :", e)
    POSTERS[name] = url
    log("affiche trouvée par titre :", name, "->", url)
    return url

def pick_image(st, cfg):
    bad = re.compile(cfg["generic_image_regex"], re.I)
    for u in (st.get("images") or []) + ([st["image"]] if st.get("image") else []):
        if u.startswith("https://") and len(u) <= 256 and not bad.search(u):
            return u
    return None

def get_title(cfg):
    src = cfg["source"]
    if src in ("auto", "extension"):
        t = extension_title()
        if t is not None:
            return t
        if src == "extension":
            return "__CLOSED__"
    if src in ("auto", "webapp"):
        try:
            t = window_title(cfg["app_process_name"])
            if t != "__CLOSED__" or src == "webapp":
                return t
        except Exception as e:
            if src == "webapp":
                raise
            if not LAST.get("webapp_err"):
                LAST["webapp_err"] = True
                log("app du Dock illisible sans Accessibilité (", str(e)[:80], ") -> lecture via extension/Safari")
    return safari_tab_title(cfg)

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
    return t[:128], None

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
        resp = self._recv()
        if resp.get("evt") == "ERROR" or "error" in str(resp.get("data", ""))[:200].lower():
            log("Discord a refusé :", json.dumps(resp, ensure_ascii=False)[:500])
        return resp

    def close(self):
        if self.sock:
            try: self.sock.close()
            except OSError: pass
        self.sock = None

# ---- main -------------------------------------------------------------------
def main():
    cfg = load_config(); CFG.update(cfg)
    if "--debug" in sys.argv:
        t = get_title(cfg)
        print("title:", repr(t), "->", parse(t, cfg) if t != "__CLOSED__" else "app fermée")
        return
    if not cfg["client_id"]:
        sys.exit(f"client_id manquant dans {CONFIG_PATH}")
    log(f"movix-drp {VERSION} démarré (source={cfg['source']}, port={cfg['extension_port']})")
    if cfg["source"] in ("auto", "extension"):
        start_extension_server(cfg["extension_port"])
    dc, last, started = Discord(cfg["client_id"]), None, None
    while True:
        try:
            title = get_title(cfg)
            parsed = None if title == "__CLOSED__" else parse(title, cfg)
            if parsed != last:
                last, started = parsed, int(time.time())
            if dc.sock is None and not dc.connect():
                time.sleep(15); continue
            if parsed is None:
                dc.set(None)
            else:
                st = EXT["state"] if extension_title() is not None else None
                state = parsed[1]
                if st and state is None:
                    extra = " ".join(filter(None, [st.get("url")] + list(st.get("titles") or []) + [
                                     (st.get("media") or {}).get("title"), (st.get("media") or {}).get("album")]))
                    m = (re.search(r"\bS(\d{1,2})\s*[ .:_-]?\s*E(\d{1,3})\b", extra, re.I) or
                         re.search(r"(?:saison|season|s)[/ =_-]*(\d+)[/ &_-]*(?:[ée]pisode|episode|ep|e)[/ =_-]*(\d+)", extra, re.I))
                    if m:
                        state = f"Saison {int(m.group(1))} · Épisode {int(m.group(2))}"
                ts = {"start": started}
                if st and st.get("current") is not None:
                    if st.get("playing"):
                        ts = {"start": int(time.time()) - st["current"]}
                        if st.get("duration"):
                            ts["end"] = ts["start"] + st["duration"]
                    else:
                        ts, state = None, ((state + " · ") if state else "") + "⏸ en pause"
                ti = tmdb_info(st.get("url"), cfg) if st else None
                img = (ti[1] if ti else None) or (pick_image(st, cfg) if st else None) or lookup_poster(parsed[0], cfg)
                cand = json.dumps({"titles": (st or {}).get("titles"), "images": (st or {}).get("images"), "url": (st or {}).get("url")}, ensure_ascii=False)
                if cand != LAST.get("cand"):
                    LAST["cand"] = cand
                    log("candidats reçus de l'extension :", cand, "-> image choisie :", img)
                assets = {"large_text": parsed[0][:128]}
                if img or cfg["large_image"]:
                    assets["large_image"] = img or cfg["large_image"]
                if cfg["name_override"]:
                    act = {"type": 3, "name": parsed[0], "assets": assets, "status_display_type": 0}
                    if state:
                        act["details"] = state
                else:
                    act = {"type": 3, "details": parsed[0], "assets": assets, "status_display_type": 2}
                    if state:
                        act["state"] = state
                if ts:
                    act["timestamps"] = ts
                key = json.dumps({k: v for k, v in act.items() if k != "timestamps"}, sort_keys=True)
                if key != LAST.get("act"):
                    LAST["act"] = key
                    log("envoyé à Discord :", json.dumps(act, ensure_ascii=False))
                dc.set(act)
        except (ConnectionError, BrokenPipeError, OSError):
            dc.close()
        except Exception as e:
            print("erreur:", e, file=sys.stderr)
        time.sleep(cfg["poll_seconds"])

if __name__ == "__main__":
    main()
