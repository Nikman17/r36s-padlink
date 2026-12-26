# R36S Pad Link

[Українська](README.uk.md)

Turn an R36S handheld into a wireless gamepad for your PC over Wi-Fi. The console does the input reading, mapping, menus and network work; the PC only runs a small receiver that creates a virtual controller.

![R36S Pad Link layouts](docs/screenshots/hero_layouts.png)

## Features

- Three controller layouts:
  - **Xbox**: the PC sees an Xbox 360 controller. Face buttons follow positions: the bottom button is A, as on an Xbox pad.
  - **PlayStation**: the PC sees a DualShock 4 controller. The bottom button is Cross.
  - **Nintendo**: the PC sees an Xbox 360 controller, but buttons follow the letters printed on the R36S: printed A sends A, printed B sends B.
- Live controller screen showing physical presses, stick movement, the exact buttons/axes the PC receives, RTT, Wi-Fi signal and battery state.
- FN-hold menu with Ukrainian and English UI.
- Four independent profiles.
- Per-button remapping, including several physical inputs feeding the same output.
- Configurable FN tap output and turbo at 5, 10, 15 or 20 Hz.
- Stick deadzone, sensitivity, response curve, X/Y inversion, stick swap, D-pad as left stick, and left stick as D-pad.
- On-device calibration wizard for buttons and analog-stick ranges/directions.
- UDP broadcast auto-discovery; no PC-side configuration is needed on a normal home network.
- The console serves the PC receiver at `http://<console-ip>:47980`.
- Low-latency design: input handling runs in a separate process from the pygame UI, controller state is sent immediately when it changes, repeated every 8 ms while input is active, and reduced to a 100 ms keepalive when idle. The console also makes a best-effort attempt to disable Wi-Fi power save.
- Measured on the target Wi-Fi setup: about 3-10 ms RTT, typically around 4 ms.

## Screenshots

The English screenshots use simulated data; no real hostnames or network addresses are shown.

| Live screen | Button remapping | Stick settings |
| --- | --- | --- |
| ![Live Xbox screen](docs/screenshots/live_xbox.png) | ![Buttons menu](docs/screenshots/menu_buttons.png) | ![Sticks menu](docs/screenshots/menu_sticks.png) |

| Waiting screen | Calibration wizard | Ukrainian UI |
| --- | --- | --- |
| ![Waiting screen](docs/screenshots/waiting.png) | ![Calibration wizard](docs/screenshots/wizard.png) | ![Ukrainian live screen](docs/screenshots/uk_live_xbox.png) |

## Requirements

### Console

- R36S handheld.
- PAN4ELEC firmware (AmberELEC-based, kernel 4.4.189, aarch64) is the tested target.
- Other AmberELEC/ArkOS-like firmwares may work but are untested.
- A USB Wi-Fi dongle in the R36S OTG port.
- SSH access for installation.

### PC

- Windows 10/11 x64 with ViGEmBus. The receiver executable bundles the ViGEmBus installer and offers to install it when needed. Windows x64 is the tested laptop side.
- Alternatively, Linux with Python 3, `vgamepad`, and write access to `/dev/uinput`. Linux support is less tested.

USB device/gadget mode is not possible on the tested kernel: the USB controller is host-only, and the only OTG port is already used by the Wi-Fi dongle. Wi-Fi/UDP is therefore the transport.

## Install on the console

### Windows installer

