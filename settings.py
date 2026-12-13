"""Bruce's Settings window: everything in config.json, without editing JSON.

Opened from Bruce's right-click menu (Settings…) or with `yeti.py --settings`. Changes are saved to
~/.config/desk-yeti/config.json and applied straight away (size changes apply after a restart).
"""
import json, os, shutil, threading, urllib.error

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

ROLE_INFO = [
    ("learn", "Linux coach", "Patient teacher: explains commands, suggests small hands-on exercises."),
    ("security", "Security watchdog", "Defensive security study partner: hardening, logs, CTFs, your own lab."),
    ("devops", "Dev ops partner", "Ansible/OpenTofu, containers, Kubernetes, CI/CD, incidents."),
    ("sysadmin", "Night-shift sysadmin", "System health, services, logs, backups, troubleshooting."),
    ("research", "Research partner", "Open-source research on public information, with privacy limits."),
    ("focus", "Focus guardian", "Deep-work sessions: short answers, next steps, timeboxing."),
    ("custom", "Your own…", "Describe him yourself in the box below."),
]
ASK_INFO = [
    ("auto", "Automatic", "Claude Code if it's installed, otherwise a local Ollama if it's running."),
    ("ollama", "Ollama (free, runs on this computer)",
     "Free and private: nothing leaves your computer. Install from ollama.com, then download a model."),
    ("openai", "Other local AI server (free)",
     "llama.cpp, LM Studio, LocalAI, Jan… anything that speaks the OpenAI chat API."),
    ("claude", "Claude Code (needs a paid Claude plan)", "Best answers and web search. Install from claude.com/claude-code."),
    ("off", "Off", "No Ask button answers; Bruce still keeps watch."),
]
MODEL_TIPS = ("Small models for older computers: llama3.2:1b, qwen2.5:1.5b · "
              "Good all-rounders (8 GB+ RAM): llama3.2:3b, qwen2.5:7b, gemma3:4b")
OPS_LOOKS = [
    ("", "Keep my desk-mode look"),
    ("learning", "Learning: study-lamp amber"),
    ("opsec", "Opsec: night-watch red"),
    ("devops-hud", "Dev ops HUD: green"),
]


def _hex(rgba):
    return "#%02x%02x%02x" % (round(rgba.red * 255), round(rgba.green * 255), round(rgba.blue * 255))


