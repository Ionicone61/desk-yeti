"""Small dark task manager: live process list with End task / Force kill."""
import subprocess, sys
import os, pwd, signal, time
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib, Pango

CLK = os.sysconf("SC_CLK_TCK")
PAGE = os.sysconf("SC_PAGE_SIZE")
NCPU = os.cpu_count() or 1
ME = os.getuid()


def _scan():
    out = {}
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            with open(f"/proc/{pid}/stat") as f:
                s = f.read()
            uid = os.stat(f"/proc/{pid}").st_uid
        except OSError:
            continue
        r = s.rfind(")")
        name = s[s.find("(") + 1:r]
        f = s[r + 2:].split()
        out[int(pid)] = (name, f[0], int(f[11]) + int(f[12]), int(f[21]) * PAGE, uid)
    return out


def _user(uid, cache={}):
    if uid not in cache:
        try:
            cache[uid] = pwd.getpwuid(uid).pw_name
        except KeyError:
            cache[uid] = str(uid)
    return cache[uid]


class TaskManager(Gtk.Window):
    COLS = ("PID", "Process", "User", "CPU %", "Memory", "State")

    def __init__(self, on_close=None):
        super().__init__(title="Yeti · Task manager")
        self.get_style_context().add_class("yeti-tasks")
        self.set_default_size(560, 460)
        self.set_icon_name("utilities-system-monitor")
        self.on_close = on_close
        self.prev, self.prev_t = _scan(), time.monotonic()
        # pid, name, user, cpu (float), mem bytes (float), state, mem label, is_mine
        self.store = Gtk.ListStore(int, str, str, float, float, str, str, bool)
        self.filter = self.store.filter_new()
        self.filter.set_visible_func(lambda m, it, _d: self.all_btn.get_active() or m[it][7])
        sorted_ = Gtk.TreeModelSort(model=self.filter)
        sorted_.set_sort_column_id(3, Gtk.SortType.DESCENDING)
        self.view = Gtk.TreeView(model=sorted_)
        for i, (title, col) in enumerate(zip(self.COLS, (0, 1, 2, 3, 6, 5))):
            cell = Gtk.CellRendererText()
            if i == 1:
                cell.set_property("ellipsize", Pango.EllipsizeMode.END)
            if i in (0, 3, 4):
                cell.set_property("xalign", 1.0)
            c = Gtk.TreeViewColumn(title, cell, text=col)
            if i == 3:
                c.set_cell_data_func(cell, lambda col, cell, m, it, _d: cell.set_property("text", f"{m[it][3]:.1f}"))
            c.set_sort_column_id(4 if i == 4 else col)
            c.set_resizable(True)
            c.set_expand(i == 1)
            self.view.append_column(c)
        sw = Gtk.ScrolledWindow(); sw.add(self.view)

        self.all_btn = Gtk.CheckButton(label="Show all users' processes")
        self.all_btn.connect("toggled", lambda *_: self.filter.refilter())
        end = Gtk.Button(label="End task"); end.connect("clicked", self.kill, signal.SIGTERM)
        force = Gtk.Button(label="Force kill"); force.connect("clicked", self.kill, signal.SIGKILL)
        force.get_style_context().add_class("danger")
        full = Gtk.Button(label="Full task manager")
        full.connect("clicked", lambda *_: subprocess.Popen(getattr(sys.modules["__main__"], "cmd_for", lambda k: None)("taskmanager")
                                                            or ["xfce4-taskmanager"], start_new_session=True))
        self.status = Gtk.Label(xalign=0); self.status.get_style_context().add_class("dim")
        bar = Gtk.Box(spacing=8)
        bar.pack_start(self.all_btn, False, False, 0)
        bar.pack_end(force, False, False, 0); bar.pack_end(end, False, False, 0); bar.pack_end(full, False, False, 0)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=10)
        box.pack_start(sw, True, True, 0); box.pack_start(bar, False, False, 0); box.pack_start(self.status, False, False, 0)
        self.add(box)
        self.refresh()
        self.timer = GLib.timeout_add_seconds(2, self.refresh)
        self.connect("destroy", self._destroyed)
        self.show_all()

    def _destroyed(self, *_):
        GLib.source_remove(self.timer)
        if self.on_close:
            self.on_close()

    def refresh(self):
        now, t = _scan(), time.monotonic()
        dt = max(1e-3, t - self.prev_t)
        rows = {}
        for pid, (name, state, ticks, rss, uid) in now.items():
            p = self.prev.get(pid)
            cpu = (ticks - p[2]) / CLK / dt * 100 / NCPU if p else 0.0
            rows[pid] = (pid, name, _user(uid), cpu, float(rss), state,
                         f"{rss / 2 ** 20:.0f} MiB", uid == ME)
        self.prev, self.prev_t = now, t
        it = self.store.get_iter_first()
        while it:
            pid = self.store[it][0]
            nxt = self.store.iter_next(it)
            if pid in rows:
                self.store[it] = list(rows.pop(pid))
            else:
                self.store.remove(it)
            it = nxt
        for r in rows.values():
            self.store.append(list(r))
        tot = sum(r[3] for r in self.store)
        self.status.set_text(f"{len(now)} processes · {tot:.0f}% CPU in use")
        return True

    def kill(self, _btn, sig):
        m, it = self.view.get_selection().get_selected()
        if not it:
            self.status.set_text("Pick a process first.")
            return
        pid, name, user = m[it][0], m[it][1], m[it][2]
        how = "end" if sig == signal.SIGTERM else "force kill"
        dlg = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                                buttons=Gtk.ButtonsType.OK_CANCEL,
                                text=f"{how.capitalize()} {name} (PID {pid})?")
        if sig == signal.SIGKILL:
            dlg.format_secondary_text("Force kill doesn't let it save anything. Try End task first.")
        ok = dlg.run() == Gtk.ResponseType.OK
        dlg.destroy()
        if not ok:
            return
        try:
            os.kill(pid, sig)
            self.status.set_text(f"Sent {how} to {name} ({pid}).")
        except PermissionError:
            self.status.set_text(f"{name} belongs to {user}: needs sudo (try: sudo kill {pid}).")
        except ProcessLookupError:
            self.status.set_text(f"{name} already exited.")
