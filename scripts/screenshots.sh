#!/usr/bin/env bash
# Run under xvfb-run and dbus-run-session with NEON_GUIDE_DIR, NEON_MCP_SDK_PATH and PATH set.
set -eu
cd "$NEON_GUIDE_DIR"
for item in version:01-version session:02-session environment:03-environment examples:04-examples log:05-log; do
  kind=${item%%:*}
  output=${item#*:}
  gnome-terminal --title="NEON MCP Guide $kind" --geometry=120x38 -- bash scripts/terminal_demo.sh "$kind"
  sleep 3
  window=$(xwininfo -root -tree | awk -v title="NEON MCP Guide $kind" 'index($0,title) {print $1; exit}')
  if [ -z "$window" ]; then
    printf 'Could not find GNOME Terminal window for %s\n' "$kind" >&2
    exit 1
  fi
  import -window "$window" "images/$output.png"
done
