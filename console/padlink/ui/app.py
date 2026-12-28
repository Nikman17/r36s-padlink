"""pygame UI application: live screen, overlay menu, wizard and system integration."""

import json, os, pygame, time
from .theme import W, H, Fonts
from .live import LiveScreen
from .menu import Menu
from .wizard import Wizard
from .widgets import toast_stack
from ..i18n import tr
from ..model import load_all, save_all
from ..sysinfo import (
    local_ipv4,
    wifi_level,
    battery,
    set_brightness_percent,
    get_brightness,
    set_brightness_raw,
)
from ..httpd import PadLinkHttpd


class PadlinkUI:
    def __init__(self, home, send_core=None, headless_setup=False, loaded=None):
        self.home = home
        self.send_core = send_core or (lambda obj: None)
        self.settings, self.profiles, self.hardware = loaded or load_all(home)
        pygame.init()
        flags = (
            pygame.FULLSCREEN
            if os.environ.get("SDL_VIDEODRIVER") != "dummy"
            and os.environ.get("PADLINK_WINDOWED") != "1"
            else 0
        )
        try:
            self.screen = pygame.display.set_mode((W, H), flags)
        except pygame.error:
            if os.environ.get("SDL_VIDEODRIVER") != "dummy":
                raise
            os.environ["SDL_VIDEODRIVER"] = (
                "offscreen"  # AmberELEC SDL omits dummy but provides offscreen
            )
            pygame.display.quit()
            pygame.display.init()
            self.screen = pygame.display.set_mode((W, H), 0)
        pygame.display.set_caption("R36S Pad Link")
        self.fonts = Fonts()
        self.live = LiveScreen(self.fonts)
        self.snap = {
            "physical": [],
            "virtual": {"buttons": [], "lt": 0, "rt": 0, "lx": 0, "ly": 0, "rx": 0, "ry": 0},
            "link": {"clients": [], "pps": 0},
            "ip": local_ipv4(),
        }
        self.menu = None
        self.wizard = None
        self.toasts = []
        self.running = True
        self.exit_to_es = False
        self.boot = time.monotonic()
        self.last_input = time.monotonic()
        self.screen_sleeping = False
        self.original_brightness, self.brightness_max = get_brightness()
        self.http = PadLinkHttpd(home)
        self.http.set_enabled(self.settings.get("http", True))
        if self.settings.get("brightness") is not None:
            set_brightness_percent(self.settings.get("brightness", 80))
        self.last_draw = 0
        self.needs_draw = True
        self._ip = local_ipv4()
        self._ip_at = 0.0
        self._sysdata = None
        self._sysdata_at = 0.0

    @property
    def profile(self):
        return self.profiles[self.settings.get("active_profile", 1) - 1]

    def lang(self):
        return self.settings.get("language", "en")

    def push_config(self):
        profile = dict(self.profile)
        profile["_slot"] = self.settings.get("active_profile", 1)
        self.send_core({"type": "config", "profile": profile, "hardware": self.hardware})

    def save_push(self):
        save_all(self.home, self.settings, self.profiles, self.hardware)
        self.push_config()

    def toast(self, key, **kw):
        self.toasts.append((tr(self.lang(), key, **kw), time.monotonic()))
        self.needs_draw = True

    def get_ip(self):
        now = time.monotonic()
        if now - self._ip_at > 2.0:
            self._ip = local_ipv4()
            self._ip_at = now
        return self._ip

    def system_data(self):
        now = time.monotonic()
        if self._sysdata is None or now - self._sysdata_at > 1.0:
            cap, status = battery()
            self._sysdata = {
                "ip": self.get_ip(),
                "wifi": wifi_level(),
                "battery": cap,
                "battery_status": status,
            }
            self._sysdata_at = now
        return dict(self._sysdata)

    def menu_changed(self, what="config"):
        if what == "layout":
            self.toast("layout_changed", layout=self.profile.get("layout", ""))
        if what == "kick":
            self.send_core({"type": "kick"})
        elif what == "http":
            self.http.set_enabled(self.settings.get("http", True))
        elif what == "config" or what in ("layout", "brightness"):
            if self.settings.get("brightness") is not None:
                set_brightness_percent(self.settings.get("brightness", 80))
        self.save_push()
        self.needs_draw = True

    def open_menu(self):
        if self.menu is None:
            self.wake_screen()
            self.send_core({"type": "pause", "paused": True})
            self.menu = Menu(
                self.fonts,
                self.settings,
                self.profiles,
                self.hardware,
                self.snap,
                self.menu_changed,
            )
            self.needs_draw = True

    def close_menu(self):
        self.menu = None
        self.send_core({"type": "pause", "paused": False})
        self.needs_draw = True

    def start_wizard(self):
        self.wizard = Wizard(self.fonts, self.hardware, self.home, self.lang())
        self.menu = None
        self.send_core({"type": "pause", "paused": True})
        self.needs_draw = True

    def handle_message(self, msg):
        typ = msg.get("type")
        if typ == "snap":
            self.snap.update(msg)
            self.snap["ip"] = self.get_ip()
            self.snap["uptime"] = self.fmt_uptime()
            self.needs_draw = True
            if self.menu:
                self.menu.snap = self.snap
            if self.wizard:
                try:
                    self.wizard.axes({int(k): int(v) for k, v in (msg.get("raw") or {}).items()})
                except Exception:
                    pass
        elif typ == "edge":
            phys = msg.get("id")
            pressed = bool(msg.get("pressed"))
            if pressed and (phys == "FN" or self.menu or self.wizard):
                self.last_input = time.monotonic()
            if phys == "FN" and pressed:
                self.wake_screen()
            if self.wizard:
                self.wizard.raw_edge(msg.get("code", 0), pressed)
                self.wizard.edge(phys, pressed)
                self.needs_draw = True
            elif self.menu:
                self.menu.handle_edge(phys, pressed)
                self.needs_draw = True
                if self.menu.start_wizard:
                    self.start_wizard()
                elif self.menu.closed == "exit":
                    self.exit_to_es = True
                    self.running = False
                elif self.menu.closed:
                    self.close_menu()
        elif typ == "menu":
            self.open_menu()
        elif typ == "toast":
            self.toast(msg.get("text", "connect"))

    def fmt_uptime(self):
        sec = int(time.monotonic() - self.boot)
        return "%02d:%02d:%02d" % (sec // 3600, (sec // 60) % 60, sec % 60)

    def wake_screen(self):
        if self.screen_sleeping:
            if self.settings.get("brightness") is None and self.original_brightness is not None:
                set_brightness_raw(self.original_brightness)
            else:
                set_brightness_percent(self.settings.get("brightness") or 80)
            self.screen_sleeping = False

    def update_timers(self):
        now = time.monotonic()
        self.toasts = [x for x in self.toasts if now - x[1] < 3.2]
        if self.wizard:
            self.wizard.update(set(self.snap.get("physical", ())))
            if self.wizard.done:
                if not self.wizard.cancelled:
                    self.hardware = self.wizard.hardware
                    self.save_push()
                    self.toast("wizard_saved")
                self.wizard = None
                self.send_core({"type": "pause", "paused": False})
            self.needs_draw = True
        timeout = int(self.settings.get("screen_off", 0) or 0)
        if (
            timeout
            and not self.menu
            and not self.wizard
            and (self.snap.get("link") or {}).get("clients")
            and now - self.last_input > timeout
            and not self.screen_sleeping
        ):
            set_brightness_percent(0)
            self.screen_sleeping = True

    def draw(self):
        sysdata = self.system_data()
        self.live.draw(self.screen, self.snap, self.profile, self.settings, sysdata, self.toasts)
        if self.menu:
            self.menu.draw(self.screen)
        if self.wizard:
            self.wizard.draw(self.screen)
        toast_stack(self.screen, self.fonts, self.toasts)
        pygame.display.flip()
        self.needs_draw = False

    def render_once(self):
        self.update_timers()
        self.draw()

    def read_ui_sock(self, sock, buf):
        while True:
            try:
                data = sock.recv(4096)
            except (BlockingIOError, InterruptedError):
                break
            except OSError:
                self.running = False
                return buf
            if not data:
                self.running = False
                return buf
            buf += data
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            try:
                self.handle_message(json.loads(line.decode("utf-8")))
            except Exception:
                pass
        return buf

    def run(self, core_sock=None, duration=None):
        clock = pygame.time.Clock()
        buf = b""
        start = time.monotonic()
        if core_sock:
            try:
                core_sock.setblocking(False)
            except Exception:
                pass
        self.push_config()
        try:
            while self.running:
                for ev in pygame.event.get():
                    if ev.type == pygame.QUIT:
                        self.running = False
                    elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                        self.open_menu()
                if core_sock:
                    buf = self.read_ui_sock(core_sock, buf)
                self.update_timers()
                # animation/toasts require redraw; otherwise only redraw after state/input changes
                if self.needs_draw or self.toasts or self.wizard:
                    self.draw()
                clock.tick(30)
                if duration and time.monotonic() - start >= duration:
                    break
        finally:
            self.shutdown()

    def shutdown(self):
        try:
            if self.original_brightness is not None:
                set_brightness_raw(self.original_brightness)
        except Exception:
            pass
        try:
            self.send_core({"type": "quit"})
        except Exception:
            pass
        try:
            self.http.stop()
        except Exception:
            pass
        try:
            pygame.quit()
        except Exception:
            pass


def bench(home, frames=120, out=None):
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    app = PadlinkUI(home)
    app.snap.update(
        {
            "physical": ["A", "L1", "DU"],
            "virtual": {
                "buttons": ["A", "LB", "DPAD_UP"],
                "lt": 255,
                "rt": 0,
                "lx": 12000,
                "ly": 9000,
                "rx": -8000,
                "ry": 15000,
            },
            "link": {
                "clients": [{"name": "BENCH-PC", "ip": "127.0.0.1", "rtt_ms": 2.4}],
                "pps": 125.0,
            },
        }
    )
    app.render_once()  # warm font/geometry caches before measuring steady state
    times = []
    for _ in range(int(frames)):
        t = time.perf_counter()
        app.render_once()
        times.append((time.perf_counter() - t) * 1000)
    if out:
        pygame.image.save(app.screen, out)

    # Measure the steady-state redraw policy with an unchanging once-per-second snap.
    static_snap = dict(app.snap)
    static_snap["type"] = "snap"
    app.needs_draw = False
    draws = 0
    original_draw = app.draw

    def counted_draw():
        nonlocal draws
        draws += 1
        original_draw()

    app.draw = counted_draw
    idle_clock = pygame.time.Clock()
    idle_start = time.monotonic()
    next_snap = idle_start + 1.0
    idle_seconds = 3.2
    while time.monotonic() - idle_start < idle_seconds:
        now = time.monotonic()
        if now >= next_snap:
            app.handle_message(dict(static_snap))
            next_snap += 1.0
        app.update_timers()
        if app.needs_draw or app.toasts or app.wizard:
            app.draw()
        idle_clock.tick(30)
    idle_rate = draws / idle_seconds
    app.shutdown()
    avg = sum(times) / len(times)
    mx = max(times)
    print(
        "bench-ui frames=%d avg_ms=%.2f max_ms=%.2f idle_redraws_per_s=%.2f"
        % (len(times), avg, mx, idle_rate)
    )
    return avg, mx, times
