# Changelog

## Unreleased

- `monitor.ignore_guests`: Proxmox guests (name or id) Bruce shouldn't warn about when stopped, e.g. a test VM kept off; they're left out of the guest count too.

- **Bruce hurries on a mode switch.** When the desktop mode changes, he runs to the cave at 4× speed and the cave door plays twice as fast, so the suit change takes a few seconds instead of a minute or two. If the switch comes as he's walking out, he turns straight back.
- **Fix: the Settings window slowed Bruce to a crawl.** v0.4.0's Walk speed box treated the speed as a 0.3–3 multiplier, so saving Settings clamped the default 38 px/s to 3 px/s. Settings now shows a multiplier (1.0 = normal) and saves px/s. Configs already saved with a small value are read as multipliers, so nobody needs to fix theirs by hand.

- **Fix: Tailscale "home / away" was wrong when accept-routes stays on.** `homelab_fetch.py` used to guess from the accept-routes setting. It now checks where you are: home means this computer has an address inside a subnet your tailnet advertises (your subnet router). If you don't advertise routes, set `HOMELAB_HOME_NET=192.168.1.0/24` in the service.

## v0.4.0 (2026-12-12)

- **Settings window.** Right-click → *Settings…* (or the new **Bruce settings** launcher, or `yeti.py --settings`) sets everything without editing JSON: name, size, roaming, the Ask source with a **Test** button, the alter ego's job, name, greeting and colour, and the desktop's ops look.
- **Ask Bruce for free.** Ask can now use a free AI that runs on your own computer: [Ollama](https://ollama.com), or any OpenAI-compatible local server (llama.cpp, LM Studio, LocalAI, Jan). The `auto` default uses Claude Code if it's installed, otherwise Ollama if it's running, otherwise it explains how to set one up. Claude Code works exactly as before.
- **Ops mode is for learning by default.** A new `learn` role, a patient Linux coach, is the default alter ego job.
- **Example ops looks.** `learning` (amber), `opsec` (red), and `devops-hud` (green, the author's own setup) are installed to `~/.local/share/desk-mode/examples/` and can be picked in Settings.
- **Fix:** an example ops look without a terminal palette no longer blanks the XFCE terminal palette.
- README: Ask setup guide, example setups, troubleshooting for Ask, and a roadmap. Ideas welcome in Discussions.

## v0.3.0 (2026-12-12)

- **Choose what the alter ego does.** A new `alter_ego` setting picks his role in ops mode (`security`, `devops`, `sysadmin`, `research`, `focus`, or `custom` with your own description), and lets you rename him and change his ops-mode greeting. Security watchdog stays the default.
- **Fix: Ask box didn't take typing on KDE Plasma.** Opening Ask from the menu bubble turned a window that was shown as "no keyboard" into a typing window in place, and KWin never gave it the keyboard. The bubble is now shown again as a typing window, with the click's timestamp. XFCE was not affected.
- **Fix:** an earlier bubble's auto-hide timer could close a newer bubble.

## v0.2.0 (2026-12-12)

- **Ops mode on KDE Plasma.** `desk-mode` now switches KDE too: the Plasma accent (and optionally the colour scheme and icon theme), the wallpaper (an image, or a video with Smart Video Wallpaper Reborn) and Konsole, including open tabs. Everything is saved and restored exactly. Tested on Plasma 6 (Wayland, CachyOS).
- **Pick the ops colour.** `ACCENT` in `ops.conf` (or Bruce's `ops_accent`) re-tints Dark Night's glow and bubbles, the prompt, the KDE accent and Konsole. Muted red stays the default, with its hand-tuned values.
- **fish prompt** (`prompt.fish`). The bash prompt follows the ops colour too.
- **Hooks:** executables in `~/.config/desk-mode/hooks.d/` run after each switch (for example to recolour a Conky HUD).
- Tested on **KDE Plasma (Wayland)** on Arch-based CachyOS: Bruce runs through XWayland and stays below windows.
- New `panels_restart` setting: the command behind *Restart panels* (for example `systemctl --user restart conky-hud.service`). The default is unchanged.
- The README shows how to run the homelab fetcher from a systemd user timer when there's no Conky panel to run it.
- Uses `GLibUnix.signal_add` on PyGObject 3.52+, which silences a deprecation warning; older versions keep using `GLib.unix_signal_add`.

## v0.1.0 (2026-12-12)

First release.

- **Bruce**, a dark desktop yeti (sibling of Hugo from ICE BOX). He lives on the desktop between the wallpaper and your windows, roams a strip of the floor, and retreats to his cave after 20 minutes unused. A taskbar knock button calls him back.
- Click menu, pet, drag. A system and homelab monitor that only speaks up when a problem lasts. A small task manager. **Ask Bruce** through Claude Code (web search only; no shell or file tools).
- **Dark Night**, his ops-mode alter ego: raven suit, owl-faced winged helm, war hammer, muted military red.
- **desk-mode** (`extras/ops-mode/`): switches an XFCE desktop between the everyday look and ops mode (themes, wallpaper, terminal colours, Kali-style prompt), with `recolor.py` to make red versions of any theme or wallpaper.
- Lightweight: about 5% of one core on a Celeron while he's out, 0% in the cave or when a window covers him.
- Linux only (a Windows version is **help wanted**: see the README). Tested on Linux Mint 22 XFCE (x86_64); drawing and monitoring also tested on a Raspberry Pi 4 (arm64).
