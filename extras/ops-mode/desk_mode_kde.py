#!/usr/bin/env python3
"""desk-mode backend for KDE Plasma (5 and 6): switch the desktop's look into ops mode and back.

    desk_mode_kde.py prepare   create the ops Konsole profile (run at install: Konsole only knows
                               profiles that existed when it started)
    desk_mode_kde.py save      remember the everyday look (done automatically before "ops")
    desk_mode_kde.py ops       apply the ops look
    desk_mode_kde.py normal    restore the everyday look

Called by `desk-mode`, which passes the settings from ~/.config/desk-mode/ops.conf as environment:
  ACCENT            ops colour, e.g. "#d13c44" (Plasma accent, Konsole, cursor)
  WALLPAPER         ops wallpaper: an image, or a video if you use the Smart Video Wallpaper
                    (Reborn) plugin; missing file = keep your wallpaper
  KDE_COLOR_SCHEME  Plasma colour scheme for ops mode, e.g. BreezeDark (empty = keep yours)
  KDE_ICON_THEME    icon theme for ops mode (empty = keep yours)
  KDE_KONSOLE       1 = recolour Konsole, including tabs that are already open (default 1)

Everything it changes is saved first in ~/.config/desk-mode/kde-normal.json and put back exactly.
"""
import configparser, json, os, re, shutil, subprocess, sys

CONF_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "desk-mode")
DATA = os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share"))
STATE = os.path.join(CONF_DIR, "kde-normal.json")
KONSOLE_DIR = os.path.join(DATA, "konsole")
OPS_NAME = "DeskModeOps"
VIDEO_EXT = (".mp4", ".webm", ".mkv", ".mov", ".avi", ".m4v")
VIDEO_PLUGIN = "luisbocanegra.smart.video.wallpaper.reborn"


def which(*names):
    for n in names:
        p = shutil.which(n) or (n if os.path.isfile(n) and os.access(n, os.X_OK) else None)
        if p:
            return p
    return None


QDBUS = which("qdbus6", "qdbus-qt6", "qdbus", "qdbus-qt5")
KREAD = which("kreadconfig6", "kreadconfig5")
KWRITE = which("kwriteconfig6", "kwriteconfig5")


def run(*cmd, check=False):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        if check:
            raise
        return 1, str(e)
    return r.returncode, (r.stdout or "").strip()


def kread(f, group, key):
    return run(KREAD, "--file", f, "--group", group, "--key", key)[1] if KREAD else ""


def kwrite(f, group, key, value=None):
    if not KWRITE:
        return
    if value is None or value == "":
        run(KWRITE, "--file", f, "--group", group, "--key", key, "--delete")
    else:
        run(KWRITE, "--file", f, "--group", group, "--key", key, value)


def plasma_js(js):
    if not QDBUS:
        return ""
    return run(QDBUS, "org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell.evaluateScript", js)[1]


def hex_rgb(s, default=(209, 60, 68)):
    s = (s or "").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    try:
        return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return default


def rgb_hex(c):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(x))) for x in c)


# ---------------------------------------------------------------------------------- reading state
def current_scheme():
    return kread("kdeglobals", "General", "ColorScheme")


def wallpapers():
    out = plasma_js("""var o=[];desktops().forEach(function(d){var p=d.wallpaperPlugin;
      d.currentConfigGroup=["Wallpaper",p,"General"];
      o.push({id:d.id,plugin:p,image:String(d.readConfig("Image","")),videos:String(d.readConfig("VideoUrls",""))});});
      print(JSON.stringify(o));""")
    try:
        return json.loads(out)
    except ValueError:
        return []


def konsole_sessions():
    """[(service, path, profile)] for every open Konsole tab."""
    if not QDBUS:
        return []
    found = []
    for svc in run(QDBUS)[1].split():
        if not re.match(r"org\.kde\.konsole-\d+$", svc) and svc != "org.kde.konsole":
            continue
        for path in run(QDBUS, svc)[1].split():
            if re.fullmatch(r"/Sessions/\d+", path):
                found.append((svc, path, run(QDBUS, svc, path, "org.kde.konsole.Session.profile")[1]))
    return found


def save():
    state = {
        "scheme": current_scheme(),
        "accent": kread("kdeglobals", "General", "AccentColor"),
        "icons": kread("kdeglobals", "Icons", "Theme"),
        "wallpapers": wallpapers(),
        "konsole_default": kread("konsolerc", "Desktop Entry", "DefaultProfile"),
        "konsole_sessions": [list(s) for s in konsole_sessions() if s[2] != OPS_NAME],
    }
    os.makedirs(CONF_DIR, exist_ok=True)
    with open(STATE, "w") as f:
        json.dump(state, f, indent=1)
    return state


