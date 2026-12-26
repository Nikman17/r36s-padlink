#!/bin/sh
set -e
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/.." && pwd)"
dest="/storage/.config/r36s-padlink"
ports="/storage/roms/ports"
mkdir -p "$dest/pc"
cp "$here/padlink_main.py" "$dest/padlink_main.py"
cp "$here/uninstall.sh" "$dest/uninstall.sh" 2>/dev/null || true
rm -rf "$dest/padlink" "$dest/common"
cp -R "$here/padlink" "$dest/padlink"
cp -R "$root/common" "$dest/common"
find "$dest" -type d -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || true
cp "$here/R36S Pad Link.sh" "$ports/R36S Pad Link.sh"
chmod 755 "$ports/R36S Pad Link.sh"
cp "$root/pc/padlink_receiver.py" "$dest/pc/padlink_receiver.py" 2>/dev/null || true
cp "$root/common/padlink_protocol.py" "$dest/pc/padlink_protocol.py" 2>/dev/null || true
[ -f "$root/pc/PadLinkReceiver.exe" ] && cp "$root/pc/PadLinkReceiver.exe" "$dest/pc/PadLinkReceiver.exe" || true
cat > "$dest/pc/index.html" <<'HTML'
<!doctype html><meta charset="utf-8"><title>R36S Pad Link</title>
<style>body{font-family:sans-serif;background:#10151d;color:#eef;margin:40px;line-height:1.5;max-width:820px}a{color:#58aaff}h2{margin-top:28px}.box{border:1px solid #334;border-radius:10px;padding:14px 18px;margin:14px 0}</style>
<h1>R36S Pad Link</h1>
<div class="box"><h2>Українська</h2>
<p><b>Windows:</b> <a href="PadLinkReceiver.exe">завантажити PadLinkReceiver.exe</a>. Приймач сам знаходить консоль у Wi-Fi мережі. Для Windows потрібен драйвер ViGEmBus; програма може запропонувати встановити його автоматично.</p>
<p><b>Linux / джерело:</b> <a href="padlink_receiver.py">завантажити padlink_receiver.py</a> і <a href="padlink_protocol.py">padlink_protocol.py</a> в один каталог, встановити <code>vgamepad</code> і запустити файл через Python.</p>
<p>Якщо консоль не знаходиться, вимкніть VPN/NordLayer, перевірте, що ПК і R36S у одній Wi-Fi мережі, та що гостьова мережа не ізолює пристрої.</p></div>
<div class="box"><h2>English</h2>
<p><b>Windows:</b> <a href="PadLinkReceiver.exe">download PadLinkReceiver.exe</a>. The receiver automatically discovers this console on Wi-Fi. Windows requires the ViGEmBus driver; the receiver can offer to install it.</p>
<p><b>Linux / source:</b> <a href="padlink_receiver.py">download padlink_receiver.py</a> and <a href="padlink_protocol.py">padlink_protocol.py</a> into the same directory, install <code>vgamepad</code>, then run it with Python.</p>
<p>If discovery fails, disable VPN/NordLayer, make sure the PC and R36S are on the same Wi-Fi network, and check guest-network isolation.</p></div>
HTML
systemctl disable --now r36s-net-gamepad.service 2>/dev/null || true
systemctl restart emustation.service 2>/dev/null || true
echo "Installed R36S Pad Link to $dest"
