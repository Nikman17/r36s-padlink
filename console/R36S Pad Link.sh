#!/bin/bash
# R36S Pad Link - wireless PC gamepad (EmulationStation > Ports)
# Portable port: this script and the r36s-padlink folder sit side by side in the ports folder.
PORTDIR="$(cd "$(dirname "$0")" && pwd)"
APPDIR="$PORTDIR/r36s-padlink"
LOG="$APPDIR/app.log"
LEGACY_HOME="${PADLINK_LEGACY_HOME:-/storage/.config/r36s-padlink}"
PY="${PADLINK_PYTHON:-$(command -v python3 || echo /usr/bin/python3)}"
ERROR_DELAY="${PADLINK_ERROR_DELAY:-8}"

if [ ! -f "$APPDIR/padlink_main.py" ]; then
  echo "R36S Pad Link: $APPDIR/padlink_main.py is missing. Copy the whole r36s-padlink folder next to this script." > "$PORTDIR/r36s-padlink-error.log"
  exit 1
fi
cd "$APPDIR" || exit 1
: > "$LOG"

if [ -n "${PADLINK_SUDO+x}" ]; then
  SUDO="$PADLINK_SUDO"
elif [ "$(id -u)" = "0" ]; then
  SUDO=""
elif sudo -n true >/dev/null 2>&1; then
  SUDO="sudo -n"
else
  SUDO=""
fi

TTY=""
if [ -c /dev/tty1 ]; then
  [ -w /dev/tty1 ] || $SUDO chmod 666 /dev/tty1 2>/dev/null
  [ -w /dev/tty1 ] && TTY=/dev/tty1
fi
say() {
  echo "$*" >> "$LOG"
  [ -n "$TTY" ] && echo "$*" > "$TTY"
}
clear_tty() {
  [ -n "$TTY" ] && printf '\033c' > "$TTY"
}

for f in settings.json profiles.json hardware.json; do
  if [ ! -f "$APPDIR/$f" ] && [ -f "$LEGACY_HOME/$f" ]; then
    cp "$LEGACY_HOME/$f" "$APPDIR/$f" && echo "Copied $f from $LEGACY_HOME" >> "$LOG"
  fi
done

has_pygame() { "$PY" -c "import pygame" >/dev/null 2>&1; }
if ! has_pygame; then
  if command -v apt-get >/dev/null 2>&1 && { [ -n "$SUDO" ] || [ "$(id -u)" = "0" ]; }; then
    clear_tty
    say "R36S Pad Link: installing python3-pygame (one time, needs Wi-Fi, 1-3 min)..."
    $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y python3-pygame >> "$LOG" 2>&1 \
      || { $SUDO apt-get update >> "$LOG" 2>&1 && $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y python3-pygame >> "$LOG" 2>&1; }
  fi
  if ! has_pygame; then
    say "R36S Pad Link needs pygame (python3-pygame)."
    say "Connect Wi-Fi and start it again, or install it over SSH:"
    say "  sudo apt update && sudo apt install -y python3-pygame"
    sleep "$ERROR_DELAY"
    clear_tty
    exit 1
  fi
  say "pygame installed."
fi

clear_tty
$SUDO env PADLINK_HOME="$APPDIR" "$PY" "$APPDIR/padlink_main.py" >> "$LOG" 2>&1
status=$?
clear_tty
exit $status