class Settings(Gtk.Window):
    def __init__(self, app, yeti_mod):
        super().__init__(title=f"{app.conf['name']}'s settings")
        self.app, self.y = app, yeti_mod
        self.conf = json.loads(json.dumps(app.conf))
        self.set_default_size(600, 620)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_name("dark-night-ops")
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=12)
        self.add(outer)
        nb = Gtk.Notebook()
        outer.pack_start(nb, True, True, 0)
        nb.append_page(self.page_bruce(), Gtk.Label(label="Bruce"))
        nb.append_page(self.page_ask(), Gtk.Label(label="Ask"))
        nb.append_page(self.page_ops(), Gtk.Label(label="Ops mode"))
        nb.append_page(self.page_help(), Gtk.Label(label="Help"))
        btns = Gtk.Box(spacing=8)
        self.status = Gtk.Label(xalign=0); self.status.get_style_context().add_class("dim-label")
        btns.pack_start(self.status, True, True, 0)
        for label, cb in (("Cancel", lambda *_: self.destroy()), ("Save", self.save)):
            b = Gtk.Button(label=label); b.connect("clicked", cb); btns.pack_end(b, False, False, 0)
            if label == "Save":
                b.get_style_context().add_class("suggested-action")
        outer.pack_end(btns, False, False, 0)
        self.show_all()
        self.sync_ask(); self.sync_role()

    # -- helpers -----------------------------------------------------------------------------
    def grid(self):
        g = Gtk.Grid(column_spacing=12, row_spacing=8, margin=14)
        g.row = 0
        return g

    def row(self, g, label, widget, hint=None):
        lab = Gtk.Label(label=label, xalign=1)
        g.attach(lab, 0, g.row, 1, 1)
        widget.set_hexpand(True)
        g.attach(widget, 1, g.row, 1, 1)
        g.row += 1
        if hint:
            h = Gtk.Label(label=hint, xalign=0, wrap=True, max_width_chars=60)
            h.get_style_context().add_class("dim-label")
            g.attach(h, 1, g.row, 1, 1)
            g.row += 1
        return widget

    def entry(self, text):
        e = Gtk.Entry(); e.set_text(text or "")
        return e

    def combo(self, items, active):
        c = Gtk.ComboBoxText()
        for key, label, *_ in items:
            c.append(key, label)
        if not c.set_active_id(active or items[0][0]):
            c.set_active(0)
        return c

    def scroll(self, child):
        sw = Gtk.ScrolledWindow(); sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.add(child)
        return sw

    # -- pages -------------------------------------------------------------------------------
    def page_bruce(self):
        g, c = self.grid(), self.conf
        self.w_name = self.row(g, "Name", self.entry(c["name"]), "What your yeti is called.")
        self.w_roam = Gtk.Switch(active=bool(c["roam"]), halign=Gtk.Align.START)
        self.row(g, "Wander around", self.w_roam)
        self.w_cave = Gtk.SpinButton.new_with_range(1, 240, 1); self.w_cave.set_value(c["cave_after_min"])
        self.row(g, "Cave after (min)", self.w_cave, "He goes into his cave after this long without being used.")
        self.w_speed = Gtk.SpinButton.new_with_range(0.3, 3, 0.1)
        self.w_speed.set_value(self.y.walk_multiplier(c["walk_speed"]))
        self.row(g, "Walk speed (×)", self.w_speed, "1.0 is his normal pace. He always hurries when the desktop mode changes.")
        self.w_scale = Gtk.SpinButton.new_with_range(0.5, 2.5, 0.1); self.w_scale.set_value(c["scale"])
        self.row(g, "Size", self.w_scale, "Applies after restarting him.")
        self.w_home = self.row(g, "Homelab page", self.entry(c.get("homepage_url", "")),
                               "Optional: a dashboard URL for his Homelab button (e.g. Homepage).")
        self.w_about = self.row(g, "About you", self.entry(c.get("about", "")),
                                "Optional: a line he knows about you, e.g. \"I'm new to Linux.\"")
        return self.scroll(g)

    def page_ask(self):
        g, a = self.grid(), self.y.ask_conf(self.conf)
        self.w_backend = self.row(g, "Answers come from", self.combo(ASK_INFO, a["backend"]))
        self.w_backend_hint = Gtk.Label(xalign=0, wrap=True, max_width_chars=60)
        self.w_backend_hint.get_style_context().add_class("dim-label")
        g.attach(self.w_backend_hint, 1, g.row, 1, 1); g.row += 1
        self.w_backend.connect("changed", lambda *_: self.sync_ask())
        self.ask_rows = {}
        self.w_ollama_url = self.row(g, "Ollama address", self.entry(a["ollama_url"]))
        self.w_ollama_model = self.row(g, "Ollama model", self.entry(a["ollama_model"]), MODEL_TIPS)
        self.w_openai_url = self.row(g, "Server address", self.entry(a["openai_url"]),
                                     "Ends in /v1. LM Studio: http://127.0.0.1:1234/v1 · llama.cpp: http://127.0.0.1:8080/v1")
        self.w_openai_model = self.row(g, "Model", self.entry(a.get("openai_model", "")), "Empty = the server's default.")
        self.w_openai_key = self.row(g, "API key", self.entry(a.get("openai_key", "")), "Local servers usually need none.")
        self.w_openai_key.set_visibility(False)
        self.w_claude_model = self.row(g, "Claude model", self.entry(self.conf.get("claude_model", "sonnet")),
                                       "sonnet, opus or haiku.")
        self.ask_rows = {"ollama": [self.w_ollama_url, self.w_ollama_model],
                         "openai": [self.w_openai_url, self.w_openai_model, self.w_openai_key],
                         "claude": [self.w_claude_model]}
        tb = Gtk.Box(spacing=8)
        test = Gtk.Button(label="Test"); test.connect("clicked", self.test_ask)
        self.w_test = Gtk.Label(xalign=0, wrap=True, max_width_chars=50, selectable=True)
        tb.pack_start(test, False, False, 0); tb.pack_start(self.w_test, True, True, 0)
        self.row(g, "", tb)
        return self.scroll(g)

    def page_ops(self):
        g, c = self.grid(), self.conf
        ae = dict(self.y.DEFAULTS["alter_ego"]); ae.update(c.get("alter_ego") or {})
        intro = Gtk.Label(xalign=0, wrap=True, max_width_chars=70,
                          label="In ops mode your yeti suits up as his alter ego. Choose what he's for: by "
                                "default he's a Linux coach for study sessions. Every role only helps with "
                                "systems and accounts you own or may work on.")
        g.attach(intro, 0, g.row, 2, 1); g.row += 1
        self.w_ae_name = self.row(g, "Alter ego name", self.entry(ae["name"]))
        self.w_role = self.row(g, "His job", self.combo(ROLE_INFO, ae["role"]))
        self.w_role_hint = Gtk.Label(xalign=0, wrap=True, max_width_chars=60)
        self.w_role_hint.get_style_context().add_class("dim-label")
        g.attach(self.w_role_hint, 1, g.row, 1, 1); g.row += 1
        self.w_role.connect("changed", lambda *_: self.sync_role())
        self.w_persona = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR); self.w_persona.set_size_request(-1, 70)
        self.w_persona.get_buffer().set_text(ae.get("persona", ""))
        frame = Gtk.Frame(); frame.add(self.w_persona)
        self.w_persona_label = Gtk.Label(label="In your words", xalign=1)
        g.attach(self.w_persona_label, 0, g.row, 1, 1); g.attach(frame, 1, g.row, 1, 1); g.row += 1
        self.w_greet = self.row(g, "Greeting", self.entry(ae.get("greeting", "")),
                                "What he says when ops mode starts. Empty = his job's own line.")
        # colour
        cb = Gtk.Box(spacing=8)
        self.w_own_colour = Gtk.CheckButton(label="Own colour")
        self.w_colour = Gtk.ColorButton()
        rgba = Gdk.RGBA(); rgba.parse(c.get("ops_accent") or "#d13c44"); self.w_colour.set_rgba(rgba)
        self.w_own_colour.set_active(bool(c.get("ops_accent")))
        self.w_colour.set_sensitive(self.w_own_colour.get_active())
        self.w_own_colour.connect("toggled", lambda b: self.w_colour.set_sensitive(b.get_active()))
        cb.pack_start(self.w_own_colour, False, False, 0); cb.pack_start(self.w_colour, False, False, 0)
        self.row(g, "His colour", cb, "Off = follow the desk-mode ops colour (muted red if there's none).")
        # desktop look presets
        self.has_desk_mode = bool(shutil.which("desk-mode") or os.path.exists(os.path.expanduser("~/.local/bin/desk-mode")))
        self.w_look = self.row(g, "Desktop ops look", self.combo([(k, l) for k, l in OPS_LOOKS], ""),
                               "Copies an example look into ~/.config/desk-mode/ops.conf (yours is backed up "
                               "first). Fine-tune it there; the README explains every setting."
                               if self.has_desk_mode else
                               "Needs desk-mode: run ./install.sh --ops to switch the whole desktop.")
        self.w_look.set_sensitive(self.has_desk_mode)
        return self.scroll(g)

    def page_help(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=16)
        txt = Gtk.Label(xalign=0, wrap=True, max_width_chars=70, use_markup=True, label=(
            "<b>Getting help and sharing ideas</b>\n"
            "• <a href=\"https://github.com/Ionicone61/desk-yeti#readme\">README</a>: install, every setting, troubleshooting\n"
            "• <a href=\"https://github.com/Ionicone61/desk-yeti/discussions\">Discussions</a>: questions, ideas, show your setup\n"
            "• <a href=\"https://github.com/Ionicone61/desk-yeti/issues\">Issues</a>: something broken? Tell us your desktop and version\n\n"
            "<b>Tips</b>\n"
            "• Click him for the menu, double-click to pet him, drag to move him.\n"
            "• Settings are saved in ~/.config/desk-yeti/config.json if you ever want to edit them by hand."))
        box.pack_start(txt, False, False, 0)
        raw = Gtk.Button(label="Open the config file")
        raw.set_halign(Gtk.Align.START)
        raw.connect("clicked", lambda *_: self.app.open_config_file())
        box.pack_start(raw, False, False, 0)
        return box

    # -- behaviour ---------------------------------------------------------------------------
    def sync_ask(self):
        b = self.w_backend.get_active_id()
        self.w_backend_hint.set_text(next(h for k, _, h in ASK_INFO if k == b))
        for key, widgets in self.ask_rows.items():
            show = b == key or (b == "auto" and key in ("ollama", "claude"))
            for w in widgets:
                w.set_sensitive(show)

    def sync_role(self):
        r = self.w_role.get_active_id()
        self.w_role_hint.set_text(next(h for k, _, h in ROLE_INFO if k == r))
        self.w_persona_label.set_text("Describe him" if r == "custom" else "Add your own (optional)")

    def collect(self):
        c = self.conf
        c["name"] = self.w_name.get_text().strip() or "Bruce"
        c["roam"] = self.w_roam.get_active()
        c["cave_after_min"] = int(self.w_cave.get_value())
        c["walk_speed"] = round(self.w_speed.get_value() * self.y.WALK_BASE)       # stored as px/s
        c["scale"] = round(self.w_scale.get_value(), 1)
        c["homepage_url"] = self.w_home.get_text().strip()
        c["about"] = self.w_about.get_text().strip()
        c["claude_model"] = self.w_claude_model.get_text().strip() or "sonnet"
        a = self.y.ask_conf(c)
        a.update(backend=self.w_backend.get_active_id(), ollama_url=self.w_ollama_url.get_text().strip(),
                 ollama_model=self.w_ollama_model.get_text().strip(), openai_url=self.w_openai_url.get_text().strip(),
                 openai_model=self.w_openai_model.get_text().strip(), openai_key=self.w_openai_key.get_text().strip())
        c["ask"] = a
        buf = self.w_persona.get_buffer()
        c["alter_ego"] = {"name": self.w_ae_name.get_text().strip() or "Dark Night",
                          "role": self.w_role.get_active_id(),
                          "persona": buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False).strip(),
                          "greeting": self.w_greet.get_text().strip()}
        c["ops_accent"] = _hex(self.w_colour.get_rgba()) if self.w_own_colour.get_active() else ""
        return c

    def test_ask(self, _btn):
        c = self.collect()
        self.w_test.set_text("Asking…")

        def work():
            backend = self.y.pick_backend(c)
            a = self.y.ask_conf(c)
            try:
                if backend is None:
                    msg = "Nothing set up yet: no Claude Code, and no Ollama running at " + a["ollama_url"] + "."
                elif backend == "off":
                    msg = "Ask is off."
                elif backend == "claude":
                    msg = ("Claude Code found at " + self.y.claude_path() + ". It answers with your Claude account."
                           if self.y.claude_path() else "Claude Code isn't installed (claude.com/claude-code).")
                elif backend == "ollama":
                    tags = self.y.http_json(a["ollama_url"].rstrip("/") + "/api/tags", timeout=5)
                    names = [m.get("name", "") for m in tags.get("models", [])]
                    want = a["ollama_model"]
                    have = any(n == want or n.split(":")[0] == want for n in names)
                    msg = ("Ollama is running and " + want + " is ready." if have else
                           f"Ollama is running, but {want} isn't downloaded yet. In a terminal: ollama pull {want}"
                           + (f"  (you have: {', '.join(names[:5])})" if names else ""))
                else:
                    body = {"messages": [{"role": "user", "content": "Say hi in three words."}], "max_tokens": 20}
                    if a.get("openai_model"):
                        body["model"] = a["openai_model"]
                    d = self.y.http_json(a["openai_url"].rstrip("/") + "/chat/completions", body,
                                         a.get("openai_key", ""), timeout=60)
                    msg = "Server answered: " + d["choices"][0]["message"]["content"].strip()[:80]
            except urllib.error.HTTPError as e:
                msg = f"The server answered with an error (HTTP {e.code})."
            except (OSError, ValueError, KeyError, IndexError) as e:
                msg = f"Couldn't reach it ({type(e).__name__}). Is it running?"
            GLib.idle_add(self.w_test.set_text, msg)
        threading.Thread(target=work, daemon=True).start()

    def apply_look(self, key):
        src = os.path.expanduser(f"~/.local/share/desk-mode/examples/{key}.conf")
        dst = os.path.expanduser("~/.config/desk-mode/ops.conf")
        if not os.path.exists(src):
            return f"Couldn't find the {key} example (reinstall with ./install.sh --ops)."
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.exists(dst):
            shutil.copy2(dst, dst + ".bak")
        shutil.copy(src, dst)
        return f"Ops look set to {key} (your old one is in ops.conf.bak). It applies next time ops mode starts."

    def save(self, _btn):
        c = self.collect()
        look = self.w_look.get_active_id() if self.has_desk_mode else ""
        msg = "Got it, settings saved!" + (" " + self.apply_look(look) if look else "")
        self.y.save_conf(c)
        self.app.reload_conf()
        self.app.say(msg, autohide=8)
        self.destroy()
