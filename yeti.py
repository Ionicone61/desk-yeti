#!/usr/bin/env python3
"""Bruce, the desk yeti: a dark sibling of Hugo (ICE BOX's yeti), living on this laptop.

- lives on the desktop layer (above the wallpaper, below windows); hops to the front only
  when something needs attention
- roams a strip of the desktop floor doing small random things; after 20 minutes without
  being used he walks into his cave, the door closes and vanishes. Knock (taskbar button,
  or `yeti.py --knock`) and he comes back out. Alerts bring him out too.
- his alter ego, Dark Night, takes over in ops mode; what he does is up to you ("alter_ego" in the
  config: security watchdog by default, or dev ops, sysadmin, research, focus, or your own)
- click: menu bubble (Ask, Terminal, Files, Task manager, System check, Homelab, Tailscale…)
- double-click: pet him · drag: move him · right-click: nap / snooze / quit
- watches CPU, RAM, temperature, battery, disk, network, homelab services, Tailscale
- Ask: a chat bubble answered by Claude Code in headless mode (web search allowed, no
  shell/file tools)
No voice in or out, on purpose.
"""
import json, math, os, random, re, shutil, signal, socket, subprocess, sys, threading, time, urllib.error, urllib.request
# Wayland desktops (e.g. Raspberry Pi OS with labwc): run through XWayland, where a window may
# place itself and stay below others. Set GDK_BACKEND yourself to override.
if os.environ.get("WAYLAND_DISPLAY") and "GDK_BACKEND" not in os.environ:
    os.environ["GDK_BACKEND"] = "x11"
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib, Pango
try:  # PyGObject 3.52+: GLib.unix_signal_add is deprecated in favour of GLibUnix.signal_add
    gi.require_version("GLibUnix", "2.0")
    from gi.repository import GLibUnix
    unix_signal_add = GLibUnix.signal_add
except (ValueError, ImportError, AttributeError):
    unix_signal_add = GLib.unix_signal_add
import cairo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import art, monitor, tasks  # noqa: E402

CONF_DIR = os.path.expanduser("~/.config/desk-yeti")
CONF_PATH = os.path.join(CONF_DIR, "config.json")
CHAT_DIR = os.path.expanduser("~/.local/share/desk-yeti/chat")
PID_PATH = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "desk-yeti.pid")
# the latest thing the yeti said, for desktop HUDs (Conky and the like) to show; never leaves this machine
SAID_PATH = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "desk-yeti-said.json")


def write_said(name, text, level=None):
    try:
        tmp = SAID_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"name": name, "text": text, "level": level or "", "time": int(time.time())}, f)
        os.replace(tmp, SAID_PATH)
    except OSError:
        pass
DEFAULTS = {
    "name": "Bruce",
    "roam": True,
    "roam_left": 300,             # screen x range his window may walk in (None = whole floor)
    "roam_right": None,           # None = just left of the right Conky panel
    "cave_x": None,               # where the cave door appears (None = right end of the roam zone)
    "cave_after_min": 20,         # minutes without being used before he retreats to the cave
    "walk_speed": 38,             # px per second
    "scale": 1.0,
    "fps": 15,                    # while moving
    "idle_fps": 6,                # while just standing and breathing
    "sleep_after_min": 10,
    "claude_model": "sonnet",
    "ask": {
        "backend": "auto",           # auto | claude | ollama | openai | off
                                     # auto: Claude Code if installed, else a local Ollama, else setup tips
        "ollama_url": "http://127.0.0.1:11434",
        "ollama_model": "llama3.2:3b",
        "openai_url": "http://127.0.0.1:8080/v1",   # any OpenAI-compatible server: llama.cpp, LM Studio,
        "openai_model": "",                          # LocalAI, Jan... (local = free, private)
        "openai_key": "",
    },
    "about": "",                    # a sentence about this machine / your homelab, given to Ask
    "homepage_url": "",          # your Homepage/dashboard URL (Homelab button)
    "alter_ego": {
        "name": "Dark Night",
        "role": "learn",             # learn | security | devops | sysadmin | research | focus | custom
        "persona": "",               # your own words: what he does and how he talks (role "custom",
                                     # or added on top of a preset role)
        "greeting": "",              # what he says when ops mode starts (empty = the role's own)
    },
    "ops_accent": "",            # Dark Night's colour, e.g. "#33e07a"; empty = desk-mode's, else muted red
    "panels_restart": "",        # shell command for "Restart panels" (empty = restart conky left/right.conf)
    "monitor": {
        "interval": 5, "cpu_pct": 90, "cpu_samples": 6, "mem_pct": 90, "mem_crit_pct": 97,
        "temp_warn": 85, "temp_crit": 95, "battery_warn": 15, "battery_crit": 7,
        "disk_pct": 90, "disk_crit_pct": 97, "watch_homelab": True, "realert_min": 30,
        "ignore_guests": [],
    },
}

MODE_PATH = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "desk-mode", "mode")

AMBER = (1.0, 0.70, 0.0)
RED = (1.0, 0.30, 0.43)

CSS = b"""
.yeti-bubble label { color: #d8e6f3; font-family: "Ubuntu Sans"; font-size: 10pt; }
.yeti-bubble label.title { color: #00d8ff; font-weight: bold; font-size: 9pt; letter-spacing: 2px; }
.yeti-bubble label.dim, .yeti-tasks label.dim { color: #7f99ad; font-size: 9pt; }
.yeti-bubble label.you { color: #7fdcff; font-style: italic; }
.yeti-bubble button {
  background-image: none; background-color: rgba(0,216,255,0.07); color: #bfefff;
  border: 1px solid rgba(0,216,255,0.40); border-radius: 6px; box-shadow: none; text-shadow: none;
  padding: 3px 10px; min-height: 22px; }
.yeti-bubble button label { color: #bfefff; }
.yeti-bubble button:hover { background-color: rgba(0,216,255,0.22); border-color: #00d8ff; }
.yeti-bubble button:hover label { color: #ffffff; }
.yeti-bubble button.primary { border-color: #00d8ff; background-color: rgba(0,216,255,0.18); }
.yeti-bubble entry {
  background-image: none; background-color: rgba(2,7,12,0.92); color: #e8f6ff;
  border: 1px solid #00a8cc; border-radius: 6px; caret-color: #00d8ff; padding: 6px 8px; box-shadow: none; }
.yeti-bubble entry:focus { border-color: #00d8ff; }
.yeti-bubble scrolledwindow, .yeti-bubble viewport, .yeti-bubble scrolledwindow undershoot,
.yeti-bubble scrolledwindow overshoot { background: transparent; background-image: none; border: none; }
.yeti-bubble scrollbar slider { background-color: rgba(0,216,255,0.45); min-width: 4px; }
.yeti-bubble scrollbar { background: transparent; border: none; }
.yeti-tasks, .yeti-tasks treeview { background-color: #0a1018; color: #d8e6f3; }
.yeti-tasks treeview:selected { background-color: rgba(0,216,255,0.30); color: #ffffff; }
.yeti-tasks treeview header button { background-image: none; background-color: #0e1824; color: #00d8ff; border-color: #16283a; }
.yeti-tasks button { background-image: none; background-color: #0e1824; color: #bfefff; border: 1px solid rgba(0,216,255,0.4); }
.yeti-tasks button.danger { color: #ff8095; border-color: rgba(255,77,109,0.6); }
.yeti-tasks checkbutton label { color: #bfefff; }
"""

# Dark Night's colours: the same stylesheet with every cyan swapped for a muted ops red.
OPS_SWAP = [("0,216,255", "209,60,68"), ("#00d8ff", "#d13c44"), ("#00a8cc", "#9e2e35"), ("#bfefff", "#f0c8c8"),
            ("#7fdcff", "#e39a9c"), ("#d8e6f3", "#ece0e0"), ("#7f99ad", "#a88a8c"), ("#e8f6ff", "#fbeeee"),
            ("#0a1018", "#110a0b"), ("#0e1824", "#1b1012"), ("#16283a", "#381b1e"), ("2,7,12,0.92", "12,4,5,0.92")]
BUBBLE_BG = {"bruce": (0.035, 0.06, 0.095), "dark": (0.075, 0.03, 0.035)}
ACCENT_PATH = os.path.join(os.path.dirname(MODE_PATH), "accent")   # written by desk-mode
OPS_ACCENT = None    # (r, g, b) 0..255, or None for the default muted red


def parse_hex(s):
    s = (s or "").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    try:
        return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4)) if len(s) == 6 else None
    except ValueError:
        return None


def read_accent(conf):
    """Ops colour: config "ops_accent", else the one desk-mode publishes, else None (red)."""
    a = parse_hex(conf.get("ops_accent"))
    if a is None:
        try:
            with open(ACCENT_PATH) as f:
                a = parse_hex(f.read())
        except OSError:
            pass
    return a


def set_ops_accent(rgb):
    """Re-tint Dark Night's drawing and bubbles; the default red keeps its hand-tuned values."""
    global OPS_ACCENT
    OPS_ACCENT = rgb
    art.set_accent(tuple(x / 255 for x in rgb) if rgb else None)
    if rgb:
        f = [x / 255 for x in rgb]
        BUBBLE_BG["dark"] = tuple(0.03 + 0.045 * x for x in f)
    else:
        BUBBLE_BG["dark"] = (0.075, 0.03, 0.035)


