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
- FN-hold menu with English (default) and Ukrainian UI.
- Four independent profiles.
- Per-button remapping, including several physical inputs feeding the same output.
- Configurable FN tap output and turbo at 5, 10, 15 or 20 Hz.
- Stick deadzone, sensitivity, response curve, X/Y inversion, stick swap, D-pad as left stick, and left stick as D-pad.
- On-device calibration wizard for buttons and analog-stick ranges/directions.
- UDP broadcast auto-discovery; no PC-side configuration is needed on a normal home network.
- The console serves the PC receiver at `http://<console-ip>:47980`.
- Receivers for Windows (tested) and Linux, plus a community-made [Android receiver](#android-receiver-community-build).
- Low-latency design: input handling runs in a separate process from the pygame UI, controller state is sent immediately when it changes, repeated every 8 ms while input is active, and reduced to a 100 ms keepalive when idle. The console also makes a best-effort attempt to disable Wi-Fi power save.
- Measured on the target Wi-Fi setup: about 3-10 ms RTT, typically around 4 ms; a community report on dArkOS measured 1-3 ms.

## Screenshots

The English screenshots use simulated data; no real hostnames or network addresses are shown.

| Live screen | Button remapping | Stick settings |
| --- | --- | --- |
| ![Live Xbox screen](docs/screenshots/live_xbox.png) | ![Buttons menu](docs/screenshots/menu_buttons.png) | ![Sticks menu](docs/screenshots/menu_sticks.png) |

| Waiting screen | Calibration wizard | Ukrainian UI |
| --- | --- | --- |
| ![Waiting screen](docs/screenshots/waiting.png) | ![Calibration wizard](docs/screenshots/wizard.png) | ![Ukrainian live screen](docs/screenshots/uk_live_xbox.png) |

## Quick install (SD card, no SSH)

1. Download `R36S-PadLink-v<ver>.zip` from [GitHub Releases](https://github.com/Nikman17/r36s-padlink/releases) and extract it.
2. Power off the R36S, put the SD card that holds your games into the PC, open the games partition and copy **both** items from the zip's `ports` folder — the `R36S Pad Link.sh` script and the `r36s-padlink` folder — into the card's `ports` folder:
   - **AmberELEC / PAN4ELEC**: `roms/ports` on the games partition (`/storage/roms/ports` on the console).
   - **dArkOS**: `ports` on the EASYROMS partition (`/roms/ports`, or `/roms2/ports` if you use a second SD card).
3. Put the card back, boot the R36S, and connect Wi-Fi in EmulationStation's network settings.
4. Start **R36S Pad Link** from **Ports**. On dArkOS the first start installs `python3-pygame` over Wi-Fi automatically (1-3 minutes, a message is shown on the screen); if you prefer, you can install it yourself over SSH first: `sudo apt update && sudo apt install -y python3-pygame`.
5. On the PC, download `PadLinkReceiver.exe` from GitHub Releases or from `http://<console-ip>:47980` and run it.

## Requirements

### Console

- R36S handheld.
- PAN4ELEC firmware (AmberELEC-based, kernel 4.4.189, aarch64) is the maintainer-tested target; dArkOS is community-tested on an R36S-V12 2023-08-18 Panel 0 (1-3 ms RTT). Other AmberELEC/ArkOS-family firmwares may work.
- Python 3 with pygame (preinstalled on PAN4ELEC; installed automatically on the first start on dArkOS).
- A USB Wi-Fi dongle in the R36S OTG port.
- SSH access only if you choose the alternative SSH installation or want developer access.

### PC

- Windows 10/11 x64 with ViGEmBus. The receiver executable bundles the ViGEmBus installer and offers to install it when needed. Windows x64 is the tested laptop side.
- Alternatively, Linux with Python 3, `vgamepad`, and write access to `/dev/uinput`. Linux support is less tested.
- Android 8.0+ with [Shizuku](https://shizuku.rikka.app/) can use the community [Android receiver](#android-receiver-community-build).

USB device/gadget mode is not possible on the tested kernel: the USB controller is host-only, and the only OTG port is already used by the Wi-Fi dongle. Wi-Fi/UDP is therefore the transport.

## Install over SSH (alternative)

Extract `R36S-PadLink-v<ver>.zip` and copy the contents of its `ports` folder to the console:

```sh
# AmberELEC / PAN4ELEC
scp -r ports/* root@<console-ip>:/storage/roms/ports/

# dArkOS
scp -r ports/* ark@<console-ip>:/roms/ports/
```

No installation step is needed. EmulationStation only rescans Ports on start, so restart it once to see **R36S Pad Link**: `systemctl restart emustation` on AmberELEC/PAN4ELEC, `sudo systemctl restart emulationstation` on dArkOS (or just reboot).

## Update

Copy the files over again from the newer release. `settings.json`, `profiles.json` and `hardware.json` inside `r36s-padlink/` are not part of the zip, so your settings are kept.

Coming from v1.0.0: overwrite the old `R36S Pad Link.sh` as well. On the first start your settings are copied from `/storage/.config/r36s-padlink` automatically, after which that old folder can be deleted (`rm -rf /storage/.config/r36s-padlink`).

## Uninstall

Delete `R36S Pad Link.sh` and the `r36s-padlink` folder from the card's `ports` folder.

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

### Android receiver (community build)

`PadLinkReceiver-Android.apk` on [GitHub Releases](https://github.com/Nikman17/r36s-padlink/releases) was made by [u/Sweet_Shoulder6633](https://www.reddit.com/user/Sweet_Shoulder6633/) and is shared here with thanks. It turns an Android phone or tablet into the receiver: the console's input shows up on Android as a generic gamepad named "PadLink Gamepad", so it works in Android games and emulators that support controllers.

It needs Android 8.0 or newer and [Shizuku](https://shizuku.rikka.app/), which gives the app the shell-level access needed to create a virtual gamepad without root.

1. Install Shizuku from Google Play or its [GitHub releases](https://github.com/RikkaApps/Shizuku/releases) and start it: via Wireless debugging on Android 11+, via `adb` from a PC on Android 10 and older, or directly on a rooted device (see the [Shizuku guide](https://shizuku.rikka.app/guide/setup/)). Without root, Shizuku has to be started again after every reboot.
2. Install `PadLinkReceiver-Android.apk`; allow installing apps from unknown sources if Android asks.
3. Put the Android device on the same Wi-Fi network as the R36S and start **R36S Pad Link** on the console.
4. Open **PadLink Receiver**, leave the IP field empty for auto-discovery (or type the console IP), tap **Start** and allow the Shizuku permission.
5. When the status shows "Connected", switch to your game. A notification stays while the receiver runs; stop it with **Stop** in the app or in the notification.

Android always sees a generic gamepad, so the PlayStation layout does not create a DualShock 4 there; the console's button mapping still applies. The APK is built and signed by its author, not by this project; its SHA-256 is listed in `SHA256SUMS.txt` on the release page.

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
- The console app log is `ports/r36s-padlink/app.log`; it is readable from the PC via the SD card.
- If the virtual controller is not created on Windows, reinstall or repair ViGEmBus and run the receiver again.

## Files on the console

The app directory is `ports/r36s-padlink/` inside the firmware's ports folder (`/storage/roms/ports` on AmberELEC/PAN4ELEC, `/roms/ports` on dArkOS), so it is also readable from the PC via the SD card:

- `settings.json` — language, active profile, brightness/screen-off and HTTP settings.
- `profiles.json` — the four profiles, layouts, mappings, turbo and stick settings.
- `hardware.json` — button/axis codes and calibration results.
- `padlink_main.py`, `padlink/`, `common/` — the application.
- `fonts/` — the bundled Liberation fonts.
- `pc/` — the small web page and receiver files served on port 47980.
- `app.log` — launcher output.

## How it works

- The `R36S Pad Link.sh` launcher finds its own folder next to the `r36s-padlink` directory, so it needs no installation. On the first start it copies v1.0 settings from `/storage/.config/r36s-padlink` once; if pygame is missing on a Debian-based firmware it installs `python3-pygame` via apt; it runs the app through passwordless sudo when available (for example on dArkOS) and otherwise as the current user — AmberELEC already runs ports as root.
- `padlink_main.py` starts a pygame-free input/network core before the UI process. On the console the core is forked as a separate process; it reads the R36S evdev device directly and optionally grabs it.
- The mapper converts physical buttons and stick axes into the selected virtual layout, including turbo and stick processing.
- UDP port **47999** carries protocol version 2: JSON control packets for discovery and connection management, compact binary STATE packets for controller input, and PING/PONG packets for RTT measurement.
- The receiver broadcasts DISCOVER, the console answers ANNOUNCE, the receiver sends HELLO, and the console answers WELCOME with the active controller type/layout.
- The receiver uses `vgamepad` to create either a virtual Xbox 360 controller or a virtual DualShock 4 controller and applies the newest in-order STATE packet.
- The community Android receiver speaks the same protocol and creates its gamepad through Linux `/dev/uhid`, in a helper process that Shizuku starts with shell permissions.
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

Build the release artifacts after `pc\PadLinkReceiver.exe` exists:

```sh
python tools/build_release.py
```

The script writes the portable-port zip, the same tree unpacked to `dist-release/ports/`, a copy of the receiver, and `SHA256SUMS.txt` to the gitignored `dist-release/` directory.

Deploy directly from a clone to a development console:

```powershell
powershell -ExecutionPolicy Bypass -File .\deploy.ps1 -ConsoleHost <console-ip>
# dArkOS:
powershell -ExecutionPolicy Bypass -File .\deploy.ps1 -ConsoleHost <console-ip> -User ark -PortsDir /roms/ports
```

This developer deploy also needs `PadLinkReceiver.exe` in `pc/`.

`deploy.local.ps1` is a gitignored personal wrapper for the maintainer's own console address/password/host key; create a similar local wrapper if useful, but do not commit it.

## Roadmap

- Wired USB transport. The tested PAN4ELEC kernel is USB host-only and the only OTG port is occupied by the Wi-Fi dongle, so plausible routes are a small USB bridge such as a Raspberry Pi Pico adapter or a custom kernel with working gadget support.
- An official Android receiver, building on the community APK.

## License and credits

R36S Pad Link is released under the [MIT License](LICENSE).

Thanks to the authors of pygame, vgamepad, ViGEmBus and the Liberation fonts. Thanks to [u/Sweet_Shoulder6633](https://www.reddit.com/user/Sweet_Shoulder6633/) for dArkOS support and testing and for the Android receiver, and to the r/R36S community for feedback. The Liberation font copies in `tools/fonts/` are licensed under the SIL Open Font License 1.1; see `tools/fonts/OFL.txt`.

This project is not affiliated with Microsoft, Sony or Nintendo. Xbox, PlayStation, DualShock, Nintendo and related names are trademarks of their respective owners.
