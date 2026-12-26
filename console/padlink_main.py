#!/usr/bin/env python3
"""R36S Pad Link console entry point."""
import argparse, os, socket, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in (ROOT, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)


def parse():
    ap = argparse.ArgumentParser()
    ap.add_argument("--headless", action="store_true")
    ap.add_argument("--no-grab", action="store_true")
    ap.add_argument("--duration", type=float)
    ap.add_argument("--bench-ui", type=int)
    ap.add_argument("--device")
    return ap.parse_args()


def home():
    return os.environ.get("PADLINK_HOME", "/storage/.config/r36s-padlink")


def open_input(device):
    from padlink.hw import find_gamepad_device

    return os.open(device or find_gamepad_device(), os.O_RDONLY | os.O_NONBLOCK)


def run_core_fd(input_fd, core_end, settings, profiles, hardware, no_grab):
    from padlink.core import Core

    active = settings.get("active_profile", 1)
    profile = dict(profiles[active - 1])
    profile["_slot"] = active
    core = Core(
        input_fd,
        core_end,
        profile,
        hardware,
        grab=not no_grab,
        perf=settings.get("perf", True),
    )
    core.run()


def main():
    args = parse()
    if args.bench_ui:
        from padlink.ui.app import bench

        bench(home(), args.bench_ui)
        return 0
    from padlink.model import load_all

    settings, profiles, hardware = load_all(home())
    input_fd = open_input(args.device)
    try:
        from padlink.hw import read_axis_ranges

        for axis, r in read_axis_ranges(input_fd).items():
            cur = hardware.setdefault("ranges", {}).setdefault(axis, {})
            sign = cur.get("sign", 1)
            cur.update(r)
            cur["sign"] = sign
    except Exception:
        pass
    if args.headless:
        import threading

        a, b = socket.socketpair()

        def drain():
            try:
                while a.recv(4096):
                    pass
            except OSError:
                pass

        d = threading.Thread(target=drain, daemon=True)
        d.start()
        t = threading.Thread(
            target=run_core_fd,
            args=(input_fd, b, settings, profiles, hardware, args.no_grab),
            daemon=True,
        )
        t.start()
        try:
            if args.duration:
                time.sleep(args.duration)
            else:
                while t.is_alive():
                    time.sleep(0.2)
        except KeyboardInterrupt:
            pass
        try:
            a.close()
        except Exception:
            pass
        t.join(2)
        try:
            b.close()
        except Exception:
            pass
        return 0
    app_end, core_end = socket.socketpair()
    pid = os.fork() if hasattr(os, "fork") else None
    if pid == 0:
        try:
            app_end.close()
        except Exception:
            pass
        run_core_fd(input_fd, core_end, settings, profiles, hardware, args.no_grab)
        os._exit(0)
    if pid is not None:
        try:
            core_end.close()
        except Exception:
            pass
    # pygame is imported only in the parent, after the core process exists.
    if pid is None:
        import threading

        threading.Thread(
            target=run_core_fd,
            args=(input_fd, core_end, settings, profiles, hardware, args.no_grab),
            daemon=True,
        ).start()
    from padlink.ui.app import PadlinkUI

    ui = PadlinkUI(
        home(), send_core=lambda obj: _send(app_end, obj), loaded=(settings, profiles, hardware)
    )
    try:
        ui.run(app_end, duration=args.duration)
    finally:
        try:
            app_end.close()
        except Exception:
            pass
        if pid:
            try:
                os.waitpid(pid, os.WNOHANG)
            except Exception:
                pass
    return 0


def _send(sock, obj):
    import json

    try:
        sock.sendall((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))
    except Exception:
        pass


if __name__ == "__main__":
    raise SystemExit(main())