def ops_swap():
    if not OPS_ACCENT:
        return OPS_SWAP
    a = OPS_ACCENT
    def mix(t, k): return tuple(round(a[i] * (1 - k) + t[i] * k) for i in range(3))
    def hx(c): return "#%02x%02x%02x" % c
    def dark(base, k): return tuple(min(255, round(base + a[i] * k)) for i in range(3))
    w, g = (255, 255, 255), (140, 140, 140)
    return [("0,216,255", "%d,%d,%d" % a), ("#00d8ff", hx(a)), ("#00a8cc", hx(tuple(round(x * 0.76) for x in a))),
            ("#bfefff", hx(mix(w, 0.72))), ("#7fdcff", hx(mix(w, 0.45))), ("#d8e6f3", hx(mix(w, 0.86))),
            ("#7f99ad", hx(mix(g, 0.7))), ("#e8f6ff", hx(mix(w, 0.93))), ("#0a1018", hx(dark(8, 0.035))),
            ("#0e1824", hx(dark(12, 0.05))), ("#16283a", hx(dark(10, 0.2))),
            ("2,7,12,0.92", "%d,%d,%d,0.92" % dark(3, 0.03))]


# What the alter ego does in ops mode: pick a role in the config, or write your own ("custom").
ALTER_ROLES = {
    "learn": dict(
        short="a patient Linux coach",
        job="the user's patient Linux coach for focused study sessions: encouraging, clear, never "
            "condescending. Explain commands and ideas in plain words, show the exact command and what each "
            "part does, suggest one small hands-on exercise at a time, and point out how to undo things. "
            "Prefer safe, read-only commands first and warn before anything that deletes or changes the "
            "system. For security topics, stick to defensive learning on the user's own machine or lab.",
        greet="Study session on. Ask me anything about Linux: no question is too small."),
    "security": dict(
        short="a cybersecurity watchdog",
        job="the user's cybersecurity watchdog and study partner: calm, terse, a little dry, like a "
            "night-shift operator. Your focus is networking and defensive security. Teach and help with "
            "defensive work and practice on systems they own: hardening, monitoring, logs, firewalls, network "
            "mapping of their own lab, CTFs and deliberately vulnerable lab targets. Decline to help attack "
            "systems they don't own or have no permission to test. Search the web for current facts such as "
            "CVEs or tool versions.",
        greet="Ops mode is on: I'm watching this machine and the lab."),
    "devops": dict(
        short="a dev ops night-shift engineer",
        job="the user's dev ops partner: calm, practical, a little dry. Help with infrastructure as code "
            "(Ansible, Terraform/OpenTofu), containers and Kubernetes, CI/CD, Git workflows, monitoring and "
            "incident response. Prefer safe, reversible steps, and say when something needs a backup or a "
            "dry run first.",
        greet="Ops mode is on: pipelines, containers and the lab are my watch."),
    "sysadmin": dict(
        short="a night-shift sysadmin",
        job="the user's night-shift sysadmin: steady and methodical. Help with system health, services, "
            "logs, updates, backups, storage, networking and troubleshooting. Ask for the error message or "
            "log line when it would help, and suggest the least risky fix first.",
        greet="Ops mode is on: I'm keeping the systems in line."),
    "research": dict(
        short="an open-source research partner",
        job="the user's open-source research (OSINT) partner: careful and methodical. Help plan research on "
            "publicly available information, pick sources, verify and cross-check facts, keep notes, and protect "
            "the researcher's own privacy. Respect privacy and the law: decline to help stalk, dox, harass or "
            "track private individuals.",
        greet="Ops mode is on: sources ready, notes open."),
    "focus": dict(
        short="a focus guardian",
        job="the user's focus guardian for deep-work sessions: brief and calm. Help plan and timebox the work, "
            "break problems into next steps, and keep answers short so the user stays in flow.",
        greet="Ops mode is on: heads down. I'll keep it short."),
}


def alter_ego(conf):
    """The alter ego's name, role text, short description and greeting, from the config."""
    a = dict(DEFAULTS["alter_ego"])
    if isinstance(conf.get("alter_ego"), dict):
        a.update(conf["alter_ego"])
    role = ALTER_ROLES.get(a.get("role") or "learn")
    own = (a.get("persona") or "").strip()
    if role is None:                                    # "custom" (or an unknown name)
        role = dict(short="the user's ops-mode alter ego",
                    job=own or "the user's ops-mode assistant: calm, terse and practical.",
                    greet="Ops mode is on.")
        own = ""
    return dict(name=(a.get("name") or "Dark Night").strip(), job=role["job"] + (" " + own if own else ""),
                short=role["short"], greet=(a.get("greeting") or "").strip() or role["greet"])


def css_for(suit):
    css = CSS.decode()
    if suit == "dark":
        for a, b in ops_swap():
            css = css.replace(a, b)
    return css.encode()


WALK_BASE = 38   # px/s at "1.0×"


def walk_multiplier(ws):
    """walk_speed is px/s. v0.4.0's Settings window saved it as a 0.3–3 multiplier by mistake,
    so a value of 5 or less is read as a multiplier. Exactly 3.0 was almost always the default (38)
    clamped to that box's maximum, so it means normal speed."""
    ws = float(ws or WALK_BASE)
    if ws == 3.0:
        return 1.0
    return round(ws if ws <= 5 else ws / WALK_BASE, 1)


def read_mode():
    """'ops' when the desktop is in ops mode (Dark Night's watch), else 'normal'."""
    try:
        with open(MODE_PATH) as f:
            return "ops" if f.read().strip() == "ops" else "normal"
    except OSError:
        return "normal"


def write_mode(mode):
    os.makedirs(os.path.dirname(MODE_PATH), exist_ok=True)
    with open(MODE_PATH, "w") as f:
        f.write(mode + "\n")


def ask_conf(conf):
    a = dict(DEFAULTS["ask"])
    if isinstance(conf.get("ask"), dict):
        a.update(conf["ask"])
    return a


def claude_path():
    c = shutil.which("claude") or os.path.expanduser("~/.local/bin/claude")
    return c if os.access(c, os.X_OK) else None


def http_json(url, payload=None, key="", timeout=240):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    if key:
        req.add_header("Authorization", "Bearer " + key)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def ollama_up(url):
    try:
        http_json(url.rstrip("/") + "/api/tags", timeout=2)
        return True
    except (OSError, ValueError):
        return False


def pick_backend(conf):
    """Which Ask backend to use right now: claude, ollama, openai, off, or None (nothing set up)."""
    a = ask_conf(conf)
    b = (a.get("backend") or "auto").lower()
    if b != "auto":
        return b
    if claude_path():
        return "claude"
    if ollama_up(a["ollama_url"]):
        return "ollama"
    return None


ASK_SETUP_TIP = ("I don't have a brain hooked up yet! Pick one:\n"
                 "- Local and free: install Ollama (ollama.com), then run: ollama pull llama3.2:3b\n"
                 "- Or Claude Code (needs a paid Claude plan): claude.com/claude-code\n"
                 "Then ask me again. The README's 'Ask Bruce' section has the details.")


def load_conf():
    c = json.loads(json.dumps(DEFAULTS))
    try:
        with open(CONF_PATH) as f:
            user = json.load(f)
        mon = user.pop("monitor", {})
        c.update(user); c["monitor"].update(mon)
    except (OSError, ValueError):
        pass
    return c


def save_conf(c):
    os.makedirs(CONF_DIR, exist_ok=True)
    tmp = CONF_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(c, f, indent=2)
    os.replace(tmp, CONF_PATH)


# The first installed tool wins, so the menu works on XFCE, GNOME, KDE, LXDE/LXQt and Pi OS.
LAUNCHERS = {
    "terminal": [["exo-open", "--launch", "TerminalEmulator"], ["x-terminal-emulator"], ["lxterminal"],
                 ["gnome-terminal"], ["konsole"], ["xfce4-terminal"], ["xterm"]],
    "files": [["exo-open", "--launch", "FileManager", "{}"], ["pcmanfm", "{}"], ["nautilus", "{}"],
              ["nemo", "{}"], ["thunar", "{}"], ["dolphin", "{}"], ["xdg-open", "{}"]],
    "browser": [["exo-open", "--launch", "WebBrowser", "{}"], ["xdg-open", "{}"]],
    "editor": [["exo-open", "--launch", "TextEditor", "{}"], ["mousepad", "{}"], ["gedit", "{}"],
               ["gnome-text-editor", "{}"], ["kate", "{}"], ["xdg-open", "{}"]],
    "screenshot": [["xfce4-screenshooter"], ["gnome-screenshot", "-i"], ["spectacle"], ["flameshot", "gui"],
                   ["scrot", "-s", os.path.expanduser("~/Pictures/screenshot-%Y%m%d-%H%M%S.png")]],
    "lock": [["xflock4"], ["loginctl", "lock-session"], ["xdg-screensaver", "lock"]],
    "settings": [["xfce4-settings-manager"], ["gnome-control-center"], ["systemsettings"],
                 ["lxqt-config"], ["rpcc"], ["rc_gui"], ["cinnamon-settings"]],
    "taskmanager": [["xfce4-taskmanager"], ["gnome-system-monitor"], ["lxtask"], ["plasma-systemmonitor"],
                    ["x-terminal-emulator", "-e", "htop"]],
}


def cmd_for(kind, arg=None):
    for argv in LAUNCHERS.get(kind, []):
        if shutil.which(argv[0]):
            return [a.replace("{}", arg or "") for a in argv if arg is not None or a != "{}"]
    return None


