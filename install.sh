#!/usr/bin/env bash
# Install Marasi for the current user on Omarchy / Hyprland (Arch Linux).
#   ./install.sh            install (or update) and start Marasi
#   ./install.sh --no-hypr  don't touch Hyprland autostart / keybindings
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/pawminder/app"
BIN_DIR="$HOME/.local/bin"
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
UNIT_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
HYPR_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/hypr"
TOUCH_HYPR=1
[[ "${1:-}" == "--no-hypr" ]] && TOUCH_HYPR=0

say() { printf '\033[1;33m🐱 %s\033[0m\n' "$*"; }

# 1. dependencies -----------------------------------------------------------
deps=(python gtk4 gtk4-layer-shell python-gobject python-cairo libnotify)
missing=()
for p in "${deps[@]}"; do pacman -Q "$p" &>/dev/null || missing+=("$p"); done
if ((${#missing[@]})); then
  say "Installing: ${missing[*]}"
  sudo pacman -S --needed --noconfirm "${missing[@]}"
fi

# 2. the app -----------------------------------------------------------------
say "Copying Marasi to $APP_DIR"
rm -rf "$APP_DIR"
mkdir -p "$APP_DIR" "$BIN_DIR"
cp -r "$HERE/pawminder" "$APP_DIR/"
find "$APP_DIR" -name '__pycache__' -prune -exec rm -rf {} +

cat >"$BIN_DIR/pawminder" <<EOF
#!/bin/sh
PYTHONPATH="$APP_DIR\${PYTHONPATH:+:\$PYTHONPATH}" exec python3 -m pawminder "\$@"
EOF
chmod +x "$BIN_DIR/pawminder"

# icon + launcher entry
ICON="${XDG_DATA_HOME:-$HOME/.local/share}/pawminder/pawminder.png"
PYTHONPATH="$APP_DIR" python3 -c "
import sys, cairo
from pawminder import art
px = 256
s = cairo.ImageSurface(cairo.FORMAT_ARGB32, px, px)
cr = cairo.Context(s)
k = px / art.CANVAS_W
cr.translate(0, (px - art.CANVAS_H * k) / 2)
cr.scale(k, k)
art.draw_cat(cr, {'kind': 'sit'})
s.write_to_png(sys.argv[1])
" "$ICON"

mkdir -p "$APPS_DIR"
cat >"$APPS_DIR/pawminder.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Marasi
GenericName=Desktop cat & to-do list
Comment=A white Persian cat on your desktop who keeps your to-do list
Exec=$BIN_DIR/pawminder run
Icon=$ICON
Terminal=false
Categories=Utility;
Keywords=cat;pet;todo;tasks;reminders;
Actions=Notes;Toggle;

[Desktop Action Notes]
Name=Open Marasi's notes
Exec=$BIN_DIR/pawminder notes

[Desktop Action Toggle]
Name=Show or hide Marasi
Exec=$BIN_DIR/pawminder toggle
EOF

# 3. daily-summary fallback when the cat isn't running ----------------------
mkdir -p "$UNIT_DIR"
cat >"$UNIT_DIR/pawminder-remind.service" <<EOF
[Unit]
Description=Marasi daily reminder summary (when the cat isn't running)

[Service]
Type=oneshot
ExecStart=$BIN_DIR/pawminder remind --if-not-running
EOF
cat >"$UNIT_DIR/pawminder-remind.timer" <<EOF
[Unit]
Description=Hourly check for Marasi's daily reminder summary

[Timer]
OnCalendar=hourly
Persistent=true
RandomizedDelaySec=60

[Install]
WantedBy=timers.target
EOF
systemctl --user daemon-reload
systemctl --user enable --now pawminder-remind.timer >/dev/null

# 4. config file ---------------------------------------------------------------
PYTHONPATH="$APP_DIR" python3 -m pawminder config >/dev/null

# 5. Hyprland autostart + keybindings -------------------------------------------
add_block() { # file, block text
  local file="$1" block="$2"
  [[ -f "$file" ]] || return 0
  if grep -q 'pawminder:begin' "$file"; then
    # replace an older block
    python3 - "$file" "$block" <<'PY'
import re, sys
path, block = sys.argv[1], sys.argv[2]
text = open(path).read()
text = re.sub(r"\n?[^\n]*pawminder:begin.*?pawminder:end[^\n]*\n?", "\n" + block + "\n", text, flags=re.S)
open(path, "w").write(text)
PY
  else
    cp "$file" "$file.bak.pawminder.$(date +%s)"
    printf '\n%s\n' "$block" >>"$file"
  fi
}

if ((TOUCH_HYPR)); then
  if [[ -f "$HYPR_DIR/autostart.lua" ]]; then
    say "Adding autostart and keybindings to Hyprland (Lua config)"
    add_block "$HYPR_DIR/autostart.lua" '-- pawminder:begin
o.launch_on_start("pawminder run")
-- pawminder:end'
    add_block "$HYPR_DIR/bindings.lua" '-- pawminder:begin
o.bind("SUPER + CTRL + M", "Show or hide Marasi", "pawminder toggle")
o.bind("SUPER + ALT + M", "Marasi'"'"'s notes", "pawminder notes")
-- pawminder:end'
  elif [[ -f "$HYPR_DIR/autostart.conf" ]]; then
    say "Adding autostart and keybindings to Hyprland (hyprlang config)"
    add_block "$HYPR_DIR/autostart.conf" '# pawminder:begin
exec-once = uwsm-app -- pawminder run
# pawminder:end'
    add_block "$HYPR_DIR/bindings.conf" '# pawminder:begin
bindd = SUPER CTRL, M, Show or hide Marasi, exec, pawminder toggle
bindd = SUPER ALT, M, Marasi'"'"'s notes, exec, pawminder notes
# pawminder:end'
  fi
  if command -v hyprctl >/dev/null && [[ -n "${HYPRLAND_INSTANCE_SIGNATURE:-}" ]]; then
    hyprctl reload >/dev/null || true
    errs="$(hyprctl configerrors 2>/dev/null | grep -v '^$' || true)"
    [[ -n "$errs" && "$errs" != *"no errors"* ]] && echo "Hyprland reports: $errs"
  fi
fi

# 6. (re)start -------------------------------------------------------------------
"$BIN_DIR/pawminder" quit >/dev/null 2>&1 || true
sleep 0.5
if [[ -n "${WAYLAND_DISPLAY:-}" ]]; then
  if command -v uwsm-app >/dev/null; then
    uwsm-app -- "$BIN_DIR/pawminder" run >/dev/null 2>&1 &
  else
    nohup "$BIN_DIR/pawminder" run >/dev/null 2>&1 &
  fi
  disown || true
fi

say "Marasi is home. Click her for your notes."
echo "   SUPER+CTRL+M  show/hide     SUPER+ALT+M  notes     pawminder --help  CLI"
case ":$PATH:" in *":$BIN_DIR:"*) ;; *) echo "   (add $BIN_DIR to your PATH to use the pawminder command)";; esac