1. Download the newest release zip from [GitHub Releases](https://github.com/Nikman17/r36s-padlink/releases) and extract it.
2. Install PuTTY if it is not already installed. The script expects `plink.exe` and `pscp.exe` under `C:\Program Files\PuTTY`.
3. Run:

```powershell
powershell -ExecutionPolicy Bypass -File .\deploy.ps1 -ConsoleHost <console-ip>
```

The script asks for the console SSH password. If `-HostKey` is omitted, PuTTY asks interactively whether to trust the console host key. For non-interactive use, pass `-Password` and `-HostKey` explicitly.

If you are installing from a git clone rather than the release zip, first copy `PadLinkReceiver.exe` from GitHub Releases into `pc\`. Otherwise the console cannot serve the Windows receiver.

### Manual install from any OS

From the extracted release or repository root:

```sh
ssh root@<console-ip> "rm -rf /tmp/padlink-deploy && mkdir -p /tmp/padlink-deploy/pc"
scp -r console common root@<console-ip>:/tmp/padlink-deploy/
scp pc/PadLinkReceiver.exe pc/padlink_receiver.py root@<console-ip>:/tmp/padlink-deploy/pc/
ssh root@<console-ip> "chmod +x /tmp/padlink-deploy/console/install.sh && sh /tmp/padlink-deploy/console/install.sh"
```

The installer copies the app to `/storage/.config/r36s-padlink`, adds `R36S Pad Link` to EmulationStation Ports, disables the older `r36s-net-gamepad` service if present, and restarts EmulationStation.

## Use on the PC

1. Start **R36S Pad Link** from EmulationStation **Ports**.
2. On the console screen, note the shown IP address and open `http://<console-ip>:47980` in a browser on the PC.
3. Download `PadLinkReceiver.exe` from that page, or directly from GitHub Releases.
4. Run the receiver. It discovers the console automatically and creates the virtual controller.
5. On the first run, install ViGEmBus if the receiver offers it, then start the receiver again.
6. The executable is not code-signed. If Windows SmartScreen warns about it, choose **More info** and then **Run anyway**.
7. If automatic discovery does not work, run:

```powershell
.\PadLinkReceiver.exe --host <console-ip>
```

You can check the virtual controller in Windows with `joy.cpl`.

### Linux receiver

The easiest source setup is a git clone, because `padlink_receiver.py` imports `common/padlink_protocol.py` there. Alternatively download both `padlink_receiver.py` and `padlink_protocol.py` from the console web page into the same directory.

```sh
python3 -m pip install vgamepad
python3 padlink_receiver.py
```

The user running the receiver needs permission to write to `/dev/uinput` (for example through a udev rule or a suitable group). Depending on the distribution, `sudo modprobe uinput` may also be necessary. Linux support is less tested than Windows.

## Controls

- **Hold FN for 0.8 s**: open the menu.
- **Tap FN for less than 0.5 s**: send the configured FN tap output to the PC (Guide by default).
- **Hold SELECT+START for 1.5 s**: fallback way to open the menu.
- **FN in the menu**: close the menu.
- **D-pad up/down**: move through categories or rows.
- **A or D-pad right**: enter a category/item; D-pad left/right changes adjustable values.
- **B**: go back; on the category list it closes the menu.
- **L1/R1**: quickly switch menu categories.
- To return to EmulationStation, choose **Exit**, then confirm **Exit to EmulationStation** with A.

Run **Calibration** once after the first launch. The wizard checks button codes and the real stick ranges/directions, including the Y-axis sign.

## Troubleshooting

- Make sure the PC and R36S are on the same Wi-Fi network.
- Disable VPN software while connecting; some VPN clients block local-network broadcasts.
- Check whether the router's guest network or client isolation blocks device-to-device traffic.
- Use `PadLinkReceiver.exe --host <console-ip>` if UDP broadcast discovery is unreliable.
- Check `joy.cpl` on Windows to confirm that the virtual controller exists and reacts.
- The console app log is `/storage/.config/r36s-padlink/app.log`.
- If the virtual controller is not created on Windows, reinstall or repair ViGEmBus and run the receiver again.

## Files on the console

The app directory is `/storage/.config/r36s-padlink/`:

- `settings.json` — language, active profile, brightness/screen-off and HTTP settings.
- `profiles.json` — the four profiles, layouts, mappings, turbo and stick settings.
- `hardware.json` — button/axis codes and calibration results.
- `padlink_main.py`, `padlink/`, `common/` — the application.
- `pc/` — the small web page and receiver files served on port 47980.
- `uninstall.sh` — uninstaller.
- `app.log` — launcher output.

## Uninstall

Run this on the console:

```sh
sh /storage/.config/r36s-padlink/uninstall.sh
```

It removes the app and its Ports entry and restarts EmulationStation. If the older `r36s-net-gamepad` service still exists, the uninstaller tries to re-enable it, reversing what the installer disabled.

## How it works

- `padlink_main.py` starts a pygame-free input/network core before the UI process. On the console the core is forked as a separate process; it reads the R36S evdev device directly and optionally grabs it.
- The mapper converts physical buttons and stick axes into the selected virtual layout, including turbo and stick processing.
- UDP port **47999** carries protocol version 2: JSON control packets for discovery and connection management, compact binary STATE packets for controller input, and PING/PONG packets for RTT measurement.
- The receiver broadcasts DISCOVER, the console answers ANNOUNCE, the receiver sends HELLO, and the console answers WELCOME with the active controller type/layout.
- The receiver uses `vgamepad` to create either a virtual Xbox 360 controller or a virtual DualShock 4 controller and applies the newest in-order STATE packet.
- HTTP port **47980** is a small file server for the receiver download.
- USB gadget mode would require kernel/device support this R36S setup does not have, so the current transport is Wi-Fi only.

## Development

From the repository root:

```sh
python -m unittest discover -s tests -v
python -m compileall -q console common pc tests tools
```

The UI tests and preview renderers need pygame. On a development machine, install pygame-ce if it is not already available.

Build the Windows receiver on Windows:

```powershell
pc\build_exe.bat
```

The build installs `pc/requirements-build.txt`, runs PyInstaller, and produces `pc\PadLinkReceiver.exe`. The executable is intentionally gitignored and should be attached to GitHub Releases.

Regenerate screenshots:

```sh
python tests/generate_previews.py
python tools/render_reddit.py
```

Generated `previews/` and `reddit/` directories are gitignored. Copy selected images into `docs/screenshots/` when updating documentation.

Deploy to a development console:

```powershell
powershell -ExecutionPolicy Bypass -File .\deploy.ps1 -ConsoleHost <console-ip>
```

`deploy.local.ps1` is a gitignored personal wrapper for the maintainer's own console address/password/host key; create a similar local wrapper if useful, but do not commit it.

## Roadmap

- Wired USB transport. The tested PAN4ELEC kernel is USB host-only and the only OTG port is occupied by the Wi-Fi dongle, so plausible routes are a small USB bridge such as a Raspberry Pi Pico adapter or a custom kernel with working gadget support.

## License and credits

R36S Pad Link is released under the [MIT License](LICENSE).

Thanks to the authors of pygame, vgamepad, ViGEmBus and the Liberation fonts. The Liberation font copies in `tools/fonts/` are licensed under the SIL Open Font License 1.1; see `tools/fonts/OFL.txt`.

This project is not affiliated with Microsoft, Sony or Nintendo. Xbox, PlayStation, DualShock, Nintendo and related names are trademarks of their respective owners.