# ---------------------------------------------------------------------------------- applying
def set_scheme(name, accent=None):
    """accent: "#rrggbb" to set, "" to clear (back to the scheme's own), None to leave alone."""
    tool = which("plasma-apply-colorscheme")
    if not tool:
        return
    if accent == "":
        kwrite("kdeglobals", "General", "AccentColor", None)
        if name and name == current_scheme():         # the tool skips a scheme that's already set:
            other = "BreezeLight" if name != "BreezeLight" else "BreezeDark"   # bounce to re-apply it
            run(tool, other)
    if name and name != current_scheme():
        run(tool, name)
    if accent:
        run(tool, "--accent-color", accent)       # re-tints the scheme's highlight colours
        kwrite("kdeglobals", "General", "AccentColor", "%d,%d,%d" % hex_rgb(accent))  # and System Settings


def set_icons(theme):
    tool = which("/usr/lib/plasma-changeicons", "/usr/libexec/plasma-changeicons",
                 "/usr/lib/x86_64-linux-gnu/libexec/plasma-changeicons",
                 "/usr/lib/aarch64-linux-gnu/libexec/plasma-changeicons")
    if theme and tool and theme != kread("kdeglobals", "Icons", "Theme"):
        run(tool, theme)


def set_wallpaper(desktop_id, plugin, image=None, videos=None):
    js = ["desktops().forEach(function(d){if(d.id!=%d)return;" % int(desktop_id),
          "if(d.wallpaperPlugin!=%s)d.wallpaperPlugin=%s;" % (json.dumps(plugin), json.dumps(plugin)),
          "d.currentConfigGroup=['Wallpaper',%s,'General'];" % json.dumps(plugin)]
    if image is not None:
        js.append("d.writeConfig('Image',%s);" % json.dumps(image))
    if videos is not None:
        js.append("d.writeConfig('VideoUrls',%s);" % json.dumps(videos))
    js.append("});")
    plasma_js("".join(js))


def ops_wallpaper(path):
    if not path or not os.path.isfile(path):
        return
    url = "file://" + os.path.abspath(path)
    for d in wallpapers():
        if path.lower().endswith(VIDEO_EXT):
            if d["plugin"] == VIDEO_PLUGIN:
                set_wallpaper(d["id"], VIDEO_PLUGIN,
                              videos=json.dumps([{"filename": url, "enabled": True, "loop": True}]))
            else:
                print("desk-mode: a video wallpaper needs the Smart Video Wallpaper Reborn plugin; "
                      "keeping yours", file=sys.stderr)
        else:
            set_wallpaper(d["id"], "org.kde.image", image=url)


# ---------------------------------------------------------------------------------- Konsole
def ini(path):
    c = configparser.ConfigParser(interpolation=None, strict=False)
    c.optionxform = str
    if path and os.path.exists(path):
        c.read(path, encoding="utf-8")
    return c


def konsole_scheme(accent):
    """A dark Konsole colour scheme built around the ops colour; red, green and amber stay
    readable for errors, success and warnings."""
    a = hex_rgb(accent)
    mix = lambda c, t, k: tuple(c[i] * (1 - k) + t[i] * k for i in range(3))
    tint = lambda base, k: tuple(base + a[i] * k for i in range(3))
    w = (255, 255, 255)
    normal = [tint(14, 0.08), (214, 72, 78), (96, 198, 112), (222, 172, 72),
              mix(a, (0, 0, 0), 0.2), (172, 112, 164), mix(a, w, 0.2), mix(a, w, 0.8)]
    bright = [tint(60, 0.12), (236, 104, 108), (132, 224, 142), (242, 202, 104),
              a, (204, 142, 194), mix(a, w, 0.45), w]
    c = ini(None)
    c["General"] = {"Description": "desk-mode ops", "Opacity": "1", "Wallpaper": ""}
    for name, col in (("Background", tint(6, 0.035)), ("Foreground", mix(a, w, 0.8))):
        c[name] = {"Color": "%d,%d,%d" % tuple(round(x) for x in col)}
        c[name + "Intense"] = {"Color": "%d,%d,%d" % tuple(round(x) for x in (mix(col, w, 0.25) if name == "Foreground" else tint(10, 0.06)))}
        c[name + "Faint"] = {"Color": "%d,%d,%d" % tuple(round(x * 0.7) for x in col)}
    for i in range(8):
        c["Color%d" % i] = {"Color": "%d,%d,%d" % tuple(round(x) for x in normal[i])}
        c["Color%dIntense" % i] = {"Color": "%d,%d,%d" % tuple(round(x) for x in bright[i])}
        c["Color%dFaint" % i] = {"Color": "%d,%d,%d" % tuple(round(x * 0.66) for x in normal[i])}
    return c


