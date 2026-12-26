"""Best-effort Linux/system information helpers; every failure is non-fatal."""

import os, subprocess, time


def run(cmd):
    try:
        return (
            subprocess.run(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1
            ).returncode
            == 0
        )
    except Exception:
        return False


def power_save_off(iface="wlan0"):
    try:
        return run(["iw", "dev", iface, "set", "power_save", "off"])
    except Exception:
        return False


def local_ipv4():
    import socket

    best = ""
    try:
        host = socket.gethostname()
        for fam, _, _, _, addr in socket.getaddrinfo(host, None, socket.AF_INET):
            ip = addr[0]
            if not ip.startswith("127.") and ":" not in ip:
                best = ip
                break
    except Exception:
        pass
    if not best:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            best = s.getsockname()[0]
            s.close()
        except Exception:
            best = "0.0.0.0"
    return best


def wifi_level(path="/proc/net/wireless"):
    try:
        lines = open(path).read().splitlines()
        if len(lines) >= 3:
            parts = lines[-1].split()
            return max(0, min(4, int(round((float(parts[2].rstrip(".")) + 100) / 12.5))))
    except Exception:
        pass
    return 0


def battery():
    base = "/sys/class/power_supply/battery"
    try:
        cap = int(open(os.path.join(base, "capacity")).read().strip())
        status = open(os.path.join(base, "status")).read().strip()
        return cap, status
    except Exception:
        return None, ""


def backlight_paths():
    base = "/sys/class/backlight/backlight"
    return os.path.join(base, "brightness"), os.path.join(base, "max_brightness")


def set_brightness_percent(pct):
    try:
        bp, mp = backlight_paths()
        mx = int(open(mp).read().strip() or 160)
        val = max(0, min(mx, int(round(mx * int(pct) / 100.0))))
        with open(bp, "w") as f:
            f.write(str(val))
        return True
    except Exception:
        return False


def get_brightness():
    try:
        bp, mp = backlight_paths()
        return int(open(bp).read().strip()), int(open(mp).read().strip() or 160)
    except Exception:
        return None, 160


def set_brightness_raw(value):
    try:
        bp, _mp = backlight_paths()
        with open(bp, "w") as f:
            f.write(str(int(value)))
        return True
    except Exception:
        return False


def get_governor(cpu=0):
    p = "/sys/devices/system/cpu/cpu%d/cpufreq/scaling_governor" % cpu
    try:
        return open(p).read().strip()
    except Exception:
        return ""


def set_governor(value, cpu=0):
    p = "/sys/devices/system/cpu/cpu%d/cpufreq/scaling_governor" % cpu
    try:
        with open(p, "w") as f:
            f.write(value)
        return True
    except Exception:
        return False


def monotonic_us():
    return int(time.monotonic() * 1000000)
