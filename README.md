# Bruce, the desk yeti (and Dark Night)

A dark, desktop-dwelling sibling of **Hugo**, the yeti from [ICE BOX](https://github.com/Ionicone61/ice-box). Bruce lives on your Linux desktop, keeps an eye on the machine and your homelab, and only speaks up when something needs you. Think late-90s Office Assistant, minus the interruptions.

He's made for people **learning Linux**, not just experts: everything is set from a **Settings window**, Ask Bruce can run on a **free AI on your own computer**, and his alter ego is a patient **Linux coach** by default.

> **A work in progress, built in the open.** Bruce grows one release at a time, and the [roadmap](#roadmap-ideas-not-promises) is shaped by the people using him. Ideas, questions and screenshots of your setup are very welcome in [Discussions](https://github.com/Ionicone61/desk-yeti/discussions).

Every Bruce has an alter ego. When the desktop switches to **ops mode**, Bruce walks into his cave and **Dark Night** comes out: a raven-feathered watchdog with an owl-faced winged helm and a war hammer, in a muted military red (or any ops colour you pick). **You decide what he's for**: a patient Linux coach for study sessions by default, or a security watchdog, a dev ops partner, a sysadmin, a research partner, a focus guardian, or something you describe yourself.

![Everyday mode with Bruce, ops mode with Dark Night](docs/ops-mode.jpg)

![Bruce's moods](docs/moods.png)
![Dark Night's moods](docs/dark-night-moods.png)

## What he does
- **Lives on the desktop**, above the wallpaper and below your windows. He breathes, blinks, follows your mouse with his eyes and falls asleep when you're away.
- **Roams** a strip of the floor (configurable) doing small random things: a stroll, a look around, a wave, a hop, a stretch.
- **Has a cave.** After 20 minutes without being used he walks to his cave, the door opens, he steps inside, and the door closes and fades away. While he's inside he uses no CPU at all.
- **Knock to wake him**: a taskbar button (or `yeti.py --knock`) brings the door back, and out he comes. Alerts bring him out too.
- **Click him** for a menu: Ask, Terminal, Files, Task manager, System check, Homelab dashboard, Tailscale, Screenshot, Lock screen, Settings.
- **Double-click** to pet him. **Drag** him anywhere. **Right-click** for: go to the cave, suit up / stand down, roaming on/off, snooze alerts, **Settings…**, quit.
- **Settings window**: his name, size, roaming, the Ask source (with a Test button), his alter ego's job, name and colour, and the desktop's ops look. No JSON editing needed (but it's all in `config.json` if you like that).
- **Watches the system**: CPU, RAM, temperature, battery, disk and network. A problem has to last before he says anything.
- **Watches the homelab** (optional): Proxmox guests, Homepage services and Tailscale, using the file written by `extras/homelab_fetch.py`.
- **Alerts**: he hops in front of your windows, glows amber or red, and offers the right fix button. He tells you when it's sorted, too.
- **Task manager**: a small dark process list with End task and Force kill (with confirmation).
- **Ask Bruce / Ask Dark Night**: type into the chat bubble. **You pick where answers come from**: a free AI that runs on your own computer ([Ollama](https://ollama.com) or any OpenAI-compatible local server), or [Claude Code](https://claude.com/claude-code) if you have a Claude plan. See [Ask Bruce: pick his brain](#ask-bruce-pick-his-brain). Dark Night answers in the role you gave him.
- **Lightweight**: about 5% of one core on a Celeron while he's out (6 fps while he stands, 15 while he moves), 0% in the cave.
- **No voice**, in or out, on purpose.

![Bruce going into his cave](docs/cave.jpg)

![An alert](docs/alert.jpg) ![Ask Bruce (example conversation)](docs/ask.jpg) ![Dark Night on watch](docs/dark-night.jpg)

## Requirements
- Linux with a compositing desktop. Tested on Linux Mint 22 XFCE (x86_64), with drawing and monitoring also tested on a Raspberry Pi 4 running Raspberry Pi OS (arm64).
- Python 3 with PyGObject (GTK 3) and pycairo: `install.sh` installs them with apt if they're missing.
- **X11 is best.** On Wayland (e.g. Pi OS with labwc) he runs through XWayland automatically; whether he stays below other windows depends on the compositor.
- Optional, for Ask: [Ollama](https://ollama.com) (free, local) or another local AI server, or `claude` (Claude Code CLI, logged in). Optional: `tailscale`.
- The menu finds your desktop's own apps (XFCE, GNOME, KDE, LXDE/LXQt, Pi OS).

### Platform support
| Platform | Bruce | desk-mode |
|---|---|---|
| Linux, X11 (XFCE, MATE, Cinnamon, LXDE…) | Yes | XFCE only |
| Linux, Wayland (GNOME, Pi OS labwc) | Runs via XWayland; staying below other windows depends on the compositor | No |
| KDE Plasma (Wayland), e.g. CachyOS | Tested: draws, greets, roams, stays below windows, cave and knock work through XWayland | Yes |
| Raspberry Pi OS (arm64) | Drawing and monitoring tested; desktop behaviour untested | No |
| Windows, macOS | No: he relies on X11 window hints, `/proc` and Unix signals | No |

> **Help wanted: Bruce for Windows.** Lots of homelabs are run from a Windows PC, and Bruce would like to live there too. If you'd like to help port him, or build a Windows version of your own, you're very welcome: see [A Windows version](#a-windows-version-help-wanted) below.

## Install
```sh
./install.sh          # Bruce
./install.sh --ops    # Bruce + desk-mode (ops mode switch, XFCE or KDE Plasma)
python3 ~/.local/share/desk-yeti/yeti.py &
```
`install.sh` copies the app to `~/.local/share/desk-yeti`, creates `~/.config/desk-yeti/config.json` from `config.example.json`, adds a login autostart entry, and installs the **Knock for Bruce** and **Bruce settings** launchers (and **Ops mode** with `--ops`). Add those launchers to your panel to get the taskbar buttons.

## Ask Bruce: pick his brain
Open **Settings… → Ask** and choose where answers come from. Press **Test** to check it works.

| Source | Cost | Privacy | Web search | Good for |
|---|---|---|---|---|
| **Ollama** (default when Claude Code isn't installed) | Free | Everything stays on your computer | No | Learning, explanations, commands |
| **Other local server** (llama.cpp, LM Studio, LocalAI, Jan…) | Free | Stays on your computer | No | If you already run one |
| **Claude Code** | Needs a paid Claude plan | Questions go to Anthropic | Yes | Best answers, current facts |
| **Off** | | | | Bruce still keeps watch |

**Set up the free local option (about 5 minutes):**
1. Install Ollama: follow [ollama.com/download](https://ollama.com/download) (on Arch/CachyOS: `sudo pacman -S ollama`, then `sudo systemctl enable --now ollama`).
2. Download a model sized for your computer:
   - Older or low-memory computers (4 GB RAM): `ollama pull llama3.2:1b` or `qwen2.5:1.5b`
   - Most laptops (8 GB+ RAM): `ollama pull llama3.2:3b` (the default) or `gemma3:4b`
   - Plenty of RAM or a GPU: `ollama pull qwen2.5:7b`
3. Open **Settings… → Ask**, choose **Ollama**, type the model name, press **Test**, then **Save**.

**What to expect:** the **first question can take a minute or two** while the model loads into memory (longer from a spinning hard drive). After that, answers come in seconds. On a 2017 Core i5 laptop with 8 GB of RAM and no GPU, `llama3.2:3b` took about 2 minutes for the first answer and about 10 seconds for the next. Ollama unloads the model after 5 idle minutes, so the next "first" question is slow again.

Local models can't search the web, and Bruce says so when a question needs current facts. Smaller models answer faster but make more mistakes: double-check commands before running anything that changes your system.

## Ops mode
**Ops mode is a focus switch for learning.** One click changes the whole desktop into a different look, and Bruce hands over to his alter ego. By default that's a **study session**: Dark Night becomes a patient Linux coach, and the new look tells your brain "now we practise". When you're done, one click puts everything back.

It's also a starting point for your own setup. Three ready-made **example setups** come with it. Pick one in **Settings… → Ops mode**, or copy it by hand from `~/.local/share/desk-mode/examples/`:

| Example | Look | Dark Night's job | Idea |
|---|---|---|---|
| `learning` | Study-lamp amber | Linux coach (`learn`) | Learn Linux one small exercise at a time |
| `opsec` | Night-watch red, dark theme | Security study partner (`security`) | Learn defensive security and privacy habits, on your own machines only. Pairs well with a separate browser profile and a password manager. |
| `devops-hud` | Green accent, green video wallpaper, your light theme kept | Dev ops partner (`devops`) | The author's own laptop: a green HUD for infrastructure work |

Mix and match: any look works with any job, and every colour can be changed.

`desk-mode ops | normal | toggle | status` switches the whole desktop into a dark look in one **ops colour**, adds a Kali-style two-line prompt, and Bruce hands over to Dark Night through the cave door. Your everyday look is saved when you switch and restored exactly on `desk-mode normal`. Add the **Ops mode** launcher to your panel for a one-click toggle.

| | XFCE | KDE Plasma 6 (tested; Plasma 5 should work, untested) |
|---|---|---|
| Colours | GTK, icon and window-border themes | Colour scheme (optional) + Plasma accent: highlights, window frames, links |
| Wallpaper | Image | Image, or a video with the Smart Video Wallpaper Reborn plugin |
| Terminal | xfce4-terminal palette | Konsole: an ops profile, applied live to open tabs too |
| Prompt | bash (`prompt.sh`) | bash (`prompt.sh`) or fish (`prompt.fish`) |

- **Pick your colour.** Muted military red is the default (and Dark Night's classic look). Set `ACCENT` in `~/.config/desk-mode/ops.conf` (for example `"#33e07a"` for a green HUD) and everything follows it: Dark Night's glow and bubbles, the prompt, the KDE accent and Konsole. Bruce can also take his own colour from `ops_accent` in his config.
- **Settings** live in `~/.config/desk-mode/ops.conf` (created on first use): `ACCENT`, `WALLPAPER`, and per-desktop options such as `KDE_COLOR_SCHEME`, `KDE_ICON_THEME`, `KDE_KONSOLE`, or the XFCE themes.
- **KDE needs** `qdbus` (Arch: `qt6-tools`; Debian/Ubuntu: `qdbus-qt6`). Konsole can only switch open tabs to a profile it knew when it started, so the installer creates the ops profile up front. Konsole windows that were already open keep their colours until you reopen them.
- **Prompt:** for bash add `[ -f ~/.config/desk-mode/prompt.sh ] && . ~/.config/desk-mode/prompt.sh` to `~/.bashrc`. For fish, put `test -f ~/.config/desk-mode/prompt.fish; and source ~/.config/desk-mode/prompt.fish` at the **end** of `config.fish`; outside ops mode it shows your own prompt.
- **Hooks** switch anything else, such as a Conky HUD, your panel's pinned apps, or which apps show in the menu: every executable in `~/.config/desk-mode/hooks.d/` runs after each switch with `ops` or `normal` as its argument and the colour in `$ACCENT`. For example, a hook can restart Conky with ops-coloured copies of its config.
- The mode lives in `~/.config/desk-mode/mode` and the colour in `~/.config/desk-mode/accent`. Without desk-mode, right-click → *Suit up* switches just the yeti.
- To make ops versions of your own theme and wallpaper image:
  ```sh
  python3 ~/.local/share/desk-mode/recolor.py ~/.themes/MyTheme ~/.themes/MyTheme-Ops MyTheme MyTheme-Ops
  python3 -c "import sys; sys.path.insert(0, '$HOME/.local/share/desk-mode'); import recolor; recolor.recolor_image('wall.jpg', 'wall-ops.jpg', darken=0.92)"
  ```
  `recolor.py` makes the red look and needs numpy and Pillow (`sudo apt install python3-numpy python3-pil`). For a video wallpaper in another colour, shift its hue with ffmpeg, e.g. cyan to green: `ffmpeg -i wall.mp4 -vf hue=h=-45 -an wall-ops.mp4`.

## Homelab monitoring (optional)
`extras/homelab_fetch.py` reads Proxmox stats through a [Homepage](https://gethomepage.dev) dashboard's API proxy (so no Proxmox credentials live on the laptop), checks each Homepage service, and reads `tailscale status`. Set `HOMELAB_HOMEPAGE` and run it every ~15 seconds, for example from Conky's `${texeci 15 python3 .../homelab_fetch.py}`. It writes `$XDG_RUNTIME_DIR/conky-homelab.txt`, which Bruce reads.

No Conky panel for it? A systemd user timer works too (`~/.config/systemd/user/`):
```ini
# desk-yeti-homelab.service
[Service]
Type=oneshot
Environment=HOMELAB_HOMEPAGE=http://your-homepage:3000
ExecStart=/usr/bin/python3 %h/.local/share/desk-yeti/homelab_fetch.py

# desk-yeti-homelab.timer
[Timer]
OnBootSec=20
OnUnitActiveSec=30
[Install]
WantedBy=timers.target
```
Copy `extras/homelab_fetch.py` to `~/.local/share/desk-yeti/`, then `systemctl --user enable --now desk-yeti-homelab.timer`.

## Configuration
Everything below can be set in the **Settings window** (right-click → *Settings…*). It's saved to `~/.config/desk-yeti/config.json`, which you can also edit by hand (*Settings… → Help → Open the config file*):
- `name`, `homepage_url`, `claude_model`, `about` (a sentence about your machine or lab, given to Ask)
- `alter_ego`: who Bruce becomes in ops mode and what he does there:
  ```json
  "alter_ego": {
    "name": "Dark Night",
    "role": "learn",
    "persona": "",
    "greeting": ""
  }
  ```
  `role` is one of `learn` (a patient Linux coach, the default), `security` (defensive security watchdog and study partner), `devops` (infrastructure as code, containers, CI/CD, incidents), `sysadmin` (system health, logs, backups, troubleshooting), `research` (open-source research on public information, with privacy limits), `focus` (deep-work sessions, short answers), or `custom`. With `custom`, `persona` is the whole job description in your own words, e.g. `"A calm pair-programmer for my Rust projects."`; with a preset role, `persona` is added on top of it. `greeting` replaces what he says when ops mode starts, and `name` renames him (the raven suit stays). Every role only helps with systems and accounts you own or may work on.
- `ask`: where Ask Bruce's answers come from (the Settings window sets all of this):
  ```json
  "ask": {
    "backend": "auto",
    "ollama_url": "http://127.0.0.1:11434",
    "ollama_model": "llama3.2:3b",
    "openai_url": "http://127.0.0.1:8080/v1",
    "openai_model": "",
    "openai_key": ""
  }
  ```
  `backend` is `auto` (Claude Code if installed, else Ollama if it's running), `ollama`, `openai` (any OpenAI-compatible server), `claude`, or `off`. `claude_model` picks the Claude model.
- `ops_accent`: Dark Night's colour, e.g. `"#33e07a"`; empty = the colour desk-mode publishes, else muted red
- `panels_restart`: the shell command behind *Restart panels* (default: restart Conky with `~/.config/conky/left.conf` and `right.conf`)
- `roam`, `roam_left` / `roam_right` (the screen x range he walks in; default: the whole width), `cave_x`, `cave_after_min`, `walk_speed`
- `fps`, `idle_fps`, `sleep_after_min`, `scale`
- `monitor` thresholds: `cpu_pct`, `mem_pct`, `temp_warn`, `battery_warn`, `disk_pct`, `realert_min`, …
- `monitor.ignore_guests`: Proxmox guests (name or id) that are meant to be off, so Bruce never warns that they stopped, e.g. `["test-vm"]`

## Troubleshooting

### Ask says "I don't have a brain hooked up yet"
Nothing is set up for Ask yet. Follow [Ask Bruce: pick his brain](#ask-bruce-pick-his-brain): the free route is Ollama plus one model.

### Ask says it couldn't reach Ollama, or the model isn't downloaded
- Is Ollama running? `ollama list` should answer. If not: `sudo systemctl start ollama` (or `ollama serve` in a terminal).
- Is the model downloaded? `ollama pull llama3.2:3b` (use the name shown in *Settings… → Ask*).
- Press **Test** in *Settings… → Ask*: it says exactly what's missing.
- Answers are slow? Try a smaller model, such as `llama3.2:1b`.

### I can't type in the Ask box (KDE Plasma)
**Symptom:** you click Bruce, click **Ask Bruce…**, the chat bubble opens, but nothing you type shows up. The keyboard works everywhere else. On XFCE it works fine.

**Fix:** update to **v0.3.0 or newer**:
```sh
cd desk-yeti && git pull && ./install.sh     # add --ops if you use ops mode
pkill -f desk-yeti/yeti.py; ~/.local/share/desk-yeti/yeti.py &
```

**Why it happened:** Bruce's speech bubbles are normally "look, don't type" windows, so they never steal the keyboard from what you're working on. Ask reused the menu bubble that was already on screen and switched it to "accepts typing" in place. KWin (KDE's window manager) only decides which windows may take the keyboard when a window is first shown, so it kept treating the bubble as "no keyboard". XFCE re-checks, which is why it only happened on KDE. Since v0.3.0 the bubble is briefly hidden and shown again as a typing window, so KWin gives it the keyboard.

**Still stuck?** Check these:
- Is the bubble really active? Click once inside the text box. If typing works after that, it's a focus problem: [open an issue](https://github.com/Ionicone61/desk-yeti/issues) with your desktop and version (`plasmashell --version`).
- Check that no input method is eating keys: `echo $GTK_IM_MODULE $XMODIFIERS`. If fcitx or ibus is set and not running, unset it.
- Bruce runs through XWayland on Wayland. Typing into other X11 apps (for example `xterm`) should work too.

## How he's drawn
Pure Cairo vector drawing in `art.py`, ported shape-for-shape from Hugo's SVG in ICE BOX and recoloured into a dark HUD palette. `art.set_suit("dark")` swaps in Dark Night's costume. The parts that never change shape are rendered once and reused, which keeps each frame cheap.

## A Windows version (help wanted)
Bruce is Linux-only today, but most of him isn't tied to Linux. A port mainly means replacing one thin layer. Issues, ideas, forks and pull requests are all welcome, even a partial start.

**Reusable as-is**
- `art.py`: every drawing, both suits and the cave door. It's plain Cairo, and pycairo runs on Windows.
- The behaviour in `yeti.py`: moods, roaming, the cave timeline, alert hysteresis, and Ask (Claude Code runs on Windows).

**Needs a Windows version**

| Linux piece | What it does | Windows idea |
|---|---|---|
| GTK window hints, input shape, keep-below | A see-through window that sits just above the wallpaper and clicks through outside his body | A layered window (`WS_EX_LAYERED`, `UpdateLayeredWindow`), or Qt/PySide6 with a frameless translucent window. It could stay on top instead of below |
| `monitor.py` reading `/proc` and `/sys` | CPU, RAM, temperature, battery, disk, network | [`psutil`](https://github.com/giampaolo/psutil) covers almost all of it |
| `tasks.py` sending SIGTERM/SIGKILL | Task manager | `psutil.Process.terminate()` / `kill()` |
| SIGUSR1 / SIGUSR2 + pid file | Knock and mode-switch signals from the taskbar | A named pipe or a localhost socket |
| `cmd_for()` app launchers | Terminal, files, lock, settings… | `wt`/`powershell`, `explorer`, `rundll32 user32.dll,LockWorkStation`, `ms-settings:` |
| `.desktop` autostart and launchers | Start at login; knock button | A Startup-folder shortcut; a pinned taskbar shortcut running `yeti.py --knock` |
| `desk-mode` (xfconf) | Ops-mode desktop switch | A PowerShell script: dark/light mode and accent colour in the registry, wallpaper via `SystemParametersInfo`, Windows Terminal colour scheme |

**A suggested path**
1. Get `art.py` drawing into a transparent always-on-top window.
2. Swap `monitor.py` to psutil.
3. Add the knock signal over a socket.
4. Add the rest.

Keep the Linux version working: put Windows code behind `if os.name == "nt"` or in a separate `platform_win.py`.

## Roadmap (ideas, not promises)
Bruce is a work in progress, and these are ideas being explored. Tell us what you'd want in [Discussions](https://github.com/Ionicone61/desk-yeti/discussions).
- **More desk pet.** Feed him when you end a stuck task, and other little care moments.
- **Learn Linux with him.** Unlock new tricks and looks as you try real Linux skills: your first terminal command, your first update, checking your disk. Each one comes with a short, friendly lesson.
- **Family mode.** A gentler Bruce for kids, with a parent-set PIN for settings and Ask, working with real parental controls (separate accounts, DNS filtering) rather than pretending to be one.
- **Easier install.** A one-line installer or a package, and a first-run setup window.
- **More desktops.** GNOME on Wayland testing, and a [Windows version](#a-windows-version-help-wanted) (help wanted).

## Credits
- Hugo and ICE BOX: [Ionicone61/ice-box](https://github.com/Ionicone61/ice-box)
- The Clippy-style helper idea: **TalkingSasquach** and [SquachWatch-CYD](https://github.com/skizzophrenic/SquachWatch-CYD)

MIT licensed.