def konsole_files(accent, default_profile):
    os.makedirs(KONSOLE_DIR, exist_ok=True)
    with open(os.path.join(KONSOLE_DIR, OPS_NAME + ".colorscheme"), "w") as f:
        konsole_scheme(accent).write(f, space_around_delimiters=False)
    # the ops profile is a copy of your default profile (font, scrollback…) with the ops colours
    src = os.path.join(KONSOLE_DIR, default_profile) if default_profile else None
    p = ini(src if src and os.path.exists(src) else None)
    for sec in ("Appearance", "General", "Cursor Options"):
        if not p.has_section(sec):
            p.add_section(sec)
    p["Appearance"]["ColorScheme"] = OPS_NAME
    p["General"]["Name"] = OPS_NAME
    p["General"].setdefault("Parent", "FALLBACK/")
    p["Cursor Options"]["UseCustomCursorColor"] = "true"
    p["Cursor Options"]["CustomCursorColor"] = "%d,%d,%d" % hex_rgb(accent)
    with open(os.path.join(KONSOLE_DIR, OPS_NAME + ".profile"), "w") as f:
        p.write(f, space_around_delimiters=False)


def konsole_ops(accent, default_profile):
    konsole_files(accent, default_profile)
    kwrite("konsolerc", "Desktop Entry", "DefaultProfile", OPS_NAME + ".profile")
    for svc, path, _ in konsole_sessions():
        run(QDBUS, svc, path, "org.kde.konsole.Session.setProfile", OPS_NAME)


def konsole_normal(state):
    kwrite("konsolerc", "Desktop Entry", "DefaultProfile", state.get("konsole_default") or None)
    before = {(s, p): prof for s, p, prof in state.get("konsole_sessions", [])}
    fallback = (state.get("konsole_default") or "").removesuffix(".profile")
    for svc, path, prof in konsole_sessions():
        if prof == OPS_NAME:                   # tabs opened during ops mode get your default back
            run(QDBUS, svc, path, "org.kde.konsole.Session.setProfile", before.get((svc, path)) or fallback)


# ---------------------------------------------------------------------------------- modes
def ops():
    state = save() if not os.path.exists(STATE) else json.load(open(STATE))
    accent = os.environ.get("ACCENT") or "#d13c44"
    set_scheme(os.environ.get("KDE_COLOR_SCHEME", "").strip(), accent)
    set_icons(os.environ.get("KDE_ICON_THEME", "").strip())
    ops_wallpaper(os.path.expanduser(os.environ.get("WALLPAPER", "").strip()))
    if os.environ.get("KDE_KONSOLE", "1") != "0":
        konsole_ops(accent, state.get("konsole_default"))


def normal():
    if not os.path.exists(STATE):
        return
    state = json.load(open(STATE))
    acc = state.get("accent") or ""
    if acc and "," in acc:                     # kdeglobals stores "r,g,b"
        acc = rgb_hex(tuple(int(x) for x in acc.split(",")[:3]))
    set_scheme(state.get("scheme"), acc)
    set_icons(state.get("icons"))
    for d in state.get("wallpapers", []):
        set_wallpaper(d["id"], d["plugin"],
                      image=d.get("image") if d["plugin"] == "org.kde.image" else None,
                      videos=d.get("videos") if d["plugin"] == VIDEO_PLUGIN else None)
    konsole_normal(state)
    os.remove(STATE)                           # the next "ops" saves a fresh copy of your look


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if not QDBUS:
        print("desk-mode: qdbus (qt6 or qt5 tools) is needed for KDE", file=sys.stderr)
    prepare = lambda: konsole_files(os.environ.get("ACCENT") or "#d13c44",
                                    kread("konsolerc", "Desktop Entry", "DefaultProfile"))
    {"prepare": prepare, "save": save, "ops": ops, "normal": normal}.get(cmd, lambda: sys.exit(__doc__))()