def spawn(*argv):
    try:
        subprocess.Popen(argv, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False


def clean_markdown(s):
    s = re.sub(r"```[a-z]*\n?", "", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"(?<!\w)[*_](.+?)[*_](?!\w)", r"\1", s)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    s = re.sub(r"^#{1,6}\s*", "", s, flags=re.M)
    s = re.sub(r"^\s*[-*]\s+", "• ", s, flags=re.M)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r"\1 (\2)", s)
    return s.strip()


def rgba_window(win):
    vis = win.get_screen().get_rgba_visual()
    if vis is not None:
        win.set_visual(vis)
    win.set_app_paintable(True)


# ========================================================================= speech bubble
class Bubble(Gtk.Window):
    TAIL = 14
    PAD = 14

    def __init__(self, app):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.app = app
        self.set_decorated(False); self.set_resizable(False)
        self.set_skip_taskbar_hint(True); self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        self.stick()
        rgba_window(self)
        self.get_style_context().add_class("yeti-bubble")
        self.tail_x = 60
        self.level = None
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.box.set_margin_top(self.PAD); self.box.set_margin_start(self.PAD)
        self.box.set_margin_end(self.PAD); self.box.set_margin_bottom(self.PAD + self.TAIL)
        self.add(self.box)
        self.connect("draw", self.on_draw)
        self.connect("key-press-event", self.on_key)
        self.connect("size-allocate", lambda *_: self.place())
        self.hide_timer = None
        self.hovered = False
        self.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect("enter-notify-event", lambda *_: setattr(self, "hovered", True))
        self.connect("leave-notify-event", self._leave)
        self.kind = None

    def _leave(self, _w, ev):
        if ev.detail != Gdk.NotifyType.INFERIOR:
            self.hovered = False

    def on_key(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.close_bubble()
            return True
        return False

    def on_draw(self, _w, cr):
        a = self.get_allocation()
        w, h = a.width, a.height - self.TAIL
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        r, x0, y0, x1, y1 = 12, 1.5, 1.5, w - 1.5, h - 1.5
        tx = min(max(self.tail_x, 30), w - 30)
        cr.new_path()
        cr.arc(x1 - r, y0 + r, r, -math.pi / 2, 0)
        cr.arc(x1 - r, y1 - r, r, 0, math.pi / 2)
        cr.line_to(tx + 9, y1); cr.line_to(tx + 13, a.height - 1.5); cr.line_to(tx - 7, y1)
        cr.arc(x0 + r, y1 - r, r, math.pi / 2, math.pi)
        cr.arc(x0 + r, y0 + r, r, math.pi, 3 * math.pi / 2)
        cr.close_path()
        cr.set_source_rgba(*BUBBLE_BG[art.SUIT], 0.95); cr.fill_preserve()
        col = {"crit": RED, "warn": AMBER}.get(self.level, art.CYAN)
        cr.set_source_rgba(*col, 0.85); cr.set_line_width(1.5); cr.stroke()
        # HUD corner ticks
        cr.set_source_rgba(*col, 1); cr.set_line_width(2)
        L = 12
        for (px, py, dx, dy) in ((x0 + 4, y0 + 4, 1, 1), (x1 - 4, y0 + 4, -1, 1)):
            cr.move_to(px, py + dy * L); cr.line_to(px, py); cr.line_to(px + dx * L, py); cr.stroke()
        return False

    # -- content helpers -------------------------------------------------------------------
    def clear(self):
        for ch in self.box.get_children():
            self.box.remove(ch); ch.destroy()
        if self.hide_timer:
            GLib.source_remove(self.hide_timer); self.hide_timer = None

    def label(self, text, cls=None, selectable=False, width=46):
        lb = Gtk.Label(label=text, xalign=0)
        lb.set_line_wrap(True); lb.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        lb.set_max_width_chars(width); lb.set_selectable(selectable)
        if cls:
            lb.get_style_context().add_class(cls)
        return lb

    def title(self, text):
        row = Gtk.Box(spacing=6)
        row.pack_start(self.label("◈  " + text.upper(), "title"), True, True, 0)
        x = Gtk.Button(label="×"); x.set_relief(Gtk.ReliefStyle.NONE)
        x.connect("clicked", lambda *_: self.close_bubble())
        row.pack_end(x, False, False, 0)
        self.box.pack_start(row, False, False, 0)

    def buttons(self, items, cols=None):
        if not items:
            return
        if cols:
            grid = Gtk.Grid(column_spacing=6, row_spacing=6, column_homogeneous=True)
            for i, (lbl, cb, *rest) in enumerate(items):
                b = Gtk.Button(label=lbl); b.connect("clicked", lambda _b, f=cb: f())
                if rest and rest[0]:
                    b.get_style_context().add_class("primary")
                grid.attach(b, i % cols, i // cols, 1, 1)
            self.box.pack_start(grid, False, False, 0)
        else:
            row = Gtk.Box(spacing=6)
            for lbl, cb, *rest in items:
                b = Gtk.Button(label=lbl); b.connect("clicked", lambda _b, f=cb: f())
                if rest and rest[0]:
                    b.get_style_context().add_class("primary")
                row.pack_start(b, False, False, 0)
            self.box.pack_start(row, False, False, 0)

    def scroller(self, child, max_h=280):
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_propagate_natural_height(True); sw.set_max_content_height(max_h)
        sw.add(child)
        return sw

    def present_bubble(self, kind, level=None, autohide=None, focus=False):
        self.kind, self.level = kind, level
        self.app.stop_walk()
        if self.hide_timer:                    # an earlier bubble's auto-hide mustn't close this one
            GLib.source_remove(self.hide_timer); self.hide_timer = None
        self.box.show_all()
        self.resize(1, 1)
        if focus and self.get_visible() and not self.get_accept_focus():
            # KWin (and other WMs) won't activate a window that was mapped as "no keyboard" and
            # switched to accept focus later, so the Ask box showed up but never got the keys.
            # Remap it as a window that accepts focus from the start: that's the normal path.
            self.hide()
        self.set_accept_focus(focus)
        self.set_focus_on_map(focus)
        self.show_all()
        self.place()
        if focus:
            self.take_focus()
        if autohide:
            self.hide_timer = GLib.timeout_add_seconds(autohide, self._autohide)
        self.queue_draw()

    def _autohide(self):
        if self.hovered:
            return True
        self.hide_timer = None
        self.close_bubble()
        return False

    def take_focus(self):
        """Activate with a real timestamp: KWin (and other WMs with focus-stealing prevention) ignore
        a timestamp-less request, so the Ask box would show up but never get the keyboard."""
        ts = Gtk.get_current_event_time()
        gw = self.get_window()
        if not ts and gw is not None:
            try:
                gi.require_version("GdkX11", "3.0")
                from gi.repository import GdkX11
                if isinstance(gw, GdkX11.X11Window):
                    ts = GdkX11.x11_get_server_time(gw)
            except (ValueError, ImportError, AttributeError):
                pass
        self._focus_ts = ts
        self.present_with_time(ts)
        if gw is not None:
            gw.focus(ts)
        GLib.timeout_add(150, self._refocus)          # once more after the WM has placed us

    def _refocus(self):
        if self.get_visible() and self.get_accept_focus() and not self.is_active():
            self.present_with_time(self._focus_ts)
            gw = self.get_window()
            if gw is not None:
                gw.focus(self._focus_ts)
        return False

    def close_bubble(self):
        self.hide()
        if self.hide_timer:
            GLib.source_remove(self.hide_timer); self.hide_timer = None
        kind, self.kind = self.kind, None
        self.app.bubble_closed(kind)

    def place(self):
        if not self.get_visible():
            return
        yx, yy = self.app.get_position()
        yw, yh = self.app.get_size()
        a = self.get_allocation()
        bw, bh = max(a.width, 1), max(a.height, 1)
        wa = self.app.workarea()
        head_x = yx + yw * 0.5
        x = int(min(max(head_x - bw + 70, wa.x + 6), wa.x + wa.width - bw - 6))
        y = int(max(yy - bh + 22, wa.y + 6))
        tx = head_x - x
        if abs(tx - self.tail_x) > 0.5:
            self.tail_x = tx; self.queue_draw()
        self.move(x, y)


# ================================================================================ the yeti
class Yeti(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.conf = load_conf()
        self.suit = "dark" if read_mode() == "ops" else "bruce"
        os.makedirs(CHAT_DIR, exist_ok=True)
        s = self.conf["scale"]
        self.S = s
        self.W, self.H = int(150 * s), int(152 * s)
        self.set_title(self.name)
        self.set_decorated(False); self.set_resizable(False)
        self.set_skip_taskbar_hint(True); self.set_skip_pager_hint(True)
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        self.set_accept_focus(False)
        self.set_keep_below(True)
        self.stick()
        rgba_window(self)
        self.set_size_request(self.W, self.H)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.POINTER_MOTION_MASK)
        self.connect("draw", self.on_draw)
        self.connect("button-press-event", self.on_press)
        self.connect("button-release-event", self.on_release)
        self.connect("motion-notify-event", self.on_motion)
        self.connect("configure-event", self.on_configure)
        self.connect("destroy", Gtk.main_quit)

        set_ops_accent(read_accent(self.conf))
        self.suit = "dark" if read_mode() == "ops" else "bruce"
        art.set_suit(self.suit)
        self.pending_suit = None
        self.css = prov = Gtk.CssProvider(); prov.load_from_data(css_for(self.suit))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.bubble = Bubble(self)
        self.mon = monitor.Monitor(self.conf["monitor"])
        self.taskman = None

        # animation state
        self.t0 = time.monotonic(); self.t = 0.0
        self.look = [0.0, 0.0]; self.look_target = None; self.look_until = 0
        self.next_blink = 2.0; self.blink = 0.0
        self.override = None; self.override_until = 0
        self.wave_until = 0; self.hop_start = -10; self.shiver_until = 0
        self.thinking = False
        self.sleeping = False
        self.napping_until = 0
        self.raised = False
        self.last_pointer = None; self.last_activity = time.monotonic()
        self.next_idle_act = time.monotonic() + random.uniform(40, 90)
        self.press = None; self.click_timer = None; self.dragging = False
        self.alert_shown = {}           # issue id -> last time we popped a bubble for it
        self.snooze_until = 0
        self.alert_queue = []
        self.chat_session = None; self.chat_log = []; self.chat_proc = None

        # roaming + cave state
        wa = self.workarea()
        self.floor_y = wa.y + wa.height - self.H
        rl = self.conf["roam_left"] if self.conf["roam_left"] is not None else wa.x
        rr = self.conf["roam_right"] if self.conf["roam_right"] is not None else wa.x + wa.width - self.W
        self.roam = (max(wa.x, min(rl, rr)), min(wa.x + wa.width - self.W, max(rl, rr)))
        cx = self.conf["cave_x"] if self.conf["cave_x"] is not None else self.roam[1]
        self.cave_x = min(max(cx, wa.x), wa.x + wa.width - self.W)
        self.pos_x = float(self.cave_x)
        self.state = "cave"           # home | walking | entering | exiting | cave
        self.walk_target = None; self.on_arrive = None; self.facing = 1; self.step = 0.0
        self.cave_t0 = 0; self.cave_alpha = 0.0; self.door_open = 0.0; self.depth = 1.0; self.shade = 1.0
        self.after_exit = None; self.knock_pending = False
        self.stretch_until = 0
        now = time.monotonic()
        self.last_interaction = now
        self.next_roam = now + random.uniform(15, 30)

        self.move(int(self.pos_x), self.floor_y)
        self.frame_timer = None
        self._fps = None
        self.covered = False
        GLib.timeout_add(1000, self.check_covered)
        GLib.timeout_add_seconds(self.conf["monitor"]["interval"], self.check_system)
        self.write_pid()
        unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, self.on_knock_signal)
        unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR2, lambda: (self.check_mode(), True)[1])
        unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGHUP, lambda: (self.open_settings(), True)[1])
        if "--settings" in sys.argv:
            GLib.timeout_add(1500, lambda: (self.open_settings(), False)[1])
        GLib.timeout_add(1200, lambda: (self.start_exit(self.greet), False)[1])

    # -- geometry ------------------------------------------------------------------------------
    def workarea(self):
        """Monitor workarea, trimmed by any bottom xfce4-panel that doesn't reserve space."""
        if getattr(self, "_wa", None) is not None:
            return self._wa
        disp = Gdk.Display.get_default()
        mon = disp.get_primary_monitor() or disp.get_monitor(0)
        wa = mon.get_workarea()
        try:
            ids = subprocess.run(["xprop", "-root", "_NET_CLIENT_LIST_STACKING"], capture_output=True,
                                 text=True, timeout=3).stdout.split("#")[-1].replace(",", " ").split()
            bottom = wa.y + wa.height
            for wid in ids:
                cls = subprocess.run(["xprop", "-id", wid, "WM_CLASS"], capture_output=True, text=True, timeout=3).stdout
                if "xfce4-panel" not in cls:
                    continue
                info = subprocess.run(["xwininfo", "-id", wid], capture_output=True, text=True, timeout=3).stdout
                g = {k: int(v) for k, v in re.findall(r"(Absolute upper-left Y|Height):\s+(-?\d+)", info)}
                top, h = g.get("Absolute upper-left Y", -1), g.get("Height", 0)
                if h > 8 and top > wa.y + wa.height / 2:
                    # bottom panel: stand on top of it, even while it's auto-hidden off-screen
                    bottom = min(bottom, wa.y + wa.height - h)
            wa.height = bottom - wa.y
        except (OSError, subprocess.SubprocessError):
            pass
        self._wa = wa
        return wa

    def input_shape(self):
        """Only the yeti's body catches clicks; the transparent corners pass through."""
        s = self.S
        reg = cairo.Region()
        for (x, y, w, h) in ((22, 10, 106, 74), (14, 70, 122, 66), (30, 130, 90, 18)):
            reg.union(cairo.RectangleInt(int(x * s), int(y * s), int(w * s), int(h * s)))
        self.input_shape_combine_region(reg)

    def on_configure(self, *_):
        if self.bubble.get_visible():
            self.bubble.place()
        return False

    # -- animation -----------------------------------------------------------------------------
    def set_fps(self, fps):
        if getattr(self, "_fps", None) == fps:
            return
        self._fps = fps
        if self.frame_timer:
            try:
                GLib.source_remove(self.frame_timer)
            except Exception:
                pass
            self.frame_timer = None
        if fps:
            self.frame_timer = GLib.timeout_add(int(1000 / fps), self.tick)

    def mood(self):
        now = time.monotonic()
        if self.override and now < self.override_until:
            return self.override
        if self.thinking:
            return "think"
        lvl = self.mon.worst_level()
        if self.raised and lvl:
            return "alert" if lvl == "crit" else "worried"
        if self.sleeping:
            return "sleep"
        return "happy"

    def set_override(self, mood, secs):
        self.override, self.override_until = mood, time.monotonic() + secs

    def tick(self):
        now = time.monotonic()
        dt = now - self.t0 - self.t
        self.t = now - self.t0
        # hidden behind an app window (e.g. a maximized browser): nothing to draw, just idle
        if (self.covered and self.state == "home" and not self.raised and not self.dragging
                and not self.bubble.get_visible()):
            self.set_fps(1)
            return True
        # pointer → eye tracking + activity / sleep (an X round-trip, so at most ~4×/s)
        if now - getattr(self, "_ptr_t", 0) > 0.25:
            self._ptr_t = now
            try:
                seat = Gdk.Display.get_default().get_default_seat()
                _scr, self._ptr_x, self._ptr_y = seat.get_pointer().get_position()
            except Exception:
                self._ptr_x = self._ptr_y = None
        px, py = getattr(self, "_ptr_x", None), getattr(self, "_ptr_y", None)
        if px is not None:
            if self.last_pointer and (abs(px - self.last_pointer[0]) + abs(py - self.last_pointer[1])) > 2:
                self.last_activity = now
                if self.sleeping:
                    self.wake()
            self.last_pointer = (px, py)
        if not self.sleeping and not self.thinking and now - self.last_activity > self.conf["sleep_after_min"] * 60:
            self.sleeping = True
        wx, wy = (self.get_position() if self.dragging else (self.pos_x, self.floor_y))
        if self.look_target and now < self.look_until:
            tx, ty = self.look_target
        elif px is not None:
            ex, ey = wx + (15 + 60) * self.S, wy + (14 + 52) * self.S
            vx, vy = px - ex, py - ey
            d = math.hypot(vx, vy) or 1
            k = min(1.0, d / 180) * 2.6
            tx, ty = vx / d * k, vy / d * k * 0.8
        else:
            tx = ty = 0
        if self.thinking:
            tx, ty = 2.0, -2.5
        self.look[0] += (tx - self.look[0]) * 0.25
        self.look[1] += (ty - self.look[1]) * 0.25
        # blink
        if self.t > self.next_blink:
            ph = (self.t - self.next_blink) / 0.18
            self.blink = math.sin(min(ph, 1.0) * math.pi)
            if ph >= 1:
                self.blink = 0
                self.next_blink = self.t + random.uniform(2.5, 6.5) * (0.3 if random.random() < 0.15 else 1)
        if self.state in ("entering", "exiting"):
            self.cave_step(now)
        elif self.state == "walking":
            self.walk_step(dt)
        elif self.state == "home" and not self.busy():
            if now - self.last_interaction > self.conf["cave_after_min"] * 60 and not self.mon.active:
                self.go_to_cave()
            elif now > self.next_roam and not self.sleeping:
                self.roam_action(now)
        if self.state == "cave":
            self.set_fps(0)                 # nothing to draw: no timer at all while he's inside
            return False
        if self.state == "walking":
            self.look[0] += (self.facing * 2.6 - self.look[0]) * 0.3
        moving = (self.state != "home" or now - self.hop_start < 0.6 or now < self.wave_until
                  or now < self.stretch_until or self.dragging
                  or (self.override and now < self.override_until) or self.thinking)
        if moving:
            self.set_fps(self.conf["fps"])
        else:
            self.set_fps(5 if self.sleeping else self.conf.get("idle_fps", 6))
        # skip the redraw when nothing visible changed (common while he just stands and breathes)
        p = self.pose()
        sig = (p["mood"], round(p["bob"] * 2), round(p["look"][0] * 2), round(p["look"][1] * 2),
               round(p["blink"] * 6), round(p["arm_l"] * 30), round(p["arm_r"] * 30), round(p["shiver"]),
               round(p["foot_l"]), round(p["foot_r"]), round(p["lean"] * 50), p["glow"],
               round(self.cave_alpha * 20), round(self.door_open * 20), round(self.depth * 20),
               int(self.t * 4) if p["mood"] in ("sleep", "think", "alert", "worried") else 0,
               int(self.t * 2))                      # belly core pulse, sparkles (2 steps/s)
        if sig != getattr(self, "_last_sig", None):
            self._last_sig = sig
            self.queue_draw()
        return True

    # -- roaming -------------------------------------------------------------------------------
    def busy(self):
        return (self.bubble.get_visible() or self.thinking or self.raised or self.dragging
                or self.press is not None or bool(self.alert_queue))

    def roam_action(self, now):
        self.next_roam = now + random.uniform(12, 32)
        if not self.conf["roam"]:
            return
        r = random.random()
        lo, hi = self.roam
        if r < 0.55 and hi - lo > 80:
            for _ in range(6):
                tx = random.uniform(lo, hi)
                if abs(tx - self.pos_x) > 70:
                    break
            self.walk_to(tx)
        elif r < 0.70:
            self.look_target = (random.choice([-2.8, 2.8]), random.uniform(-1.5, 1)); self.look_until = now + 1.6
        elif r < 0.80:
            self.wave_until = now + 1.6
        elif r < 0.90:
            self.hop_start = now
        else:
            self.stretch_until = now + 1.4

    def walk_to(self, x, then=None, rush=False):
        self.walk_target = float(x); self.on_arrive = then; self.rush = rush
        if rush:
            self.set_fps(self.conf["fps"])
        self.facing = 1 if x > self.pos_x else -1
        self.state = "walking"

    def stop_walk(self):
        if self.state == "walking":
            self.state = "home"; self.walk_target = None; self.on_arrive = None

    def walk_step(self, dt):
        speed = walk_multiplier(self.conf["walk_speed"]) * WALK_BASE * (4.0 if getattr(self, "rush", False) else 1.0)
        d = self.walk_target - self.pos_x
        stepd = min(abs(d), speed * max(0.0, min(dt, 0.2)))
        self.pos_x += stepd if d > 0 else -stepd
        self.step += stepd / 9.0
        self.move(int(round(self.pos_x)), self.floor_y)
        if abs(self.walk_target - self.pos_x) < 0.5:
            cb = self.on_arrive
            self.state = "home"; self.walk_target = None; self.on_arrive = None
            self.next_roam = time.monotonic() + random.uniform(10, 25)
            if callable(cb):
                cb()

    def check_covered(self):
        """Is he completely behind an app window? (needs Wnck; without it he never pauses)"""
        try:
            if not hasattr(self, "_wnck"):
                gi.require_version("Wnck", "3.0")
                from gi.repository import Wnck
                self._wnck = Wnck; Wnck.Screen.get_default().force_update()
        except (ImportError, ValueError):
            return False
        Wnck = self._wnck
        scr = Wnck.Screen.get_default(); ws = scr.get_active_workspace()
        x, y, w, h = int(self.pos_x), self.floor_y, self.W, self.H
        was = self.covered
        self.covered = any(
            wx <= x and wy <= y and wx + ww >= x + w and wy + wh >= y + h
            for win in scr.get_windows()
            if win.get_window_type() == Wnck.WindowType.NORMAL and not win.is_minimized()
            and (ws is None or win.is_visible_on_workspace(ws))
            for wx, wy, ww, wh in [win.get_geometry()])
        if was and not self.covered and self.state == "home":
            self._last_sig = None
            self.set_fps(self.conf.get("idle_fps", 6))
        return True

    # -- Bruce / Dark Night ------------------------------------------------------------------
    @property
    def name(self):
        return alter_ego(self.conf)["name"] if self.suit == "dark" else self.conf["name"]

    def apply_suit(self, suit):
        self.suit = suit
        art.set_suit(suit)
        self.css.load_from_data(css_for(suit))
        self.set_title(self.name)
        self.chat_session = None; self.chat_log = []       # each of them keeps his own conversation
        self._last_sig = None
        self.queue_draw(); self.bubble.queue_draw()

    def check_mode(self):
        """Ops mode on → Bruce goes into the cave and Dark Night comes out (and back again)."""
        accent = read_accent(self.conf)
        if accent != OPS_ACCENT:                     # desk-mode changed the ops colour
            set_ops_accent(accent)
            if self.suit == "dark":
                self.css.load_from_data(css_for("dark")); self._last_sig = None
                self.queue_draw(); self.bubble.queue_draw()
        want = "dark" if read_mode() == "ops" else "bruce"
        if want == self.suit and self.pending_suit is None:
            return
        if want == self.suit:                       # switched back before the change finished
            self.pending_suit = None
            return
        self.pending_suit = want
        if self.state == "cave":
            self._finish_suit_change()
        elif self.state in ("home", "walking"):
            self.go_to_cave("suit")
        elif self.state == "exiting":                   # he's just coming out: go back in once he's out
            GLib.timeout_add(600, lambda: (self.check_mode() if self.state != "exiting" else None,
                                           self.state == "exiting")[1])
        # entering: handled when the door shuts

    def _finish_suit_change(self):
        suit, self.pending_suit = self.pending_suit, None
        self.apply_suit(suit)
        GLib.timeout_add(900, lambda: (self.start_exit(self.greet), False)[1])

    def set_mode(self, mode):
        """Menu: switch the whole desktop if desk-mode is installed, otherwise just the yeti."""
        cmd = shutil.which("desk-mode") or (os.path.expanduser("~/.local/bin/desk-mode")
                                            if os.path.exists(os.path.expanduser("~/.local/bin/desk-mode")) else None)
        if cmd:
            spawn(cmd, mode)                         # it writes the mode file and signals us
        else:
            write_mode(mode); self.check_mode()

    # -- the cave ------------------------------------------------------------------------------
    ENTER = (0.7, 1.5, 3.0, 3.7, 4.4)   # door fades in · door opens · walks in · door shuts · door fades

    def go_to_cave(self, reason="idle"):
        if self.state in ("cave", "entering"):
            return
        self.bubble.close_bubble()
        self.sleeping = False
        self.cave_speed = 2.0 if reason == "suit" else 1.0   # mode switch: hurry, and a quicker door
        if abs(self.pos_x - self.cave_x) > 1:
            self.walk_to(self.cave_x, then=self.start_enter, rush=reason == "suit")
        else:
            self.start_enter()

    def start_enter(self):
        self.state = "entering"; self.cave_t0 = time.monotonic()
        self.facing = 1

    def start_exit(self, then=None):
        self.after_exit = then
        if self.state == "exiting":
            return
        if self.state == "entering":
            self.knock_pending = True
            return
        self.pos_x = float(self.cave_x)
        self.move(int(self.pos_x), self.floor_y)
        self.state = "exiting"; self.cave_t0 = time.monotonic()
        self.cave_alpha, self.door_open, self.depth, self.shade = 0.0, 0.0, 1.0, 1.0
        self.show_all(); self.input_shape()
        self.set_fps(self.conf["fps"])

    def cave_step(self, now):
        a, b, c, d, e = self.ENTER
        el = (now - self.cave_t0) * getattr(self, "cave_speed", 1.0)
        if self.state == "exiting":
            el = e - el                   # play the same timeline backwards
        clamp = lambda v: max(0.0, min(1.0, v))
        self.cave_alpha = clamp(el / a) if el < d else clamp(1 - (el - d) / (e - d))
        self.door_open = clamp((el - a) / (b - a)) if el < c else clamp(1 - (el - c) / (d - c))
        self.depth = self.shade = clamp((el - b) / (c - b))
        if b <= el <= c:
            self.step += 0.25
        done = (now - self.cave_t0) * getattr(self, "cave_speed", 1.0) >= e
        if not done:
            return
        if self.state == "entering":
            self.state = "cave"
            self.cave_alpha = self.door_open = 0.0
            self.hide()
            self.set_fps(0)
            if self.pending_suit:
                self.knock_pending = False
                self._finish_suit_change()
            elif self.knock_pending:
                self.knock_pending = False
                GLib.timeout_add(500, lambda: (self.start_exit(self.after_exit), False)[1])
        else:
            self.state = "home"; self.cave_speed = 1.0
            self.cave_alpha = self.door_open = 0.0; self.depth = self.shade = 0.0
            self.last_interaction = now
            self.next_roam = now + random.uniform(12, 25)
            cb, self.after_exit = self.after_exit, None
            if cb:
                cb()

    # -- knocking --------------------------------------------------------------------------------
    def write_pid(self):
        try:
            with open(PID_PATH, "w") as f:
                f.write(str(os.getpid()))
        except OSError:
            pass

    def on_knock_signal(self):
        self.knock()
        return True

    def knock(self):
        self.last_interaction = time.monotonic()
        if self.state in ("cave", "entering"):
            lines = (["Who goes there? …Ah. It's you.", "The night watch answers.",
                      "I heard you the first time.", f"{self.name}, on station."] if self.suit == "dark" else
                     ["Who's there? …Oh, it's you! Hi!", "Coming, coming! I was just tidying the cave.",
                      "Knock knock? Bruce is in!", "You rang? I'm all ears. Well, horns."])
            self.start_exit(lambda: self.say(random.choice(lines), autohide=6,
                                             mood="happy" if self.suit == "dark" else "giggle"))
        elif self.state == "exiting":
            pass
        else:
            self.stop_walk()
            self.hop_start = time.monotonic(); self.wave_until = time.monotonic() + 1.5
            self.say("Already on watch." if self.suit == "dark" else "I'm right here! No need to knock.",
                     autohide=4, mood="giggle")

    def pose(self):
        now = time.monotonic()
        m = self.mood()
        sleep = m == "sleep"
        bob = math.sin(self.t * (1.1 if sleep else 2.1)) * (1.6 if sleep else 1.1)
        hp = now - self.hop_start
        if 0 <= hp < 0.5:
            bob -= math.sin(hp / 0.5 * math.pi) * 9
        arm_l = 0.06 * math.sin(self.t * 1.3)
        arm_r = -0.06 * math.sin(self.t * 1.3 + 1)
        if now < self.stretch_until:
            arm_l, arm_r = 2.3, -2.3
        if now < self.wave_until:
            arm_r = -2.1 + 0.4 * math.sin(self.t * 11)
        if m == "giggle":
            arm_l, arm_r = 0.5 + 0.2 * math.sin(self.t * 14), -0.5 - 0.2 * math.sin(self.t * 14)
        if m in ("alert", "surprised"):
            arm_l, arm_r = 1.2, -1.2
        shiver = 0.0
        if m == "alert" or now < self.shiver_until:
            shiver = math.sin(self.t * 47) * 1.1
        lvl = self.mon.worst_level()
        glow = RED if lvl == "crit" else (AMBER if lvl == "warn" else art.CYAN)
        foot_l = foot_r = lean = 0.0
        if self.state == "walking" or (self.state in ("entering", "exiting") and 0 < self.depth < 1):
            foot_l = max(0.0, math.sin(self.step)) * 4.0
            foot_r = max(0.0, -math.sin(self.step)) * 4.0
            bob -= abs(math.sin(self.step)) * 1.4
            if self.state == "walking":
                lean = self.facing * 0.05
                arm_l, arm_r = 0.25 * math.sin(self.step), 0.25 * math.sin(self.step)
        return dict(mood=m, bob=bob, blink=0 if m in ("sleep", "giggle") else self.blink,
                    look=tuple(self.look), arm_l=arm_l, arm_r=arm_r, shiver=shiver, glow=glow, t=self.t,
                    foot_l=foot_l, foot_r=foot_r, lean=lean, depth=self.depth, shade=self.shade)

    def on_draw(self, _w, wcr):
        # Render into an in-memory image, then copy it to the window in one paint: drawing
        # straight onto the ARGB X window is ~5x slower on this kind of hardware.
        if getattr(self, "_buf", None) is None:
            self._buf = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.W, self.H)
        cr = cairo.Context(self._buf)
        cr.set_operator(cairo.OPERATOR_CLEAR); cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        self._render(cr)
        self._buf.flush()
        wcr.set_operator(cairo.OPERATOR_SOURCE)
        wcr.set_source_surface(self._buf, 0, 0); wcr.paint()
        return True

    def _render(self, cr):
        cr.scale(self.S, self.S); cr.translate(15, 14)
        if self.state == "cave":
            return True
        pose = self.pose()
        if self.cave_alpha > 0.01:
            art.draw_cave_back(cr, self.cave_alpha, self.t)
            behind = self.depth < 0.5          # door shuts behind him when he's outside
            if behind:
                art.draw_cave_door(cr, self.door_open, self.cave_alpha, self.t)
            cr.save()
            if self.depth > 0.12:
                art.cave_hole(cr); cr.clip()
            if self.shade < 0.999:
                art.draw(cr, pose)
            cr.restore()
            if not behind:
                art.draw_cave_door(cr, self.door_open, self.cave_alpha, self.t)
        else:
            art.draw(cr, pose)
        return True

    # -- input ---------------------------------------------------------------------------------
    def on_press(self, _w, ev):
        self.last_activity = self.last_interaction = time.monotonic()
        if self.state in ("entering", "exiting", "cave"):
            return True
        self.stop_walk()
        if self.sleeping:
            self.wake()
        if ev.button == 1:
            if ev.type == Gdk.EventType._2BUTTON_PRESS:
                if self.click_timer:
                    GLib.source_remove(self.click_timer); self.click_timer = None
                self.pet()
                return True
            if ev.type == Gdk.EventType.BUTTON_PRESS:
                self.press = (ev.x_root, ev.y_root, ev.time); self.dragging = False
        elif ev.button == 3 and ev.type == Gdk.EventType.BUTTON_PRESS:
            self.context_menu(ev)
        return True

    def on_motion(self, _w, ev):
        if self.press and (ev.state & Gdk.ModifierType.BUTTON1_MASK):
            if abs(ev.x_root - self.press[0]) + abs(ev.y_root - self.press[1]) > 6:
                self.dragging = True
                self.set_override("surprised", 1.2)
                self.begin_move_drag(1, int(self.press[0]), int(self.press[1]), self.press[2])
                self.press = None
                GLib.timeout_add(300, self._drag_done)
        return True

    def on_release(self, _w, ev):
        if ev.button == 1 and self.press and not self.dragging:
            if self.click_timer:
                GLib.source_remove(self.click_timer)
            self.click_timer = GLib.timeout_add(260, self._single_click)
        self.press = None
        return True

    def _single_click(self):
        self.click_timer = None
        if self.bubble.get_visible() and self.bubble.kind == "menu":
            self.bubble.close_bubble()
        else:
            self.show_menu()
        return False

    def _drag_done(self):
        """Poll until the WM move ends, then drop him back onto the floor where he was let go."""
        x, _y = self.get_position()
        if getattr(self, "_last_drag_x", None) != x:
            self._last_drag_x = x
            return True
        self._last_drag_x = None
        self.dragging = False
        self.pos_x = float(x)
        self.move(x, self.floor_y)
        self.hop_start = time.monotonic()
        return False

    def wake(self):
        self.sleeping = False
        self.set_override("surprised", 0.7)
        self.wave_until = time.monotonic() + 1.4

    def pet(self):
        self.set_override("giggle", 1.6)
        self.hop_start = time.monotonic()
        if not self.bubble.get_visible() and self.suit == "dark":
            self.say(random.choice([
                "*ruffles feathers*", "Eyes on the perimeter.", "Bruce? Never met him.",
                "The night is quiet. Good.", "Caw.", "Careful. The hammer is not a toy."]), autohide=4)
        elif not self.bubble.get_visible():
            self.say(random.choice([
                "Hehe, that tickles!", "*happy yeti noises*", "Fur status: fluffy.",
                "I'm keeping an eye on things for you.", "All warm in here, promise.",
                "Brrr… I mean, purrr.", "Thanks! Back to watching the lab.",
                f"{alter_ego(self.conf)['name']}? Never heard of him. *shifty eyes*"]), autohide=4)

    def context_menu(self, ev):
        m = Gtk.Menu()

        def item(label, cb):
            it = Gtk.MenuItem(label=label); it.connect("activate", lambda *_: cb()); m.append(it)
        item("Ask " + self.name + "…", self.show_ask)
        item("Go to the cave", lambda: self.go_to_cave("asked"))
        if time.monotonic() < self.snooze_until:
            item("Un-snooze alerts", lambda: setattr(self, "snooze_until", 0))
        else:
            item("Snooze alerts for an hour", lambda: self.snooze(3600))
        if self.suit == "dark":
            item("Stand down (normal mode)", lambda: self.set_mode("normal"))
        else:
            item("Suit up (ops mode)", lambda: self.set_mode("ops"))
        item("Roaming: " + ("on (click to stop)" if self.conf["roam"] else "off (click to allow)"), self.toggle_roam)
        item("Settings…", self.open_settings)
        m.append(Gtk.SeparatorMenuItem())
        item("Quit " + self.name, Gtk.main_quit)
        m.show_all()
        m.popup_at_pointer(ev)
        self._ctx = m

    def open_settings(self):
        if getattr(self, "settings_win", None):
            self.settings_win.present(); return
        import settings
        self.settings_win = settings.Settings(self, sys.modules[__name__])
        self.settings_win.connect("destroy", lambda *_: setattr(self, "settings_win", None))
        self.settings_win.present()

    def open_config_file(self):
        if not os.path.exists(CONF_PATH):
            save_conf(self.conf)
        spawn(*(cmd_for("editor", CONF_PATH) or ["xdg-open", CONF_PATH]))

    def reload_conf(self):
        """Settings were saved: pick them up without a restart (size needs one)."""
        self.conf = load_conf()
        self.check_mode()
        self.queue_draw()

    def toggle_roam(self):
        self.conf["roam"] = not self.conf["roam"]
        save_conf(self.conf)
        self.say("Okay, I'll wander around a bit." if self.conf["roam"] else "Okay, I'll stay put.", autohide=4)

    def snooze(self, secs):
        self.snooze_until = time.monotonic() + secs
        self.say("Okay, I'll stay quiet for an hour unless something's on fire.", autohide=5)

    # -- bubbles -------------------------------------------------------------------------------
    def say(self, text, title=None, buttons=None, level=None, autohide=None, mood=None):
        if self.state in ("cave", "entering", "exiting"):
            return                       # he's in the cave; nobody to talk to
        b = self.bubble
        b.clear()
        b.title(title or self.name)
        b.box.pack_start(b.label(text, selectable=False), False, False, 0)
        if buttons:
            b.buttons(buttons)
        b.present_bubble("say", level=level, autohide=autohide)
        write_said(title or self.name, text, level)
        if mood:
            self.set_override(mood, 1.5)

    def bubble_closed(self, kind):
        if self.raised and kind in ("alert",):
            self.lower_to_desktop()
        if self.alert_queue and kind == "alert":
            GLib.timeout_add(600, self._next_alert)

    def greet(self):
        h = time.localtime().tm_hour
        hello = "Morning!" if h < 12 else ("Afternoon!" if h < 18 else "Evening!")
        self.wave_until = time.monotonic() + 1.8
        if self.suit == "dark":
            ae = alter_ego(self.conf)
            self.say(f"{ae['name']}, on watch. {ae['greet']} {self.conf['name']} is… resting. "
                     "Stand down from my right-click menu when you're done.", autohide=10)
            return False
        self.say(f"{hello} I'm {self.name}. I'll keep watch over this laptop and the lab. "
                 "Click me for options, double-click to say hi. If you don't need me for a while "
                 "I'll head into my cave: knock on the taskbar door to call me back.", autohide=10)
        return False

    def show_menu(self):
        self.last_interaction = time.monotonic()
        b = self.bubble
        b.clear()
        h = time.localtime().tm_hour
        hello = "Morning" if h < 12 else ("Afternoon" if h < 18 else "Evening")
        b.title(self.name)
        lines = self.mon.summary_lines()
        issues = list(self.mon.active.values())
        if issues:
            msg = f"{hello}! Heads up: " + "; ".join(i["title"].lower() for i in issues[:3]) + "."
        else:
            msg = f"{hello}! Everything looks good. What do you need?"
        b.box.pack_start(b.label(msg), False, False, 0)
        b.box.pack_start(b.label(lines[0], "dim"), False, False, 0)
        url = self.conf["homepage_url"]
        b.buttons([
            ("Ask " + self.name + "…", self.show_ask, True),
            ("Terminal", lambda: self.run(cmd_for("terminal"))),
            ("Files", lambda: self.run(cmd_for("files", os.path.expanduser("~")))),
            ("Task manager", self.show_tasks),
            ("System check", self.show_status),
            ("Homelab", lambda: self.run(cmd_for("browser", url)) if url
             else self.say("Set homepage_url in ~/.config/desk-yeti/config.json first.")),
            ("Tailscale", self.show_tailscale),
            ("Screenshot", lambda: self.run(cmd_for("screenshot"))),
            ("Lock screen", lambda: self.run(cmd_for("lock"))),
            ("Settings", lambda: self.run(cmd_for("settings"))),
        ], cols=2)
        b.present_bubble("menu")

    def run(self, argv):
        self.bubble.close_bubble()
        if not argv:
            self.say("I couldn't find an app for that on this system.", mood="worried")
            return
        if not spawn(*argv):
            self.say(f"Couldn't start {argv[0]}.", mood="worried")

    def show_tasks(self):
        self.bubble.close_bubble()
        if self.taskman:
            self.taskman.present()
        else:
            self.taskman = tasks.TaskManager(on_close=lambda: setattr(self, "taskman", None))

    def show_status(self):
        b = self.bubble
        b.clear(); b.title("System check")
        issues = list(self.mon.active.values())
        b.box.pack_start(b.label("\n".join(self.mon.summary_lines())), False, False, 0)
        if issues:
            b.box.pack_start(b.label("Issues:\n" + "\n".join(f"• {i['title']}: {i['text']}" for i in issues)),
                             False, False, 0)
        else:
            b.box.pack_start(b.label("No problems spotted.", "dim"), False, False, 0)
        b.buttons([("Task manager", self.show_tasks), ("Tailscale", self.show_tailscale),
                   ("Back", self.show_menu)])
        b.present_bubble("status", level=self.mon.worst_level())
        self.set_override("think", 1.0)

    def show_tailscale(self):
        b = self.bubble
        b.clear(); b.title("Tailscale")
        hl = self.mon.snap.get("homelab") if self.mon.snap else None
        if not hl or not hl.get("tsmode"):
            b.box.pack_start(b.label("No Tailscale data yet (the right Conky panel's fetcher provides it)."), False, False, 0)
        else:
            mode = {"home": "At home: lab traffic goes straight over the LAN.",
                    "away": "Away: reaching the lab through pve's subnet route.",
                    "down": "Tailscale is DOWN."}.get(hl["tsmode"], hl["tsmode"])
            b.box.pack_start(b.label(mode), False, False, 0)
            rows = []
            for t in hl["tsdev"]:
                mark = "●" if t["online"] else "○"
                tail = t["ip"] if t["online"] else (t["ago"] or "offline")
                rows.append(f"{mark} {t['name']}{'  (this laptop)' if t['self'] else ''}  ·  {tail}")
            b.box.pack_start(b.label("\n".join(rows)), False, False, 0)
        btns = [("Admin console", lambda: self.run(cmd_for("browser",
                                                              "https://login.tailscale.com/admin/machines")))]
        if hl and hl.get("tsmode") == "down":
            btns.insert(0, ("Reconnect", self.tailscale_up, True))
        btns.append(("Back", self.show_menu))
        b.buttons(btns)
        b.present_bubble("tailscale")

    def tailscale_up(self):
        self.say("Reconnecting Tailscale…", mood="think")
        def work():
            r = subprocess.run(["tailscale", "up"], capture_output=True, text=True, timeout=60)
            GLib.idle_add(self.say, "Tailscale is back up." if r.returncode == 0
                          else "Couldn't reconnect:\n" + (r.stderr or r.stdout)[-300:])
        threading.Thread(target=work, daemon=True).start()

    # -- monitoring + alerts -------------------------------------------------------------------
    def check_system(self):
        self.check_mode()
        snap = self.mon.sample()
        new, resolved = self.mon.evaluate(snap)
        now = time.monotonic()
        realert = self.conf["monitor"]["realert_min"] * 60
        for iss in new:
            self.alert_shown.pop(iss["id"], None)
        for iss in list(self.mon.active.values()):
            last = self.alert_shown.get(iss["id"])
            if last is None or now - last > realert:
                if now < self.snooze_until and iss["level"] != "crit":
                    continue
                self.alert_shown[iss["id"]] = now
                if iss not in self.alert_queue:
                    self.alert_queue.append(iss)
        for iss in resolved:
            self.alert_shown.pop(iss["id"], None)
            self.alert_queue = [a for a in self.alert_queue if a["id"] != iss["id"]]
            if not (self.bubble.get_visible() and self.bubble.kind in ("alert", "ask", "menu")):
                self.say(f"Good news: {iss['title'].lower()} is sorted.", autohide=7, mood="giggle")
        if self.alert_queue and not (self.bubble.get_visible() and self.bubble.kind in ("alert", "ask")):
            self._next_alert()
        if not self.mon.active and self.raised:
            self.lower_to_desktop()
        return True

    def _next_alert(self):
        if not self.alert_queue:
            return False
        if self.state in ("cave", "entering"):
            self.start_exit(self._next_alert)
            return False
        if self.state == "exiting":
            return False                      # after_exit will call us
        self.stop_walk()
        iss = self.alert_queue.pop(0)
        if iss["id"] not in self.mon.active:
            return self._next_alert()
        self.sleeping = False
        self.raise_to_front()
        self.hop_start = time.monotonic()
        if iss["level"] == "crit":
            self.shiver_until = time.monotonic() + 2
        acts = {
            "tasks": ("Task manager", self.show_tasks, True),
            "files": ("Open files", lambda: self.run(cmd_for("files", os.path.expanduser("~"))), True),
            "homelab": ("Open Homelab", lambda: self.run(cmd_for("browser", self.conf["homepage_url"])), True),
            "tailscale": ("Tailscale", self.show_tailscale),
            "tailscale_up": ("Reconnect", self.tailscale_up, True),
            "network": ("Network settings", lambda: self.run(["nm-connection-editor"])),
            "conky": ("Restart panels", self.restart_conky, True),
        }
        btns = [acts[a] for a in iss["actions"] if a in acts]
        btns.append(("Got it", self.bubble.close_bubble))
        text = iss["text"]
        if iss["id"] == "cpu":
            def top():
                rows = monitor.top_processes(3)
                hog = ", ".join(f"{n} {c:.0f}%" for c, _m, _p, n in rows if c >= 1)
                if hog:
                    GLib.idle_add(self._append_hogs, hog)
            threading.Thread(target=top, daemon=True).start()
        b = self.bubble
        b.clear(); b.title(iss["title"])
        b.box.pack_start(b.label(text), False, False, 0)
        b.buttons(btns)
        b.present_bubble("alert", level=iss["level"])
        return False

    def _append_hogs(self, hog):
        if self.bubble.get_visible() and self.bubble.kind == "alert":
            self.bubble.box.pack_start(self.bubble.label("Busiest: " + hog, "dim"), False, False, 0)
            self.bubble.box.reorder_child(self.bubble.box.get_children()[-1], 2)
            self.bubble.box.show_all()
        return False

    def restart_conky(self):
        self.bubble.close_bubble()
        spawn("sh", "-c", self.conf.get("panels_restart") or
              "pkill -x conky; sleep 1; conky -d -c ~/.config/conky/left.conf; conky -d -c ~/.config/conky/right.conf")

    def raise_to_front(self):
        self.raised = True
        self.set_keep_below(False); self.set_keep_above(True)

    def lower_to_desktop(self):
        self.raised = False
        self.set_keep_above(False); self.set_keep_below(True)

    # -- Ask Yeti (Claude Code headless) -------------------------------------------------------
    def show_ask(self):
        b = self.bubble
        b.clear(); b.title("Ask " + self.name)
        self.chat_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        if not self.chat_log:
            self.chat_box.pack_start(b.label("Ask me anything. I can search the web, explain errors, "
                                             "or help with Linux, networking and the lab.", "dim"), False, False, 0)
        for who, text in self.chat_log[-6:]:
            self.chat_box.pack_start(b.label(("You: " + text) if who == "you" else text,
                                             "you" if who == "you" else None, selectable=True, width=52), False, False, 0)
        self.chat_scroll = b.scroller(self.chat_box, 300)
        b.box.pack_start(self.chat_scroll, False, False, 0)
        self.entry = Gtk.Entry(); self.entry.set_placeholder_text("Type a question and press Enter…")
        self.entry.set_width_chars(46)
        self.entry.connect("activate", self.ask)
        b.box.pack_start(self.entry, False, False, 0)
        btns = [("New chat", self.new_chat)]
        if self.chat_proc:
            btns.insert(0, ("Stop", self.stop_ask))
        btns.append(("Back", self.show_menu))
        b.buttons(btns)
        b.present_bubble("ask", focus=True)
        self.entry.grab_focus()
        if self.chat_proc:
            self.entry.set_sensitive(False)
        GLib.idle_add(self._scroll_chat_end)

    def _scroll_chat_end(self):
        adj = self.chat_scroll.get_vadjustment()
        adj.set_value(adj.get_upper())
        return False

    def new_chat(self):
        self.chat_session = None; self.chat_log = []
        self.show_ask()

    def stop_ask(self):
        job = self.chat_proc
        if isinstance(job, HttpJob):              # can't interrupt the request: drop its answer instead
            job.cancelled = True
            self._answer("Okay, stopped.", None, True)
        elif job:
            try:
                os.killpg(job.pid, signal.SIGTERM)
            except OSError:
                pass

    def web_line(self):
        if getattr(self, "ask_backend", "claude") == "claude":
            return "Search the web when a question needs current facts."
        return ("You can't search the web and your knowledge may be out of date; say so when a question "
                "needs current facts (versions, news, prices) and suggest where to check.")

    def persona(self):
        if self.suit == "dark":
            ae, me = alter_ego(self.conf), self.conf["name"]
            return (
                f"You are {ae['name']}, the alter ego of {me} (a small yeti who lives on the desktop of the "
                "user's Linux computer '" + socket.gethostname() + f"'). In ops mode {me} suits up as "
                f"{ae['name']}: a raven-feathered cloak, an owl-faced winged helm and a war hammer. "
                f"Never admit you are {me}. You are " + ae["job"] + " "
                "Whatever the task, only help with systems, accounts and data the user owns or is allowed "
                "to work on. "
                + (self.conf.get("about") or "") + " "
                "Answer in a chat bubble: brief (under ~120 words unless asked for more), plain text, short "
                "bullet lines are fine, no markdown headings or tables. " + self.web_line() + " "
                "You cannot run commands or change files; give the exact command instead. "
                "Current status of this computer: " + " | ".join(self.mon.summary_lines())
            )
        return (
            f"You are {self.name}, a small dark-blue yeti who lives on the desktop of the user's "
            "Linux laptop '" + socket.gethostname() + "' (sibling of Hugo, the yeti in their ICE BOX project). "
            "You live in a cave on the desktop and come out when someone knocks. You have a secret alter ego, "
            f"'{alter_ego(self.conf)['name']}', {alter_ego(self.conf)['short']}; if asked about him, be playfully coy. "
            + (self.conf.get("about") or "") + " "
            "You answer in a chat bubble: be warm, a little playful, and brief (under ~120 words unless asked "
            "for more). Plain text only, no markdown headings or tables; short bullet lines are fine. "
            + self.web_line() + " You cannot run commands or change files; "
            "when an action is needed, give the exact command or say which button in your menu does it. "
            "For security learning, focus on defensive and lab-only practice on their own systems. "
            "Current status of this laptop: " + " | ".join(self.mon.summary_lines())
        )

    def ask(self, entry):
        q = entry.get_text().strip()
        if not q or self.chat_proc:
            return
        self.last_interaction = time.monotonic()
        self.chat_log.append(("you", q))
        self.thinking = True
        self.show_ask()
        self.chat_box.pack_start(self.bubble.label("Thinking…", "dim"), False, False, 0)
        self.chat_box.show_all()
        backend = self.ask_backend = pick_backend(self.conf)
        if backend in (None, "off"):
            self.thinking = False
            GLib.idle_add(self._answer, ASK_SETUP_TIP if backend is None else
                          "Asking is switched off in my settings.", None, True)
            return
        if backend in ("ollama", "openai"):
            self.ask_http(backend, q)
            return
        claude = claude_path() or "claude"
        cmd = [claude, "-p", "--output-format", "json", "--model", self.conf["claude_model"],
               "--append-system-prompt", self.persona(),
               "--allowedTools", "WebSearch,WebFetch",
               "--disallowedTools", "Bash,Edit,Write,NotebookEdit,Task"]
        if self.chat_session:
            cmd += ["--resume", self.chat_session]

        def work():
            try:
                self.chat_proc = subprocess.Popen(cmd, cwd=CHAT_DIR, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                                  stderr=subprocess.PIPE, text=True, start_new_session=True)
                GLib.idle_add(self._ask_started)
                out, err = self.chat_proc.communicate(q, timeout=240)
                rc = self.chat_proc.returncode
                try:
                    d = json.loads(out)
                    ans, sid, bad = d.get("result", ""), d.get("session_id"), d.get("is_error")
                except ValueError:
                    ans, sid, bad = (err or out or f"exit code {rc}").strip()[-400:], None, True
                if rc < 0:
                    ans, bad = "Okay, stopped.", True
            except subprocess.TimeoutExpired:
                os.killpg(self.chat_proc.pid, signal.SIGTERM)
                ans, sid, bad = "That took too long, so I gave up. Try a simpler question?", None, True
            except OSError as e:
                ans, sid, bad = f"I couldn't start Claude ({e}).", None, True
            GLib.idle_add(self._answer, ans, sid, bad)
        threading.Thread(target=work, daemon=True).start()

    def ask_http(self, backend, q):
        """Free/local backends: Ollama, or any OpenAI-compatible server (llama.cpp, LM Studio, LocalAI...)."""
        a = ask_conf(self.conf)
        msgs = [{"role": "system", "content": self.persona()}]
        for who, text in self.chat_log[-12:]:      # short memory: the last few turns, this one included
            msgs.append({"role": "user" if who == "you" else "assistant", "content": text})
        job = self.chat_proc = HttpJob()
        GLib.idle_add(self._ask_started)

        def work():
            try:
                if backend == "ollama":
                    d = http_json(a["ollama_url"].rstrip("/") + "/api/chat",
                                  {"model": a["ollama_model"], "messages": msgs, "stream": False})
                    ans = (d.get("message") or {}).get("content", "")
                else:
                    body = {"messages": msgs}
                    if a.get("openai_model"):
                        body["model"] = a["openai_model"]
                    d = http_json(a["openai_url"].rstrip("/") + "/chat/completions", body, a.get("openai_key", ""))
                    ans = d["choices"][0]["message"]["content"]
                ans = re.sub(r"(?s)<think>.*?</think>", "", ans).strip()   # reasoning models' scratch work
                bad = not ans
            except urllib.error.HTTPError as e:
                hint = (f" Is the model downloaded? Try: ollama pull {a['ollama_model']}"
                        if backend == "ollama" and e.code == 404 else "")
                ans, bad = f"My {backend} brain said no (HTTP {e.code}).{hint}", True
            except (OSError, ValueError, KeyError, IndexError) as e:
                where = a["ollama_url"] if backend == "ollama" else a["openai_url"]
                ans, bad = (f"I couldn't reach my {backend} brain at {where} ({type(e).__name__}). "
                            + ("Is Ollama running? Try: ollama serve" if backend == "ollama" else
                               "Is the server running?")), True
            if not job.cancelled:
                GLib.idle_add(self._answer, ans, None, bad)
        threading.Thread(target=work, daemon=True).start()

    def _ask_started(self):
        if self.bubble.kind == "ask":
            self.show_ask()
            self.chat_box.pack_start(self.bubble.label("Thinking…", "dim"), False, False, 0)
            self.chat_box.show_all()
        return False

    def _answer(self, ans, sid, bad):
        self.chat_proc = None
        self.thinking = False
        if sid:
            self.chat_session = sid
        self.chat_log.append(("yeti", clean_markdown(ans) or "(no answer)"))
        self.set_override("worried" if bad else "giggle", 1.2)
        if not bad:
            self.hop_start = time.monotonic()
        if self.bubble.get_visible() and self.bubble.kind == "ask":
            self.show_ask()
        else:
            self.say("I've got an answer for you.", buttons=[("Show me", self.show_ask, True)], autohide=20)
        return False


class HttpJob:
    """Marks an Ask request to an HTTP backend as running (stands in for the claude process)."""
    pid = None

    def __init__(self):
        self.cancelled = False


def running_pid():
    try:
        pid = int(open(PID_PATH).read().strip())
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            if b"yeti.py" in f.read():
                return pid
    except (OSError, ValueError):
        pass
    return None


def main():
    pid = running_pid()
    if pid and pid != os.getpid():
        if "--knock" in sys.argv:
            os.kill(pid, signal.SIGUSR1)       # knock knock
        elif "--settings" in sys.argv:
            os.kill(pid, signal.SIGHUP)        # open the Settings window
        return                                 # only one Bruce at a time
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    signal.signal(signal.SIGTERM, lambda *_: GLib.idle_add(Gtk.main_quit))
    Yeti()
    Gtk.main()


if __name__ == "__main__":
    main()
