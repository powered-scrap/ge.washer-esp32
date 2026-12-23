#!/usr/bin/env python3
"""washmon - always-on recorder + LAN web view for the washer ESP32.

Recorder: holds the board's ESPHome event stream (/events), writes every change to SQLite
(monitor/washer.db): relays, level switch, phase/stage, faults, board log lines, commands,
online/offline and restarts. Washes (program cycles) get start/end/outcome, per-stage times and
fill times. Runs without any browser open (systemd user service washmon.service).

Optional: the board runs every wash and keeps its own last 40 washes without this.
Run it on any always-on computer on the same network (Linux box, Raspberry Pi, NAS) with Python 3.8+,
no extra packages. Settings via environment: WASHER_HOST (default washer.local), WASHMON_PORT (8790),
WASHMON_DB (monitor/washer.db). Board login comes from firmware/secrets.yaml (web_user/web_password).

Web: http://<this-computer's-LAN-IP>:8790/  live view, /history, /wash/<id>. Home LAN only: requests
from anything but 127.0.0.1 and private LAN ranges (192.168/16, 10/8, 172.16/12) are refused,
so VPN/overlay ranges (e.g. 100.64/10) and the internet never see it. It has no login of its own:
don't forward its port to the internet.
"""
import base64, ipaddress, json, os, re, socket, sqlite3, statistics, threading, time, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
FW = os.path.join(ROOT, "firmware")
DB = os.environ.get("WASHMON_DB", os.path.join(HERE, "washer.db"))
HOST = os.environ.get("WASHER_HOST", "washer.local")
PORT = int(os.environ.get("WASHMON_PORT", "8790"))
ALLOWED = [ipaddress.ip_network(n) for n in ("127.0.0.0/8", "192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12")]
# Names this page may be opened by (besides any IP address). Blocks DNS-rebinding: a hostile web page
# pointing its own domain at this machine. Add more with WASHMON_HOSTNAMES="name1,name2".
_hn = socket.gethostname().lower()
HOSTNAMES = {"localhost", _hn, _hn + ".local"} | {h.strip().lower() for h in os.environ.get("WASHMON_HOSTNAMES", "").split(",") if h.strip()}

RELAYS = {"Hot valve": "hot", "Cold valve": "cold", "Pump": "pump", "Motor": "motor", "Direction spin": "dir"}
LEVEL = {"Level below full": "below", "Tub full": "full", "Lid closed": "lid"}
# program steps, in firmware order (phase text "cycle: <name>")
STEPS = [("fill", "FILL"), ("wash", "AGI"), ("drain", "DRAIN"), ("spin", "SPIN"),
         ("fill (rinse)", "FILL"), ("rinse", "AGI"), ("drain", "DRAIN"),
         ("spin (between rinses)", "SPIN"), ("fill (rinse 2)", "FILL"), ("rinse 2", "AGI"), ("drain", "DRAIN"),
         ("final spin", "SPIN")]
SECOND_RINSE = range(7, 11)          # only with "Double rinse" on
PRESETS = {"heavy duty": {"Wash time": 840, "Spin time (between)": 300, "Rinse time": 360, "Final spin time": 480},
           "normal": {"Wash time": 420, "Spin time (between)": 180, "Rinse time": 420, "Final spin time": 420}}
TIME_KEYS = {1: "Wash time", 3: "Spin time (between)", 5: "Rinse time", 7: "Spin time (between)", 9: "Rinse time", 11: "Final spin time"}


# ----------------------------------------------------------------------------- config from washer.yaml
def secret(key):
    with open(os.path.join(FW, "secrets.yaml")) as f:
        for line in f:
            m = re.match(rf'\s*{key}:\s*"?([^"\n]*)"?', line)
            if m:
                return m.group(1)
    raise SystemExit(f"{key} missing from secrets.yaml")


def subs():
    out = {}
    try:
        with open(os.path.join(FW, "washer.yaml")) as f:
            for line in f:
                m = re.match(r'\s+(\w+_s|\w+_ms):\s*"(\d+)"', line)
                if m:
                    out[m.group(1)] = int(m.group(2))
    except OSError:
        pass
    return out


# ----------------------------------------------------------------------------- database
def db():
    c = sqlite3.connect(DB, timeout=10, isolation_level=None)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    return c


