#!/bin/sh
# Install Bruce (and Dark Night) for the current user.
#   ./install.sh            the desk yeti
#   ./install.sh --ops      also install desk-mode, the ops-mode desktop switch (XFCE or KDE Plasma)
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
cp art.py monitor.py settings.py tasks.py yeti.py "$DEST/"
[ -f "$HOME/.config/desk-yeti/config.json" ] || cp config.example.json "$HOME/.config/desk-yeti/config.json"
sed "s|\$HOME|$HOME|g" desk-yeti.desktop > "$HOME/.config/autostart/desk-yeti.desktop"
sed "s|\$HOME|$HOME|g" bruce-knock.desktop > "$HOME/.local/share/applications/bruce-knock.desktop"
sed "s|\$HOME|$HOME|g" bruce-settings.desktop > "$HOME/.local/share/applications/bruce-settings.desktop"
cp assets/bruce-cave-door.svg assets/dark-night-ops.svg "$ICONS/"

# --- optional: ops mode -----------------------------------------------------------------------
if [ "${1:-}" = "--ops" ]; then
  mkdir -p "$HOME/.local/bin" "$HOME/.config/desk-mode" "$HOME/.local/share/desk-mode"
  cp extras/ops-mode/desk-mode "$HOME/.local/bin/"; chmod +x "$HOME/.local/bin/desk-mode"
  cp extras/ops-mode/prompt.sh extras/ops-mode/prompt.fish "$HOME/.config/desk-mode/"
  cp extras/ops-mode/recolor.py extras/ops-mode/desk_mode_kde.py "$HOME/.local/share/desk-mode/"
  mkdir -p "$HOME/.local/share/desk-mode/examples"
  cp extras/ops-mode/examples/*.conf "$HOME/.local/share/desk-mode/examples/"
  case "${XDG_CURRENT_DESKTOP:-}" in
    *KDE*) command -v qdbus6 >/dev/null || command -v qdbus >/dev/null \
             || echo "desk-mode on KDE needs qdbus (Arch: qt6-tools; Debian/Ubuntu: qdbus-qt6)."
           # Konsole only switches open tabs to profiles it knew at startup, so create it now
           python3 "$HOME/.local/share/desk-mode/desk_mode_kde.py" prepare
           echo "Konsole windows opened from now on can switch colours live in ops mode." ;;
    *XFCE*) ;;
    *) echo "Note: desk-mode switches XFCE and KDE Plasma; on other desktops it only switches the yeti and prompt." ;;
  esac
  sed "s|\$HOME|$HOME|g" extras/ops-mode/desk-mode-toggle.desktop > "$HOME/.local/share/applications/desk-mode-toggle.desktop"
  echo "desk-mode installed. For the Kali-style prompt in ops mode:"
  echo '  bash, in ~/.bashrc:  [ -f "$HOME/.config/desk-mode/prompt.sh" ] && . "$HOME/.config/desk-mode/prompt.sh"'
  echo '  fish, at the end of ~/.config/fish/config.fish:'
  echo '    test -f ~/.config/desk-mode/prompt.fish; and source ~/.config/desk-mode/prompt.fish'
  echo "Pick the ops colour (ACCENT) and wallpaper in ~/.config/desk-mode/ops.conf (made on first use)."
fi
gtk-update-icon-cache -q -t "$HOME/.local/share/icons/hicolor" 2>/dev/null || true

echo "Installed. Start now with:  python3 $DEST/yeti.py &"
echo "Add 'Knock for Bruce' (and 'Ops mode') to your panel for the taskbar buttons."
echo "Change anything from his right-click menu → Settings… (or the 'Bruce settings' app)."
if ! command -v claude >/dev/null && ! command -v ollama >/dev/null; then
  echo "Ask Bruce needs a brain. Free and local: install Ollama (https://ollama.com), then"
  echo "  ollama pull llama3.2:3b      (older computers: llama3.2:1b)"
fi
