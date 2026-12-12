# Changelog

## Unreleased

- Tested on **KDE Plasma (Wayland)** on Arch-based CachyOS: Bruce runs through XWayland as expected.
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
