#!/usr/bin/env bash
# Remove Marasi. Your tasks are kept unless you pass --purge.
set -euo pipefail

DATA="${XDG_DATA_HOME:-$HOME/.local/share}/pawminder"
CONF="${XDG_CONFIG_HOME:-$HOME/.config}"

"$HOME/.local/bin/pawminder" quit >/dev/null 2>&1 || true
systemctl --user disable --now pawminder-remind.timer >/dev/null 2>&1 || true
rm -f "$CONF/systemd/user/pawminder-remind.timer" "$CONF/systemd/user/pawminder-remind.service"
systemctl --user daemon-reload || true

rm -f "$HOME/.local/bin/pawminder" "${XDG_DATA_HOME:-$HOME/.local/share}/applications/pawminder.desktop"
rm -rf "$DATA/app"

for f in "$CONF/hypr/autostart.lua" "$CONF/hypr/bindings.lua" \
         "$CONF/hypr/autostart.conf" "$CONF/hypr/bindings.conf"; do
  [[ -f "$f" ]] && grep -q 'pawminder:begin' "$f" && python3 - "$f" <<'PY'
import re, sys
p = sys.argv[1]
t = open(p).read()
t = re.sub(r"\n?[^\n]*pawminder:begin.*?pawminder:end[^\n]*\n?", "\n", t, flags=re.S)
open(p, "w").write(t)
PY
done
command -v hyprctl >/dev/null && hyprctl reload >/dev/null 2>&1 || true

if [[ "${1:-}" == "--purge" ]]; then
  rm -rf "$DATA" "$CONF/pawminder"
  echo "Marasi and all her notes are gone."
else
  echo "Marasi is uninstalled. Your tasks are still in $DATA/tasks.db (use --purge to delete)."
fi
