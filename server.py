#!/usr/bin/env python3
"""The Nightingale Affair: game server. Python 3 standard library only.

Run:  sudo python3 server.py            (party, port 80)
Test: python3 server.py --test          (port 8080, fast clock, ?net=alpha|bravo allowed)
"""
import json, os, random, secrets, shutil, subprocess, sys, threading, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

import game_data as G

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULTS = {
    "port": 80,
    "players": 6,
    "moles": "auto",          # "auto" = 1 mole for 4-5 guests, 2 for 6-8; or 1 or 2
    "evidence_rounds": 4,
    "interval_min_s": 540,       # 9 minutes
    "interval_max_s": 720,       # 12 minutes
    "window_start_s": 180,
    "window_round_s": 150,
    "window_final_s": 300,
    "last_chance_s": 90,
    "lock_between_windows": True,
    "admin_pin": "1963",
    # How the server tells which network a phone is on, by the start of its IP address.
    # BRAVO phones reach the Pi through the travel router, so they all appear as the router's cable address.
    "network_prefixes": {"alpha": ["10.10.1."], "bravo": ["10.10.0.3"]},
    "audio_device": "",          # e.g. "plughw:CARD=Headphones"; blank = try that, then default
    "time_scale": 1.0,
    "test_mode": False,
    "state_file": "state.json",
}
CFG = dict(DEFAULTS)
cfg_path = os.path.join(HERE, "config.json")
if os.path.exists(cfg_path):
    CFG.update(json.load(open(cfg_path)))
if "--test" in sys.argv:
    CFG.update({"port": 8080, "time_scale": float(os.environ.get("NG_SCALE", "0.05")),
                "test_mode": True, "state_file": "state_test.json"})


def dur(key):
    return CFG[key] * CFG["time_scale"]


LOCK = threading.RLock()
S = {}


def seats():
    return int(S.get("seats") or CFG["players"])


