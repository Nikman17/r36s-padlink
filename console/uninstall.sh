#!/bin/sh
rm -f "/storage/roms/ports/R36S Pad Link.sh"
rm -rf /storage/.config/r36s-padlink
if [ -f /etc/systemd/system/r36s-net-gamepad.service ] || systemctl cat r36s-net-gamepad.service >/dev/null 2>&1; then
  systemctl enable --now r36s-net-gamepad.service 2>/dev/null || true
fi
systemctl restart emustation.service 2>/dev/null || true
echo "R36S Pad Link uninstalled"
