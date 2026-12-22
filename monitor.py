"""System + homelab watcher for the desk yeti.

Samples cheap kernel interfaces every few seconds (no external deps) and the homelab /
Tailscale file the Conky right panel's fetcher writes. evaluate() turns samples into
issues with hysteresis, so a single spike never makes the yeti panic.
"""
import os, time

RUNTIME = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
HOMELAB_FILE = os.path.join(RUNTIME, "conky-homelab.txt")
CLK = os.sysconf("SC_CLK_TCK")
NCPU = os.cpu_count() or 1


def _read(p):
    try:
        with open(p) as f:
            return f.read()
    except OSError:
        return None


def _cpu_times():
    f = _read("/proc/stat").split("\n", 1)[0].split()[1:]
    v = list(map(int, f))
    idle = v[3] + v[4]
    return sum(v[:8]), idle


def _temp_files():
    out = []
    base = "/sys/class/hwmon"
    for d in sorted(os.listdir(base)):
        name = (_read(f"{base}/{d}/name") or "").strip()
        if name in ("coretemp", "k10temp", "acpitz", "cpu_thermal"):
            out += [f"{base}/{d}/{f}" for f in os.listdir(f"{base}/{d}") if f.startswith("temp") and f.endswith("_input")]
            if name in ("coretemp", "k10temp"):
                break
    return out


def parse_homelab(text):
    d = {"guests": [], "storage": [], "svcs": [], "tsdev": [], "ok": None, "ts": 0, "node": None, "tsmode": None}
    for line in (text or "").splitlines():
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        f = v.split("|")
        if k == "guest":
            d["guests"].append({"type": f[0], "id": f[1], "name": f[2], "status": f[3]})
        elif k == "svc":
            d["svcs"].append({"name": f[0], "up": f[1] == "1", "ms": f[2]})
        elif k == "tsdev":
            d["tsdev"].append({"name": f[0], "ip": f[1], "online": f[2] == "1", "self": f[3] == "1", "ago": f[4]})
        elif k == "node":
            d["node"] = {"name": f[0], "status": f[1], "cpu": float(f[2]) * 100,
                         "mem": int(f[4]) / max(1, int(f[5])) * 100, "uptime": int(float(f[8]))}
        elif k == "ts":
            d["ts"] = int(v)
        elif k == "ok":
            d["ok"] = v == "1"
        elif k == "tsmode":
            d["tsmode"] = v
    return d


def top_processes(n=5, interval=0.4):
    """[(cpu_pct_of_total, mem_mib, pid, name)] measured over `interval` seconds."""
    def snap():
        out = {}
        for pid in os.listdir("/proc"):
            if not pid.isdigit():
                continue
            s = _read(f"/proc/{pid}/stat")
            if not s:
                continue
            r = s.rfind(")")
            name = s[s.find("(") + 1:r]
            f = s[r + 2:].split()
            out[int(pid)] = (name, int(f[11]) + int(f[12]), int(f[21]) * os.sysconf("SC_PAGE_SIZE"))
        return out
    a, t0 = snap(), time.monotonic()
    time.sleep(interval)
    b, t1 = snap(), time.monotonic()
    rows = []
    for pid, (name, ticks, rss) in b.items():
        if pid in a:
            pct = (ticks - a[pid][1]) / CLK / (t1 - t0) * 100 / NCPU
            rows.append((pct, rss / 2 ** 20, pid, name))
    rows.sort(reverse=True)
    return rows[:n]