def init_db():
    c = db()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, ts REAL, kind TEXT, what TEXT, value TEXT, wash_id INTEGER);
    CREATE INDEX IF NOT EXISTS ev_ts ON events(ts);
    CREATE INDEX IF NOT EXISTS ev_wash ON events(wash_id);
    CREATE TABLE IF NOT EXISTS washes(id INTEGER PRIMARY KEY, start REAL, end REAL, outcome TEXT, source TEXT, temp TEXT, note TEXT);
    CREATE TABLE IF NOT EXISTS stages(id INTEGER PRIMARY KEY, wash_id INTEGER, idx INTEGER, name TEXT, kind TEXT, start REAL, end REAL, motor_s REAL);
    CREATE TABLE IF NOT EXISTS fills(id INTEGER PRIMARY KEY, wash_id INTEGER, stage TEXT, start REAL, secs REAL, outcome TEXT);
    CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT);
    """)
    for t, col in (("fills", "temp TEXT"), ("fills", "load TEXT"), ("washes", "load TEXT"),
                   ("stages", "temp TEXT"), ("stages", "load TEXT"), ("stages", "est REAL"),
                   ("stages", "pause REAL"), ("stages", "reset_s REAL"), ("stages", "program TEXT"),
                   ("stages", "pump_s REAL"), ("washes", "pump_s REAL")):
        try:
            c.execute(f"ALTER TABLE {t} ADD COLUMN {col}")
        except sqlite3.OperationalError:
            pass
    c.execute("INSERT OR IGNORE INTO settings VALUES('load','Medium')")
    # backfill context for stages recorded before these columns existed
    c.execute("UPDATE stages SET load=(SELECT load FROM washes w WHERE w.id=stages.wash_id) WHERE load IS NULL AND wash_id IS NOT NULL")
    c.execute("UPDATE stages SET temp=(SELECT temp FROM fills f WHERE f.wash_id=stages.wash_id AND f.stage=stages.name) WHERE temp IS NULL AND kind='FILL'")
    c.execute("UPDATE stages SET temp=(SELECT temp FROM washes w WHERE w.id=stages.wash_id) WHERE temp IS NULL AND kind='DRAIN' AND idx=2")
    c.close()


def setting(k, v=None):
    if v is None:
        r = q("SELECT v FROM settings WHERE k=?", (k,), one=True)
        return r["v"] if r else None
    q("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, str(v)))


LOADS = ["Small", "Medium", "Large"]     # the washer's load size knob; the ESP32 cannot read it. Set on the board ("Load size")
TEMPS = ["Warm", "Hot", "Cold"]


def board(method, path):
    auth = base64.b64encode(f"{secret('web_user')}:{secret('web_password')}".encode()).decode()
    req = urllib.request.Request(f"http://{HOST}{path}", method=method, data=b"" if method == "POST" else None,
                                 headers={"Authorization": "Basic " + auth})
    with urllib.request.urlopen(req, timeout=5) as r:
        return r.read()


LOCK = threading.Lock()


def q(sql, args=(), one=False):
    with LOCK:
        c = db()
        try:
            cur = c.execute(sql, args)
            if sql.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE")):
                return cur.lastrowid
            rows = [dict(r) for r in cur.fetchall()]
            return rows[0] if one and rows else (None if one else rows)
        finally:
            c.close()


# ----------------------------------------------------------------------------- recorder
class Recorder:
    def __init__(self):
        self.s = {}                 # entity name -> state string
        self.online = False
        self.last_ping = 0
        self.uptime = None
        self.phase = None
        self.wash = None            # open wash id
        self.stage = None           # dict(id, idx, name, kind, start)
        self.fill = None            # dict(start, stage)
        self.fault = ""
        self.since = time.time()    # online/offline since
        self.cfg = subs()
        # recorder restarted mid-wash: resume it if the board is still in that wash (decided on the first Phase)
        self.resume = q("SELECT * FROM washes WHERE end IS NULL ORDER BY id DESC LIMIT 1", one=True)

    def ev(self, kind, what, value=""):
        q("INSERT INTO events(ts,kind,what,value,wash_id) VALUES(?,?,?,?,?)", (time.time(), kind, what, str(value), self.wash))

    # -- stream
    def run(self):
        auth = base64.b64encode(f"{secret('web_user')}:{secret('web_password')}".encode()).decode()
        threading.Thread(target=self.watchdog, daemon=True).start()
        while True:
            try:
                req = urllib.request.Request(f"http://{HOST}/events", headers={"Authorization": "Basic " + auth})
                with urllib.request.urlopen(req, timeout=40) as r:
                    kind = None
                    for raw in r:
                        line = raw.decode("utf-8", "replace").rstrip("\r\n")
                        if line.startswith("event:"):
                            kind = line[6:].strip()
                        elif line.startswith("data:") and kind:
                            self.on_event(kind, line[5:].strip())
            except Exception as e:  # noqa: BLE001
                self.set_online(False, f"stream: {e.__class__.__name__}")
            time.sleep(3)

    def watchdog(self):
        while True:
            time.sleep(5)
            if self.online and time.time() - self.last_ping > 35:
                self.set_online(False, "no heartbeat for 35 s")

    def set_online(self, on, why=""):
        if on != self.online:
            self.online = on
            self.since = time.time()
            self.ev("online", "board", ("online" if on else "OFFLINE") + (f" ({why})" if why else ""))

    def on_event(self, kind, data):
        try:
            d = json.loads(data) if data.startswith("{") else data
        except ValueError:
            return
        if kind == "ping":
            self.last_ping = time.time()
            self.set_online(True)
            up = d.get("uptime") if isinstance(d, dict) else None
            if up is not None:
                if self.uptime is not None and up + 5 < self.uptime:
                    self.ev("online", "board", f"board restarted (uptime {self.uptime} s -> {up} s)")
                self.uptime = up
        elif kind == "state" and isinstance(d, dict):
            self.last_ping = time.time()
            self.set_online(True)
            self.on_state(d.get("name") or d.get("id", "").split("/")[-1], str(d.get("state")), d)
        elif kind == "log":
            msg = d if isinstance(d, str) else json.dumps(d)
            msg = re.sub(r"\x1b\[[0-9;]*m", "", msg)
            if "[washer" in msg or "[W]" in msg or "[E]" in msg:
                self.ev("log", "board", msg.strip()[:300])

    def on_state(self, name, st, d):
        old = self.s.get(name)
        self.s[name] = st
        if old == st:
            return
        if old is None and name in RELAYS or old is None and name in LEVEL:
            if name == "Pump" and st == "ON":
                self.pump_on_at = time.time()   # pump already running when the recorder (re)connects
            return      # first value after (re)start: state only, not a change
        if name == "Spray":
            if old is None:
                return
            if st == "ON":
                self.sprays = getattr(self, "sprays", 0) + 1
            self.ev("spray", "cold burst", "ON" if st == "ON" else "off")
            return
        if name == "Pump":
            now = time.time()
            if st == "ON":
                self.pump_on_at = now
            elif getattr(self, "pump_on_at", None):
                run = now - self.pump_on_at
                self.pump_on_at = None
                if self.stage:
                    self.stage["pump"] = self.stage.get("pump", 0) + run
                self.ev("pump", "pump", f"off after {run:.0f} s" + (f" (in {self.stage['name']})" if self.stage else ""))
        if name in RELAYS:
            self.ev("relay", name, st)
            if self.fill and st == "ON" and name in ("Hot valve", "Cold valve") and not self.fill.get("valve_at"):
                self.fill["valve_at"] = time.time()
        elif name in LEVEL:
            self.ev("level", name, st)
            if name == "Tub full" and st == "ON" and self.fill:
                self.end_fill("full")
            if name == "Level below full" and st == "ON" and self.stage and self.stage["kind"] == "DRAIN":
                r = time.time() - self.stage["start"] - self.stage.get("pause", 0)
                q("UPDATE stages SET reset_s=? WHERE id=? AND reset_s IS NULL", (r, self.stage["id"]))
                self.ev("level", "drain", f"switch back to not-full after {r:.0f} s of pumping")
        elif name == "Phase":
            self.on_phase(st)
        elif name in ("Manual", "Wash temperature", "Rinse temperature", "Spray temperature"):
            if old is not None:
                self.ev("command", name, st)
        elif name == "Cycle step":
            try:
                v = int(float(st.split()[0]))
            except (ValueError, IndexError):
                v = -1
            if self.wash and self.stage and 0 <= v < len(STEPS) and v != self.stage["idx"] and STEPS[v][0] == self.stage["name"]:
                q("UPDATE stages SET idx=?, est=? WHERE id=?", (v, self.target(STEPS[v][1], v), self.stage["id"]))
                self.stage["idx"] = v
        elif name == "Program":
            if self.wash and old is not None:
                n = q("SELECT COUNT(*) AS n FROM stages WHERE wash_id=?", (self.wash,), one=True)["n"]
                if n <= 1:
                    q("UPDATE washes SET source=? WHERE id=?", (st, self.wash))
                    q("UPDATE stages SET program=? WHERE wash_id=?", (st, self.wash))
        elif name == "Fault":
            if st and st != "None":
                self.fault = st
        elif (name.startswith("Spray") or name in TIME_KEYS.values() or name == "Double rinse") and old is not None:
            self.ev("command", name, st)
        elif name.startswith("Fill limit"):
            if old is not None:
                self.ev("command", name, st)

    # -- stages / washes
    def on_phase(self, ph):
        prev = self.phase
        self.phase = ph
        now = time.time()
        if self.resume:
            r, self.resume = self.resume, None
            row = q("SELECT * FROM stages WHERE wash_id=? AND end IS NULL ORDER BY id DESC LIMIT 1", (r["id"],), one=True)
            if ph.startswith("cycle: "):
                self.wash = r["id"]
                if row and row["name"] == ph[7:]:
                    self.stage = dict(id=row["id"], idx=row["idx"], name=row["name"], kind=row["kind"], start=row["start"])
                    if row["kind"] == "FILL":
                        self.fill = dict(start=row["start"], stage=row["name"], temp=None,
                                         load=self.load(), valve_at=row["start"])
                    self.ev("online", "recorder", f"recorder restarted, resumed wash #{r['id']} in '{row['name']}'")
                    return
                if row:
                    q("UPDATE stages SET end=? WHERE id=?", (now, row["id"]))
            else:
                out = {"done": "completed", "idle": "stopped"}.get(ph, ph)
                q("UPDATE washes SET end=?, outcome=? WHERE id=?", (now, out + " (seen after recorder restart)", r["id"]))
                q("UPDATE stages SET end=? WHERE wash_id=? AND end IS NULL", (now, r["id"]))
        if ph.startswith("paused: "):          # wash and stage stay open; fill timer stops
            self.ev("stage", "phase", ph)
            if self.fill:
                self.fill["paused_at"] = now
            if self.stage:
                self.stage["paused_at"] = now
            return
        if prev and prev.startswith("paused: ") and ph.startswith("cycle: ") and self.stage and self.stage["name"] == ph[7:]:
            self.ev("stage", "phase", ph + " (resumed)")
            if self.fill and self.fill.get("paused_at"):
                self.fill["pause"] = self.fill.get("pause", 0) + now - self.fill.pop("paused_at")
            if self.stage.get("paused_at"):
                self.stage["pause"] = self.stage.get("pause", 0) + now - self.stage.pop("paused_at")
            return
        self.ev("stage", "phase", ph)
        if ph.startswith("FAULT"):
            self.fault = ph[7:]
            self.ev("fault", "board", self.fault)
        elif prev and prev.startswith("FAULT"):
            self.fault = ""
        # leave the old stage
        if self.stage:
            self.close_stage(now)
        if self.fill:
            self.end_fill("fault" if ph.startswith("FAULT") else "stopped")
        if ph.startswith("cycle: "):
            name = ph[7:]
            if not self.wash:
                self.wash = q("INSERT INTO washes(start,source,temp,load) VALUES(?,?,?,?)",
                              (now, self.s.get("Program") or "normal", self.s.get("Wash temperature", ""), self.load()))
                self.ev("stage", "wash", "wash started")
            idx = self.next_idx(name)
            self.open_stage(idx, name, STEPS[idx][1] if 0 <= idx < len(STEPS) else "?", now)
        elif ph.startswith("manual: "):
            name = ph[8:]
            kind = "FILL" if name.startswith("fill") else {"drain": "DRAIN", "agitate": "AGI", "spin": "SPIN"}.get(name, "?")
            self.open_stage(-1, "manual " + name, kind, now)
        else:
            if self.wash:
                out = {"done": "completed", "idle": "stopped"}.get(ph, "fault: " + self.fault if ph.startswith("FAULT") else ph)
                q("UPDATE washes SET end=?, outcome=? WHERE id=?", (now, out, self.wash))
                self.ev("stage", "wash", f"wash ended: {out}")
                self.wash = None

    def next_idx(self, name):
        last = q("SELECT idx FROM stages WHERE wash_id=? ORDER BY id DESC LIMIT 1", (self.wash,), one=True)
        start = (last["idx"] + 1) if last else {"rinse only": 4, "spin only": 10}.get(self.s.get("Program"), 0)
        for i in range(start, len(STEPS)):
            if STEPS[i][0] == name:
                return i
        for i, (n, _) in enumerate(STEPS):
            if n == name:
                return i
        return -1

    def open_stage(self, idx, name, kind, now):
        if kind == "FILL":
            temp = name.split()[-1].capitalize() if name.startswith("manual") else self.temp_for(name)
            self.last_fill_temp = temp
        elif kind == "DRAIN":
            temp = getattr(self, "last_fill_temp", None)      # a drain empties the last fill
        else:
            temp = None
        load = self.load()
        est = self.target(kind, idx) if self.wash else None
        sid = q("INSERT INTO stages(wash_id,idx,name,kind,start,temp,load,est,program,pause) VALUES(?,?,?,?,?,?,?,?,?,0)",
                (self.wash, idx, name, kind, now, temp, load, est, self.s.get("Program") if self.wash else "manual"))
        self.stage = dict(id=sid, idx=idx, name=name, kind=kind, start=now, temp=temp, load=load, pause=0)
        if kind == "FILL":
            temp = name.split()[-1].capitalize() if name.startswith("manual") else self.temp_for(name)
            self.fill = dict(start=now, stage=name, temp=temp, load=self.load(),
                             valve_at=now if (self.s.get("Hot valve") == "ON" or self.s.get("Cold valve") == "ON") else None)

    def close_stage(self, now):
        ms = None
        try:
            ms = float(re.match(r"[\d.]+", self.s.get("Step motor seconds", "")).group(0))
        except (AttributeError, ValueError):
            pass
        pause = self.stage.get("pause", 0) + (now - self.stage["paused_at"] if self.stage.get("paused_at") else 0)
        pump = self.stage.get("pump", 0)
        if getattr(self, "pump_on_at", None):          # pump still running into the next stage: split it here
            pump += now - self.pump_on_at
            self.pump_on_at = now
        q("UPDATE stages SET end=?, motor_s=?, pause=?, pump_s=? WHERE id=?", (now, ms, pause, pump, self.stage["id"]))
        if self.wash:
            q("UPDATE washes SET pump_s=COALESCE(pump_s,0)+? WHERE id=?", (pump, self.wash))
        self.stage = None

    def end_fill(self, outcome):
        f, self.fill = self.fill, None
        if f.get("temp") in (None, "?", ""):
            f["temp"] = self.temp_for(f["stage"])
        t0 = f.get("valve_at") or f["start"]
        secs = time.time() - t0 - f.get("pause", 0) - (time.time() - f["paused_at"] if f.get("paused_at") else 0)
        q("INSERT INTO fills(wash_id,stage,start,secs,outcome,temp,load) VALUES(?,?,?,?,?,?,?)",
          (self.wash, f["stage"], t0, secs, outcome, f.get("temp"), f.get("load")))
        self.ev("fill", f["stage"], f"{outcome} after {secs:.0f} s ({f.get('temp')}, load {f.get('load')})")
        # fill limits are learned on the board itself (first "Large" fill per temperature + 90 s)

    def load(self):
        """the board's "Load size" setting (the washer's knob, entered by hand); last known if offline"""
        v = self.s.get("Load size")
        if v in LOADS:
            if setting("load") != v:
                setting("load", v)
            return v
        return setting("load")

    # -- live snapshot
    def live(self):
        now = time.time()
        cfg = self.cfg
        st = {k: self.s.get(n) for n, k in RELAYS.items()}
        lv = {k: self.s.get(n) for n, k in LEVEL.items()}
        stage = None
        if self.stage:
            el = now - self.stage["start"]
            stage = dict(name=self.stage["name"], kind=self.stage["kind"], idx=self.stage["idx"], elapsed=el)
            stage["target"] = self.target(self.stage["kind"], self.stage["idx"])
            if self.stage["kind"] in ("AGI", "SPIN"):
                try:
                    stage["motor_s"] = float(re.match(r"[\d.]+", self.s.get("Step motor seconds", "")).group(0))
                except (AttributeError, ValueError):
                    stage["motor_s"] = None
        timeline = None
        if self.wash:
            done = q("SELECT idx,name,kind,start,end FROM stages WHERE wash_id=? ORDER BY id", (self.wash,))
            cur = self.stage["idx"] if self.stage else -1
            first = min([r["idx"] for r in done if r["idx"] >= 0] or [cur])
            timeline = []
            for i, (n, k) in enumerate(STEPS):
                row = next((r for r in done if r["idx"] == i), None)
                if row and row["end"]:
                    timeline.append(dict(name=n, kind=k, state="done", secs=row["end"] - row["start"]))
                elif i == cur:
                    timeline.append(dict(name=n, kind=k, state="current", secs=self.target(k, i), elapsed=now - self.stage["start"]))
                elif i in SECOND_RINSE and self.s.get("Double rinse") != "ON":
                    continue
                elif i < first:
                    continue          # rinse-only / spin-only programs start part way in
                else:
                    timeline.append(dict(name=n, kind=k, state="next" if i > cur else "skipped", secs=self.target(k, i)))
            left = 0
            for t in timeline:
                if t["state"] == "current":
                    left += max(0, (t["secs"] or 0) - t["elapsed"])
                elif t["state"] == "next":
                    left += t["secs"] or 0
            wash = q("SELECT * FROM washes WHERE id=?", (self.wash,), one=True)
            timeline = dict(steps=timeline, left=left, start=wash["start"])
        fill = None
        if self.fill:
            t0 = self.fill.get("valve_at") or self.fill["start"]
            t0 += self.fill.get("pause", 0) + (now - self.fill["paused_at"] if self.fill.get("paused_at") else 0)
            ft = self.fill.get("temp") if self.fill.get("temp") not in (None, "?") else self.temp_for(self.fill["stage"])
            fill = dict(elapsed=now - t0, limit=self.fill_limit(ft), stage=self.fill["stage"], temp=ft)
        last_fills = q("SELECT stage,secs,outcome,start,temp,load FROM fills ORDER BY id DESC LIMIT 6")
        events = q("SELECT ts,kind,what,value FROM events ORDER BY ts DESC, id DESC LIMIT 25")
        return dict(now=now, online=self.online, since=self.since, phase=self.phase, fault=self.fault,
                    relays=st, level=lv, stage=stage, timeline=timeline, fill=fill, wash_id=self.wash,
                    estimates=self.estimates(),
                    temp=self.s.get("Wash temperature"), rinse_temp=self.s.get("Rinse temperature"),
                    spray_temp=self.s.get("Spray temperature"), manual=self.s.get("Manual"), wifi=self.s.get("WiFi signal"),
                    limits=dict(fill=self.fill_limit(), drain=cfg.get("drain_max_s"),
                                hot=self.s.get("Fill limit hot"), warm=self.s.get("Fill limit warm"), cold=self.s.get("Fill limit cold")),
                    spray=dict(active=self.s.get("Spray"), on=self.s.get("Spray rinse"), len=self.s.get("Spray burst length"),
                               every=self.s.get("Spray burst every"), first=self.s.get("Spray first burst at"),
                               quiet=self.s.get("Spray quiet at end")),
                    cycle=dict(wash=self.num("Wash time"), rinse=self.num("Rinse time"), mid=self.num("Spin time (between)"),
                               final=self.num("Final spin time"), double=self.s.get("Double rinse")),
                    program=self.s.get("Program"), uptime=self.uptime, load=self.load(), loads=LOADS, temps=TEMPS,
                    last_fills=last_fills, events=events)

    def temp_for(self, stage):
        """program fill temperature: first fill = Wash temperature, rinse fills = Rinse temperature"""
        if stage and "rinse" in stage:
            return self.s.get("Rinse temperature") or "?"
        return self.s.get("Wash temperature") or "?"

    def fill_limit(self, temp=None):
        temp = (temp or self.s.get("Wash temperature") or "Cold").lower()
        try:
            return float(re.match(r"[\d.]+", self.s.get(f"Fill limit {temp}", "")).group(0))
        except (AttributeError, ValueError):
            return self.cfg.get("fill_max_s", 600)

    def target(self, kind, idx, prog=None):
        cfg = self.cfg
        load = self.load()     # the board's knob setting
        if kind == "FILL":     # same temperature + knob (if 3+ fills), else same temperature, else any; last 7
            temp = self.temp_for(STEPS[idx][0] if 0 <= idx < len(STEPS) else "fill")
            for sql, a, need in (("temp=? AND load=?", (temp, load), 3), ("temp=?", (temp,), 1), ("1", (), 1)):
                r = q(f"SELECT secs FROM fills WHERE outcome='full' AND {sql} ORDER BY id DESC LIMIT 7", a)
                if len(r) >= need:
                    return statistics.median([x["secs"] for x in r])
            return 180
        if kind == "DRAIN":    # program drains at the same place (first drain vs rinse drains), net of pauses
            base = "kind='DRAIN' AND end IS NOT NULL AND wash_id IS NOT NULL AND program IS NOT NULL AND program!='manual'"
            pos = "idx=2" if idx == 2 else "idx IN (6,10)"
            for sql in (pos, "1"):
                r = q(f"SELECT end-start-COALESCE(pause,0) AS d FROM stages WHERE {base} AND {sql} ORDER BY id DESC LIMIT 7")
                if r:
                    return statistics.median([x["d"] for x in r])
            return 60
        if idx in TIME_KEYS:
            pre = PRESETS.get(prog or self.s.get("Program"))
            if pre and (self.wash or prog):
                return pre[TIME_KEYS[idx]]
            v = self.num(TIME_KEYS[idx])
            if v is not None:
                return v
            return cfg.get({1: "wash_s", 3: "mid_spin_s", 5: "rinse_s", 7: "mid_spin_s", 9: "rinse_s", 11: "final_spin_s"}[idx])
        return None

    def estimates(self):
        """whole-program time from the start button, same steps the firmware runs"""
        dbl = self.s.get("Double rinse") == "ON"
        out = {}
        for prog, first in (("normal", 0), ("heavy duty", 0), ("custom", 0), ("rinse only", 4), ("spin only", 10)):
            tot = 0
            for i in range(first, len(STEPS)):
                if i in SECOND_RINSE and not dbl and not (prog == "spin only" and i == 10):
                    continue
                tot += self.target(STEPS[i][1], i, prog) or 0
            out[prog] = round(tot)
        return out

    def num(self, name):
        try:
            return float(re.match(r"[\d.]+", self.s.get(name, "")).group(0))
        except (AttributeError, ValueError):
            return None


REC = None

# ----------------------------------------------------------------------------- web
def PAGE():
    with open(os.path.join(HERE, "ui.html"), encoding="utf-8") as f:
        return f.read()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def allowed(self):
        try:
            ip = ipaddress.ip_address(self.client_address[0])
        except ValueError:
            return False
        if ip.version == 6 and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        return any(ip in n for n in ALLOWED) and self.host_ok()

    def host_ok(self):
        """the Host header must be an IP address or one of HOSTNAMES (DNS-rebinding guard)"""
        h = (self.headers.get("Host") or "").strip().lower()
        h = h[1:h.index("]")] if h.startswith("[") and "]" in h else h.rsplit(":", 1)[0]
        if not h:
            return False
        try:
            ipaddress.ip_address(h)
            return True
        except ValueError:
            return h in HOSTNAMES

    def same_origin(self):
        """commands only from this page itself: blocks other web sites (CSRF) from driving the washer.
        A JSON body forces a CORS preflight that this server never approves; Origin/Sec-Fetch-Site
        must match when the browser sends them. washerctl / curl send neither and are allowed."""
        if not (self.headers.get("Content-Type") or "").lower().startswith("application/json"):
            return False
        site = (self.headers.get("Sec-Fetch-Site") or "").lower()
        if site and site not in ("same-origin", "none"):
            return False
        origin = self.headers.get("Origin")
        if origin and origin.lower() != "http://" + (self.headers.get("Host") or "").lower():
            return False
        return True

    def send(self, code, body, ctype="application/json"):
        b = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if not self.allowed():
            return self.send(403, "home network only", "text/plain")
        p = self.path.split("?")[0]
        qs = dict(x.split("=", 1) for x in self.path.split("?", 1)[1].split("&") if "=" in x) if "?" in self.path else {}
        if p in ("/", "/history") or p.startswith("/wash/"):
            return self.send(200, PAGE(), "text/html")
        if p == "/api/live":
            return self.send(200, json.dumps(REC.live()))
        if p == "/api/washes":
            rows = q("SELECT * FROM washes ORDER BY start DESC LIMIT 200")
            for w in rows:
                w["fills"] = q("SELECT stage,secs,outcome,temp,load FROM fills WHERE wash_id=? ORDER BY id", (w["id"],))
            return self.send(200, json.dumps(rows))
        m = re.match(r"/api/wash/(\d+)$", p)
        if m:
            wid = int(m.group(1))
            w = q("SELECT * FROM washes WHERE id=?", (wid,), one=True)
            if not w:
                return self.send(404, "{}")
            w["stages"] = q("SELECT * FROM stages WHERE wash_id=? ORDER BY id", (wid,))
            w["fills"] = q("SELECT * FROM fills WHERE wash_id=? ORDER BY id", (wid,))
            w["events"] = q("SELECT ts,kind,what,value FROM events WHERE wash_id=? OR (ts BETWEEN ? AND ?) ORDER BY ts, id",
                            (wid, w["start"] - 5, (w["end"] or time.time()) + 30))
            return self.send(200, json.dumps(w))
        if p == "/api/events":
            lim = min(int(qs.get("limit", "300")), 5000)
            return self.send(200, json.dumps(q("SELECT ts,kind,what,value,wash_id FROM events ORDER BY id DESC LIMIT ?", (lim,))))
        if p == "/api/stats":
            st = q("""SELECT kind, name, temp, load, COUNT(*) n, AVG(end-start-COALESCE(pause,0)) avg,
                      MIN(end-start-COALESCE(pause,0)) mn, MAX(end-start-COALESCE(pause,0)) mx, AVG(reset_s) reset,
                      AVG(CASE WHEN est IS NOT NULL THEN ABS(end-start-COALESCE(pause,0)-est) END) est_err, COUNT(est) n_est,
                      AVG(pump_s) pump
                      FROM stages WHERE end IS NOT NULL AND wash_id IS NOT NULL
                      GROUP BY kind, name, temp, load ORDER BY kind, name, temp, load""")
            fl = q("""SELECT CASE WHEN stage LIKE '%rinse%' THEN 'rinse fill' WHEN stage LIKE 'manual%' THEN 'manual fill' ELSE 'wash fill' END AS what,
                      temp, load, COUNT(*) n, AVG(secs) avg, MIN(secs) mn, MAX(secs) mx
                      FROM fills WHERE outcome='full' GROUP BY what, temp, load ORDER BY what, temp, load""")
            return self.send(200, json.dumps(dict(stages=st, fills=fl)))
        if p == "/api/fills":
            return self.send(200, json.dumps(q("SELECT f.*, w.start AS wash_start FROM fills f LEFT JOIN washes w ON w.id=f.wash_id ORDER BY f.id DESC LIMIT 500")))
        return self.send(404, "not found", "text/plain")


def do_POST(self):
    if not self.allowed():
        return self.send(403, "home network only", "text/plain")
    if not self.same_origin():
        return self.send(403, "commands only from this page (JSON, same origin)", "text/plain")
    n = int(self.headers.get("Content-Length") or 0)
    try:
        body = json.loads(self.rfile.read(n) or b"{}")
    except ValueError:
        return self.send(400, '{"error":"bad json"}')
    if self.path == "/api/temp" and body.get("temp") in TEMPS:
        ent = {"wash": "Wash temperature", "rinse": "Rinse temperature", "spray": "Spray temperature"}.get(body.get("which", "wash"))
        if not ent:
            return self.send(400, '{"error":"bad which"}')
        try:
            board("POST", f"/select/{urllib.parse.quote(ent)}/set?option={body['temp']}")
        except Exception as e:  # noqa: BLE001
            return self.send(502, json.dumps({"error": str(e)}))
        REC.ev("command", "GUI", f"{ent.lower()} -> {body['temp']} (from {self.client_address[0]})")
        return self.send(200, '{"ok":true}')
    if self.path == "/api/spray":
        try:
            if "on" in body:
                board("POST", f"/switch/{urllib.parse.quote('Spray rinse')}/{'turn_on' if body['on'] else 'turn_off'}")
                REC.ev("command", "GUI", f"spray rinse -> {'on' if body['on'] else 'off'}")
            for key, ent in (("len", "Spray burst length"), ("every", "Spray burst every")):
                if key in body:
                    v = int(body[key])
                    board("POST", f"/number/{urllib.parse.quote(ent)}/set?value={v}")
                    REC.ev("command", "GUI", f"{ent.lower()} -> {v} s")
        except Exception as e:  # noqa: BLE001
            return self.send(502, json.dumps({"error": str(e)}))
        return self.send(200, '{"ok":true}')
    if self.path == "/api/cycle":
        try:
            if "double" in body:
                board("POST", f"/switch/{urllib.parse.quote('Double rinse')}/{'turn_on' if body['double'] else 'turn_off'}")
                REC.ev("command", "GUI", f"double rinse -> {'on' if body['double'] else 'off'}")
            for key, ent in (("wash", "Wash time"), ("rinse", "Rinse time"), ("mid", "Spin time (between)"), ("final", "Final spin time")):
                if key in body:
                    v = int(body[key])
                    board("POST", f"/number/{urllib.parse.quote(ent)}/set?value={v}")
                    REC.ev("command", "GUI", f"{ent.lower()} -> {v // 60}:{v % 60:02d}")
        except Exception as e:  # noqa: BLE001
            return self.send(502, json.dumps({"error": str(e)}))
        return self.send(200, '{"ok":true}')
    if self.path == "/api/cmd":
        btn = {"start": "Start normal cycle", "normal": "Start normal wash", "heavy": "Start heavy duty", "rinse": "Start rinse only", "spin": "Start spin only",
               "pause": "Pause", "resume": "Resume", "stop": "Stop"}.get(body.get("cmd"))
        if not btn:
            return self.send(400, '{"error":"bad cmd"}')
        try:
            board("POST", f"/button/{urllib.parse.quote(btn)}/press")
        except Exception as e:  # noqa: BLE001
            return self.send(502, json.dumps({"error": str(e)}))
        REC.ev("command", "GUI", f"{btn} (from {self.client_address[0]})")
        return self.send(200, '{"ok":true}')
    if self.path == "/api/load" and body.get("load") in LOADS:
        try:
            board("POST", f"/select/{urllib.parse.quote('Load size')}/set?option={urllib.parse.quote(body['load'])}")
        except Exception as e:  # noqa: BLE001
            return self.send(502, json.dumps({"error": str(e)}))
        setting("load", body["load"])
        REC.ev("command", "GUI", f"load size knob -> {body['load']} (from {self.client_address[0]})")
        return self.send(200, '{"ok":true}')
    return self.send(400, '{"error":"bad request"}')


H.do_POST = do_POST


def main():
    global REC
    init_db()
    REC = Recorder()
    REC.ev("online", "recorder", "recorder started")
    threading.Thread(target=REC.run, daemon=True).start()
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), H)
    srv.daemon_threads = True
    srv.serve_forever()


if __name__ == "__main__":
    main()
