#!/bin/bash
# R36S Pad Link - network gamepad (EmulationStation > Ports)
APPDIR="/storage/.config/r36s-padlink"
cd "$APPDIR" || exit 1
/usr/bin/python3 "$APPDIR/padlink_main.py" > "$APPDIR/app.log" 2>&1