class Monitor:
    def __init__(self, conf):
        self.c = conf
        self.prev_cpu = _cpu_times()
        self.temp_files = _temp_files()
        self.streak = {}            # condition id -> consecutive true samples
        self.clear_streak = {}      # issue id -> consecutive false samples
        self.active = {}            # issue id -> issue dict
        self.last_homelab_ts = 0
        self.snap = {}

    # ---- sampling ----------------------------------------------------------------------
    def sample(self):
        s = {}
        tot, idle = _cpu_times()
        dt, di = tot - self.prev_cpu[0], idle - self.prev_cpu[1]
        self.prev_cpu = (tot, idle)
        s["cpu"] = 100.0 * (1 - di / dt) if dt > 0 else 0.0
        mi = {}
        for line in (_read("/proc/meminfo") or "").splitlines():
            k, v = line.split(":", 1)
            mi[k] = int(v.split()[0])
        s["mem"] = 100.0 * (1 - mi.get("MemAvailable", 0) / max(1, mi.get("MemTotal", 1)))
        s["mem_total_gib"] = mi.get("MemTotal", 0) / 2 ** 20
        temps = [int(_read(f) or 0) / 1000 for f in self.temp_files]
        s["temp"] = max(temps) if temps else None
        cap = _read("/sys/class/power_supply/BAT0/capacity")
        s["battery"] = int(cap) if cap else None
        s["charging"] = (_read("/sys/class/power_supply/BAT0/status") or "").strip() in ("Charging", "Full", "Not charging")
        st = os.statvfs("/")
        s["disk"] = 100.0 * (1 - st.f_bavail / max(1, st.f_blocks))
        s["disk_free_gib"] = st.f_bavail * st.f_frsize / 2 ** 30
        routes = (_read("/proc/net/route") or "").splitlines()[1:]
        s["online"] = any(r.split()[1] == "00000000" for r in routes if len(r.split()) > 2)
        s["load"] = float((_read("/proc/loadavg") or "0").split()[0])
        hl = _read(HOMELAB_FILE)
        s["homelab"] = parse_homelab(hl) if hl else None
        s["homelab_age"] = time.time() - s["homelab"]["ts"] if s["homelab"] else None
        self.snap = s
        return s

    # ---- issues ------------------------------------------------------------------------
    def _cond(self, cid, true, need=1):
        self.streak[cid] = self.streak.get(cid, 0) + 1 if true else 0
        return self.streak[cid] >= need

    def evaluate(self, s):
        """Returns (new_issues, resolved_issues). Each issue: id, level, title, text, actions."""
        c = self.c
        now_issues = {}

        def add(iid, level, title, text, actions=()):
            now_issues[iid] = {"id": iid, "level": level, "title": title, "text": text, "actions": list(actions)}

        n = c["cpu_samples"]
        if self._cond("cpu", s["cpu"] >= c["cpu_pct"], n):
            add("cpu", "warn", "CPU is maxed out",
                f"The CPU has been above {c['cpu_pct']}% for {n * c['interval']} seconds ({s['cpu']:.0f}% now).",
                ["tasks"])
        if self._cond("mem_crit", s["mem"] >= c["mem_crit_pct"], 2):
            add("mem", "crit", "Almost out of memory",
                f"RAM is {s['mem']:.0f}% full. Things will start freezing soon: close something big.", ["tasks"])
        elif self._cond("mem", s["mem"] >= c["mem_pct"], 3):
            add("mem", "warn", "Memory is getting full", f"RAM is {s['mem']:.0f}% full.", ["tasks"])
        if s["temp"] is not None:
            if self._cond("temp_crit", s["temp"] >= c["temp_crit"], 2):
                add("temp", "crit", "Running very hot", f"CPU is at {s['temp']:.0f}°C. Check the vents and close heavy apps.", ["tasks"])
            elif self._cond("temp", s["temp"] >= c["temp_warn"], 3):
                add("temp", "warn", "Getting warm", f"CPU is at {s['temp']:.0f}°C.", ["tasks"])
        if s["battery"] is not None and not s["charging"]:
            if s["battery"] <= c["battery_crit"]:
                add("battery", "crit", "Battery almost empty", f"Only {s['battery']}% left. Plug me in!")
            elif s["battery"] <= c["battery_warn"]:
                add("battery", "warn", "Battery is low", f"{s['battery']}% left.")
        if s["disk"] >= c["disk_crit_pct"]:
            add("disk", "crit", "Disk is nearly full", f"Only {s['disk_free_gib']:.1f} GiB free on /.", ["files"])
        elif s["disk"] >= c["disk_pct"]:
            add("disk", "warn", "Disk is filling up", f"{s['disk']:.0f}% used, {s['disk_free_gib']:.1f} GiB free.", ["files"])
        if self._cond("offline", not s["online"], 3):
            add("offline", "warn", "No network", "I've lost the network connection.", ["network"])

        hl = s["homelab"]
        if s["online"] and c["watch_homelab"]:
            if hl is None or s["homelab_age"] > 180:
                add("homelab_stale", "warn", "Homelab data is stale",
                    "The homelab monitor hasn't updated in a few minutes. Is the right Conky panel running?", ["conky"])
            elif hl["ok"] is False:
                if self._cond("homelab_down", True, 2):
                    add("homelab", "warn", "Can't reach the homelab",
                        "Homepage isn't answering, so I can't see Proxmox." +
                        (" Tailscale routes are on, so pve may be offline." if hl.get("tsmode") == "away" else ""),
                        ["homelab", "tailscale"])
            else:
                self._cond("homelab_down", False)
            if hl:
                skip = {str(x) for x in c.get("ignore_guests", [])}    # guests that are meant to be off (e.g. a test VM)
                hl = dict(hl, guests=[g for g in hl["guests"] if g["name"] not in skip and str(g["id"]) not in skip])
                if hl["ts"] != self.last_homelab_ts:
                    self.last_homelab_ts = hl["ts"]
                    for sv in hl["svcs"]:
                        self._cond("svc:" + sv["name"], not sv["up"], 2)
                    for g in hl["guests"]:
                        self._cond("guest:" + g["name"], g["status"] != "running", 2)
                for sv in hl["svcs"]:
                    if self.streak.get("svc:" + sv["name"], 0) >= 2:
                        add("svc:" + sv["name"], "warn", f"{sv['name']} is down",
                            f"{sv['name']} isn't answering on the homelab.", ["homelab"])
                for g in hl["guests"]:
                    if self.streak.get("guest:" + g["name"], 0) >= 2:
                        kind = "VM" if g["type"] == "qemu" else "container"
                        add("guest:" + g["name"], "warn", f"{g['name']} stopped",
                            f"The {g['name']} {kind} on pve is {g['status']}.", ["homelab"])
                if hl.get("tsmode") == "down":
                    add("tailscale", "warn", "Tailscale is down",
                        "Tailscale isn't connected, so I can't reach the lab from away.", ["tailscale_up", "tailscale"])

        new, resolved = [], []
        for iid, iss in now_issues.items():
            self.clear_streak[iid] = 0
            old = self.active.get(iid)
            if old is None or (old["level"] == "warn" and iss["level"] == "crit"):
                new.append(iss)
            self.active[iid] = iss
        for iid in list(self.active):
            if iid not in now_issues:
                self.clear_streak[iid] = self.clear_streak.get(iid, 0) + 1
                if self.clear_streak[iid] >= 2:
                    resolved.append(self.active.pop(iid))
        return new, resolved

    def worst_level(self):
        levels = {i["level"] for i in self.active.values()}
        return "crit" if "crit" in levels else ("warn" if levels else None)

    def summary_lines(self):
        s = self.snap
        if not s:
            return ["Still warming up…"]
        out = [f"CPU {s['cpu']:.0f}%   RAM {s['mem']:.0f}%   Disk {s['disk']:.0f}%"
               + (f"   {s['temp']:.0f}°C" if s.get("temp") is not None else "")]
        if s.get("battery") is not None:
            out.append(f"Battery {s['battery']}%" + (" (charging)" if s["charging"] else ""))
        out.append("Network: " + ("connected" if s["online"] else "DOWN"))
        hl = s.get("homelab")
        if hl and hl["ok"]:
            up = sum(1 for v in hl["svcs"] if v["up"])
            skip = {str(x) for x in self.c.get("ignore_guests", [])}
            watched = [g for g in hl["guests"] if g["name"] not in skip and str(g["id"]) not in skip]
            run = sum(1 for g in watched if g["status"] == "running")
            out.append(f"Homelab: pve {hl['node']['status'] if hl['node'] else '?'}, "
                       f"{run}/{len(watched)} guests, {up}/{len(hl['svcs'])} services up")
        elif hl:
            out.append("Homelab: unreachable")
        if hl and hl.get("tsmode"):
            on = sum(1 for t in hl["tsdev"] if t["online"])
            mode = {"home": "at home", "away": "away (via pve)", "down": "DOWN"}.get(hl["tsmode"], hl["tsmode"])
            out.append(f"Tailscale: {mode}, {on}/{len(hl['tsdev'])} devices online")
        return out
