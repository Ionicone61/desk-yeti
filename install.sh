#!/bin/sh
# Install Bruce (and Dark Night) for the current user.
#   ./install.sh            the desk yeti
#   ./install.sh --ops      also install desk-mode, the ops-mode desktop switch (XFCE only)
# Works on x86_64 and arm64 (Raspberry Pi OS, Ubuntu, Debian, Mint): it's plain Python + GTK 3.
set -e
cd "$(dirname "$0")"
DEST="$HOME/.local/share/desk-yeti"
ICONS="$HOME/.local/share/icons/hicolor/scalable/apps"

# --- dependencies -----------------------------------------------------------------------------
missing=""
python3 -c 'import gi; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk' 2>/dev/null \
  || missing="$missing python3-gi gir1.2-gtk-3.0"
python3 -c 'import cairo, gi; gi.require_foreign("cairo")' 2>/dev/null \
  || missing="$missing python3-cairo python3-gi-cairo"
if [ -n "$missing" ]; then
  echo "Bruce needs:$missing"
  if command -v apt-get >/dev/null; then
    echo "Installing them with apt (sudo will ask for your password)…"
    sudo apt-get install -y $missing
  else
    echo "Install those with your package manager, then run this again."; exit 1
  fi
fi

# --- the app ----------------------------------------------------------------------------------
mkdir -p "$DEST" "$HOME/.config/desk-yeti" "$HOME/.config/autostart" "$HOME/.local/share/applications" "$ICONS"
cp art.py monitor.py tasks.py yeti.py "$DEST/"
[ -f "$HOME/.config/desk-yeti/config.json" ] || cp config.example.json "$HOME/.config/desk-yeti/config.json"
sed "s|\$HOME|$HOME|g" desk-yeti.desktop > "$HOME/.config/autostart/desk-yeti.desktop"
sed "s|\$HOME|$HOME|g" bruce-knock.desktop > "$HOME/.local/share/applications/bruce-knock.desktop"
cp assets/bruce-cave-door.svg assets/dark-night-ops.svg "$ICONS/"

# --- optional: ops mode -----------------------------------------------------------------------
if [ "${1:-}" = "--ops" ]; then
  mkdir -p "$HOME/.local/bin" "$HOME/.config/desk-mode" "$HOME/.local/share/desk-mode"
  cp extras/ops-mode/desk-mode "$HOME/.local/bin/"; chmod +x "$HOME/.local/bin/desk-mode"
  cp extras/ops-mode/prompt.sh "$HOME/.config/desk-mode/"
  cp extras/ops-mode/recolor.py "$HOME/.local/share/desk-mode/"
  sed "s|\$HOME|$HOME|g" extras/ops-mode/desk-mode-toggle.desktop > "$HOME/.local/share/applications/desk-mode-toggle.desktop"
  echo "desk-mode installed. For the Kali-style prompt in ops mode, add to ~/.bashrc:"
  echo '  [ -f "$HOME/.config/desk-mode/prompt.sh" ] && . "$HOME/.config/desk-mode/prompt.sh"'
fi
gtk-update-icon-cache -q -t "$HOME/.local/share/icons/hicolor" 2>/dev/null || true

echo "Installed. Start now with:  python3 $DEST/yeti.py &"
echo "Add 'Knock for Bruce' (and 'Ops mode') to your panel for the taskbar buttons."