def mole_count(n):
    """How many moles for a table of n: the host's setting, or 1 for 4-5 guests and 2 for 6-8."""
    want = S.get("moles_setting", CFG["moles"])
    k = G.default_moles(n) if str(want) == "auto" else int(want)
    return max(1, min(k, 2, (n - 1) // 2))


def fresh_state(keep=None):
    keep = keep or {}
    return {
        "seats": keep.get("seats", CFG["players"]),
        "moles_setting": keep.get("moles_setting", CFG["moles"]),
        "game_id": secrets.token_hex(4),
        "phase": "lobby",          # lobby | playing | lastchance | reveal
        "chime": 0,
        "window_until": 0, "next_chime_at": 0, "lastchance_until": 0,
        "paused": False, "paused_left": 0,
        "players": {},             # token -> {name, net, char, role}
        "order": [],
        "secret": None,
        "delivered": {"alpha": {}, "bravo": {}},
        "pending_forgeries": [],
        "forgeries": [], "polygraphs": [],
        "used_polygraph": [], "used_forge": [],
        "chat": [],
        "votes": {}, "arrested": [], "guess": None,
        "winner": None, "reason": "",
    }


def save():
    tmp = os.path.join(HERE, CFG["state_file"] + ".tmp")
    with open(tmp, "w") as f:
        json.dump(S, f)
    os.replace(tmp, os.path.join(HERE, CFG["state_file"]))


def load():
    global S
    p = os.path.join(HERE, CFG["state_file"])
    if os.path.exists(p):
        try:
            S = json.load(open(p))
            return
        except Exception:
            pass
    S = fresh_state()


# ---------------------------------------------------------------- sound
def play(kind):
    f = os.path.join(HERE, "sounds", f"{kind}.wav")
    if not os.path.exists(f):
        print(f"[chime] {kind} (no sound file)")
        return
    cmds = []
    if shutil.which("aplay"):
        dev = CFG["audio_device"]
        if dev:
            cmds.append(["aplay", "-q", "-D", dev, f])
        else:
            cmds.append(["aplay", "-q", "-D", "plughw:CARD=Headphones", f])
            cmds.append(["aplay", "-q", f])
    if shutil.which("afplay"):
        cmds.append(["afplay", f])
    if shutil.which("paplay"):
        cmds.append(["paplay", f])

    def run():
        for c in cmds:
            try:
                if subprocess.run(c, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30).returncode == 0:
                    return
            except Exception:
                pass
        print(f"[chime] {kind} (could not play audio)")
    threading.Thread(target=run, daemon=True).start()


# ---------------------------------------------------------------- game flow
def final_chime():
    return CFG["evidence_rounds"] + 2


def round_of(chime):
    """Evidence round delivered at a chime (chime 1 = roles, last chime = final bulletin)."""
    return max(0, chime - 1)


def next_interval():
    return random.uniform(CFG["interval_min_s"], CFG["interval_max_s"]) * CFG["time_scale"]


def start_game():
    toks = list(S["order"])
    for attempt in range(8):
        chars = random.sample(G.CHAR_IDS, len(toks))
        mole_toks = random.sample(toks, mole_count(len(toks)))
        for t, c in zip(toks, chars):
            S["players"][t]["char"] = c
            S["players"][t]["role"] = "mole" if t in mole_toks else "loyal"
        plist = [{"token": t, "net": S["players"][t]["net"], "role": S["players"][t]["role"]} for t in toks]
        mole_chars = [S["players"][t]["char"] for t in mole_toks]
        try:
            S["secret"] = G.generate(mole_chars, plist, CFG["evidence_rounds"], chars)
            break
        except RuntimeError:
            continue
    else:
        raise Err("The house couldn't deal the evidence. Please press Begin again.")
    S["secret"]["moles"] = mole_toks
    S["phase"] = "playing"
    do_chime()


def deliver_bulletins(r):
    for net in ("alpha", "bravo"):
        items = [dict(c) for c in S["secret"]["bulletins"][net].get(str(r), [])]
        forged = [f for f in S["pending_forgeries"] if f["net"] == net]
        for f in forged:
            for i, it in enumerate(items):  # replace a filler, never the main clue
                if it["kind"] == "filler":
                    items[i] = dict(f["clue"])
                    break
            else:
                items.append(dict(f["clue"]))
            f["round"] = r
            S["forgeries"].append(f)
        S["pending_forgeries"] = [f for f in S["pending_forgeries"] if f["net"] != net]
        random.shuffle(items)
        S["delivered"][net][str(r)] = items


def do_chime():
    now = time.time()
    S["chime"] += 1
    c = S["chime"]
    if c == 1:
        S["window_until"] = now + dur("window_start_s")
        S["next_chime_at"] = now + next_interval()
        play("chime")
    elif c < final_chime():
        deliver_bulletins(round_of(c))
        S["window_until"] = now + dur("window_round_s")
        S["next_chime_at"] = now + next_interval()
        play("chime")
    else:
        deliver_bulletins(round_of(c))
        S["window_until"] = now + dur("window_final_s")
        S["next_chime_at"] = 0
        play("final")
    save()


def check_networks():
    nets = {S["players"][t]["net"] for t in S["order"]}
    if len(nets) < 2:
        raise Err("Everyone is on the same network. Hand out cards from both stations, ALPHA and BRAVO.")


def resolve_votes():
    tally = {t: 0 for t in S["order"]}
    for picks in S["votes"].values():
        for t in picks:
            if t in tally:
                tally[t] += 1
    S["tally"] = tally
    counts = sorted(tally.values(), reverse=True)
    moles = set(S["secret"]["moles"])
    threshold = counts[len(moles) - 1] if len(counts) >= len(moles) else 0
    arrested = [t for t, v in tally.items() if v >= threshold and v > 0]
    S["arrested"] = arrested
    if set(arrested) == moles:
        S["phase"] = "lastchance"
        S["lastchance_until"] = time.time() + dur("last_chance_s")
        play("chime")
    else:
        innocent = [t for t in arrested if t not in moles]
        escaped = [t for t in moles if t not in arrested]
        if innocent:
            S["reason"] = "An innocent guest was arrested. The moles slip away in the confusion."
        else:
            S["reason"] = "A mole escaped arrest." if len(moles) > 1 else "The mole escaped arrest."
        if escaped and innocent:
            S["reason"] = "An innocent guest was arrested, and " + ("a mole" if len(moles) > 1 else "the mole") + " walked free."
        finish("moles")
    save()


def the_moles():
    return "The mole was" if len(S["secret"]["moles"]) == 1 else "The moles were"


def finish(winner, reason=None):
    S["winner"] = winner
    if reason:
        S["reason"] = reason
    S["phase"] = "reveal"
    play("final")
    save()


def tick():
    while True:
        time.sleep(0.5)
        with LOCK:
            if S.get("paused"):
                continue
            now = time.time()
            if S["phase"] == "playing":
                if S["chime"] == final_chime():
                    all_voted = len(S["votes"]) >= len(S["order"])
                    if now >= S["window_until"] or all_voted:
                        resolve_votes()
                elif S["next_chime_at"] and now >= S["next_chime_at"]:
                    do_chime()
            elif S["phase"] == "lastchance" and now >= S["lastchance_until"]:
                finish("loyal", f"{the_moles()} arrested, and failed to find the microfilm.")


# ---------------------------------------------------------------- views
def char_public(t):
    p = S["players"][t]
    c = G.CHAR[p["char"]]
    return {"seat": t[:8], "player": p["name"], "char": c["id"], "name": c["name"], "title": c["title"],
            "room": c["room"], "smoker": c["smoker"], "russian": c["russian"],
            "car": c["car"], "glasses": c["glasses"]}


def seat_to_token(seat):
    for t in S["order"]:
        if t[:8] == seat:
            return t
    return None


def window_open(now):
    if S["phase"] in ("lastchance", "reveal"):
        return True
    return S["phase"] == "playing" and now < S["window_until"]


def view(token):
    now = time.time()
    me = S["players"].get(token)
    base = {"game_id": S["game_id"], "phase": S["phase"], "players_needed": seats(),
            "moles_count": len(S["secret"]["moles"]) if S.get("secret") else mole_count(seats()),
            "joined": [S["players"][t]["name"] for t in S["order"]], "paused": S.get("paused", False)}
    if not me:
        base["me"] = None
        return base
    net = me["net"]
    base["me"] = {"name": me["name"], "net": net, "net_label": G.NETWORK_LABEL[net]}
    if S["phase"] == "lobby":
        return base

    c = S["chime"]
    is_open = window_open(now)
    base.update({"chime": c, "final_chime": final_chime(), "window_open": is_open,
                 "window_left": max(0, int(S["window_until"] - now)) if S["phase"] == "playing" else 0})
    ch = G.CHAR[me["char"]]
    base["me"].update({"char": ch["id"], "char_name": ch["name"], "title": ch["title"], "intro": ch["intro"],
                       "seat": token[:8]})
    if CFG["lock_between_windows"] and not is_open and not S.get("paused"):
        base["locked"] = True
        return base

    role = me["role"]
    base["me"]["role"] = role
    moles = S["secret"]["moles"]
    if role == "mole":
        base["me"]["partners"] = [char_public(t) for t in moles if t != token]
    base["guests"] = [char_public(t) for t in S["order"]]

    r_now = round_of(c)
    ev = []
    for r in range(1, r_now + 1):
        rs = str(r)
        entry = {"round": r, "final": r == CFG["evidence_rounds"] + 1,
                 "bulletin": S["delivered"][net].get(rs, []), "private": None, "film": []}
        pc = S["secret"]["private"].get(token, {}).get(rs)
        if pc:
            entry["private"] = {"source": pc["source"], "text": pc["text"]}
        for i in S["secret"]["film"].get(token, {}).get(rs, []):
            entry["film"].append(f"The microfilm is NOT {G.MICROFILM_SPOTS[i][0].lower() + G.MICROFILM_SPOTS[i][1:]}.")
        entry["bulletin"] = [{"source": b["source"], "text": b["text"]} for b in entry["bulletin"]]
        ev.append(entry)
    base["evidence"] = list(reversed(ev))
    base["microfilm_spots"] = G.MICROFILM_SPOTS

    playing = S["phase"] == "playing"
    base["powers"] = {
        "polygraph_open": playing and 3 <= c < final_chime() + 1 and token not in S["used_polygraph"],
        "polygraph_used": token in S["used_polygraph"],
        "polygraph_from": 3,
        "my_polygraphs": [{"target_name": p["target_name"], "text": p["text"]}
                          for p in S["polygraphs"] if p["by"] == token],
    }
    if role == "mole":
        mole_forged = [f for f in S["pending_forgeries"] + S["forgeries"] if f["by"] in moles]
        base["powers"].update({
            "forge_open": playing and c in (4, 5) and c < final_chime() and token not in S["used_forge"],
            "forge_used": token in S["used_forge"],
            "forge_options": S["secret"]["forge_options"],
            "team_forgeries": [{"net": f["net"], "text": f["clue"]["text"],
                                "by": G.CHAR[S["players"][f["by"]]["char"]]["name"]} for f in mole_forged],
        })
        base["chat"] = S["chat"][-80:]

    if c == final_chime() and playing:
        base["vote_open"] = True
        base["my_vote"] = S["votes"].get(token)
        base["votes_in"] = len(S["votes"])
    if S["phase"] == "lastchance":
        base["lastchance_left"] = max(0, int(S["lastchance_until"] - now))
        base["arrested"] = [char_public(t) for t in S["arrested"]]
    if S["phase"] == "reveal":
        base["reveal"] = reveal()
    return base


def reveal():
    moles = S["secret"]["moles"]

    def nm(t):
        return f'{G.CHAR[S["players"][t]["char"]]["name"]} ({S["players"][t]["name"]})'
    return {
        "winner": S["winner"], "reason": S["reason"],
        "moles": [nm(t) for t in moles],
        "arrested": [nm(t) for t in S["arrested"]],
        "tally": [{"who": nm(t), "votes": S.get("tally", {}).get(t, 0),
                   "net": G.NETWORK_LABEL[S["players"][t]["net"]]} for t in S["order"]],
        "votes": [{"by": nm(t), "picked": [nm(x) for x in picks]} for t, picks in S["votes"].items()],
        "microfilm": G.MICROFILM_SPOTS[S["secret"]["microfilm"]],
        "guess": G.MICROFILM_SPOTS[S["guess"]["spot"]] if S.get("guess") else None,
        "forgeries": [{"by": nm(f["by"]), "net": G.NETWORK_LABEL[f["net"]], "round": f.get("round"),
                       "text": f["clue"]["text"]} for f in S["forgeries"] + S["pending_forgeries"]],
        "polygraphs": [{"by": nm(p["by"]), "target": nm(p["target"]), "text": p["text"]} for p in S["polygraphs"]],
    }


# ---------------------------------------------------------------- actions
class Err(Exception):
    pass


def detect_net(ip, override=None):
    if CFG["test_mode"] and override in ("alpha", "bravo"):
        return override
    for net, prefixes in CFG["network_prefixes"].items():
        if any(ip.startswith(p) for p in prefixes):
            return net
    if CFG["test_mode"]:
        return random.choice(["alpha", "bravo"])
    return None


def act(action, body, ip):
    token = body.get("token") or ""
    me = S["players"].get(token)
    if action == "join":
        name = " ".join(str(body.get("name", "")).split())[:20]
        if not name:
            raise Err("Please enter your name.")
        for t in S["order"]:
            p = S["players"][t]
            if p["name"].lower() == name.lower():
                if p.get("released"):
                    p.pop("released")
                    save()
                    return {"token": t}
                raise Err("That name is taken. Try another, or ask the host to release your seat.")
        if S["phase"] != "lobby":
            raise Err("The game has already started.")
        if len(S["order"]) >= seats():
            raise Err("The table is full. Ask the host to add a seat.")
        net = detect_net(ip, body.get("net"))
        if not net:
            raise Err("Your phone isn't on a game network. Scan the Wi-Fi code on your card first.")
        t = secrets.token_hex(12)
        S["players"][t] = {"name": name, "net": net}
        S["order"].append(t)
        save()
        return {"token": t}
    if not me:
        raise Err("You're not seated at this table. Reload the page and join.")
    if action == "start":
        if S["phase"] != "lobby":
            raise Err("Already started.")
        if len(S["order"]) != seats():
            raise Err(f"Waiting for all {seats()} guests to join.")
        check_networks()
        start_game()
        return {}
    now = time.time()
    if S["phase"] == "playing" and CFG["lock_between_windows"] and not window_open(now):
        raise Err("The channel is closed until the next chime.")
    c = S["chime"]
    if action == "polygraph":
        if token in S["used_polygraph"]:
            raise Err("You've already used your polygraph.")
        if S["phase"] != "playing" or c < 3:
            raise Err("The polygraph isn't available yet.")
        target = seat_to_token(body.get("target", ""))
        if not target or target == token:
            raise Err("Choose another guest.")
        got = [v for r, v in S["secret"]["private"].get(target, {}).items() if int(r) <= round_of(c)]
        text = random.choice(got)["text"] if got else "The subject has received no private evidence yet."
        S["used_polygraph"].append(token)
        S["polygraphs"].append({"by": token, "target": target, "text": text,
                                "target_name": G.CHAR[S["players"][target]["char"]]["name"]})
        save()
        return {"text": text}
    if action == "forge":
        if me["role"] != "mole":
            raise Err("Not available.")
        if token in S["used_forge"]:
            raise Err("You've already sent your forged cable.")
        if S["phase"] != "playing" or c not in (4, 5) or c >= final_chime():
            raise Err("Forged cables can only be sent during the 3rd and 4th evidence rounds.")
        net = body.get("net")
        idx = body.get("option")
        opts = S["secret"]["forge_options"].get(net)
        if not opts or not isinstance(idx, int) or not 0 <= idx < len(opts):
            raise Err("Choose a cable.")
        if any(f["net"] == net for f in S["pending_forgeries"]):
            raise Err("Your accomplice has already forged that network's next bulletin. Pick the other network.")
        S["used_forge"].append(token)
        S["pending_forgeries"].append({"by": token, "net": net, "clue": opts[idx]})
        save()
        return {}
    if action == "chat":
        if me["role"] != "mole":
            raise Err("Not available.")
        text = str(body.get("text", "")).strip()[:300]
        if text:
            S["chat"].append({"from": G.CHAR[me["char"]]["name"], "text": text, "ts": now})
            save()
        return {}
    if action == "vote":
        if S["phase"] != "playing" or c != final_chime():
            raise Err("Voting isn't open.")
        picks = [seat_to_token(s) for s in body.get("picks", [])]
        if len(picks) != len(S["secret"]["moles"]) or len(set(picks)) != len(picks) or None in picks or token in picks:
            raise Err(f"Choose exactly {len(S['secret']['moles'])} other guest(s).")
        S["votes"][token] = picks
        save()
        return {}
    if action == "guess":
        if S["phase"] != "lastchance" or me["role"] != "mole":
            raise Err("Not available.")
        spot = body.get("spot")
        if not isinstance(spot, int) or not 0 <= spot < len(G.MICROFILM_SPOTS):
            raise Err("Choose a hiding place.")
        S["guess"] = {"by": token, "spot": spot}
        if spot == S["secret"]["microfilm"]:
            finish("moles", f"{the_moles()} arrested, but found the microfilm first. The moles win!")
        else:
            finish("loyal", f"{the_moles()} arrested, and the last guess for the microfilm was wrong.")
        return {}
    raise Err("Unknown action.")


def admin(action, body):
    global S
    if str(body.get("pin")) != str(CFG["admin_pin"]):
        raise Err("Wrong PIN.")
    now = time.time()
    if action == "chime_now" and S["phase"] == "playing" and S["chime"] < final_chime():
        do_chime()
    elif action == "end_vote" and S["phase"] == "playing" and S["chime"] == final_chime():
        resolve_votes()
    elif action == "pause" and not S.get("paused"):
        S["paused"] = True
        S["paused_at"] = now
    elif action == "resume" and S.get("paused"):
        shift = now - S.pop("paused_at", now)
        S["paused"] = False
        for k in ("window_until", "next_chime_at", "lastchance_until"):
            if S.get(k):
                S[k] += shift
    elif action == "reset":
        S = fresh_state(S)
    elif action == "set_seats":
        if S["phase"] != "lobby":
            raise Err("The guest list can only change before the game starts.")
        n = int(body.get("seats", 0))
        if not G.MIN_GUESTS <= n <= G.MAX_GUESTS:
            raise Err(f"Choose between {G.MIN_GUESTS} and {G.MAX_GUESTS} guests.")
        if n < len(S["order"]):
            raise Err(f"{len(S['order'])} guests have already joined. Remove someone first.")
        S["seats"] = n
    elif action == "set_moles":
        if S["phase"] != "lobby":
            raise Err("The number of moles can only change before the game starts.")
        m = str(body.get("moles", "auto"))
        if m not in ("auto", "1", "2"):
            raise Err("Choose auto, 1 or 2.")
        S["moles_setting"] = m if m == "auto" else int(m)
    elif action == "close_list":
        if S["phase"] != "lobby":
            raise Err("The game has already started.")
        if len(S["order"]) < G.MIN_GUESTS:
            raise Err(f"At least {G.MIN_GUESTS} guests need to join first.")
        S["seats"] = len(S["order"])
    elif action == "begin":
        if S["phase"] != "lobby":
            raise Err("The game has already started.")
        if len(S["order"]) < G.MIN_GUESTS:
            raise Err(f"At least {G.MIN_GUESTS} guests need to join first.")
        S["seats"] = len(S["order"])
        check_networks()
        start_game()
    elif action == "release":
        name = str(body.get("name", "")).lower()
        for t in S["order"]:
            if S["players"][t]["name"].lower() == name:
                S["players"][t]["released"] = True
    elif action == "remove" and S["phase"] == "lobby":
        name = str(body.get("name", "")).lower()
        for t in list(S["order"]):
            if S["players"][t]["name"].lower() == name:
                S["order"].remove(t)
                S["players"].pop(t)
    save()
    return {
        "phase": S["phase"], "chime": S["chime"], "final_chime": final_chime(), "paused": S.get("paused", False),
        "next_chime_in": int(S["next_chime_at"] - now) if S.get("next_chime_at") and S["phase"] == "playing" else None,
        "window_left": max(0, int(S["window_until"] - now)) if S["phase"] == "playing" else 0,
        "players": [{"name": S["players"][t]["name"], "released": S["players"][t].get("released", False)}
                    for t in S["order"]],
        "seats": seats(), "min_seats": G.MIN_GUESTS, "max_seats": G.MAX_GUESTS,
        "moles_setting": S.get("moles_setting", CFG["moles"]),
        "moles": len(S["secret"]["moles"]) if S.get("secret") else mole_count(seats()),
        "per_network": {n: sum(1 for t in S["order"] if S["players"][t]["net"] == n) for n in ("alpha", "bravo")},
        "votes_in": len(S["votes"]),
    }


# ---------------------------------------------------------------- http
class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def ranged(self, path, ctype):
        """Serve a file with byte-range support (iPhones need it to play video)."""
        with open(path, "rb") as f:
            data = f.read()
        rng = self.headers.get("Range", "")
        if rng.startswith("bytes="):
            a, _, b = rng[6:].partition("-")
            start = int(a) if a else max(0, len(data) - int(b or 0))
            end = min(int(b), len(data) - 1) if (a and b) else len(data) - 1
            chunk = data[start:end + 1]
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{len(data)}")
        else:
            chunk = data
            self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(len(chunk)))
        self.end_headers()
        self.wfile.write(chunk)

    def static(self, name, ctype):
        p = os.path.join(HERE, "static", name)
        with open(p, "rb") as f:
            self.send(200, f.read(), ctype)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path in ("/", "/index.html"):
            return self.static("index.html", "text/html; charset=utf-8")
        if u.path == "/admin":
            return self.static("admin.html", "text/html; charset=utf-8")
        if u.path == "/keepawake.mp4":
            return self.ranged(os.path.join(HERE, "static", "keepawake.mp4"), "video/mp4")
        if u.path in ("/sounds/chime.wav", "/sounds/final.wav"):
            with open(os.path.join(HERE, u.path.lstrip("/")), "rb") as f:
                return self.send(200, f.read(), "audio/wav")
        if u.path == "/api/state":
            tok = parse_qs(u.query).get("token", [""])[0]
            with LOCK:
                return self.send(200, view(tok))
        if u.path == "/api/whoami":
            return self.send(200, {"net": detect_net(self.client_address[0], parse_qs(u.query).get("net", [None])[0]),
                                   "test": CFG["test_mode"]})
        self.send(404, {"error": "not found"})

    def do_POST(self):
        u = urlparse(self.path)
        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return self.send(400, {"error": "Bad request."})
        try:
            with LOCK:
                if u.path.startswith("/api/admin/"):
                    return self.send(200, admin(u.path.rsplit("/", 1)[1], body))
                if u.path.startswith("/api/"):
                    return self.send(200, act(u.path.rsplit("/", 1)[1], body, self.client_address[0]))
        except Err as e:
            return self.send(400, {"error": str(e)})
        self.send(404, {"error": "not found"})


def main():
    load()
    threading.Thread(target=tick, daemon=True).start()
    srv = ThreadingHTTPServer(("0.0.0.0", CFG["port"]), H)
    print(f"The Nightingale Affair is running on port {CFG['port']}"
          f"{' (TEST MODE: fast clock)' if CFG['test_mode'] else ''}. Admin page: /admin")
    srv.serve_forever()


if __name__ == "__main__":
    main()
