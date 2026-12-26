"""Small HTTP server for the PC client directory."""

import functools, os, threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass


class PadLinkHttpd:
    def __init__(self, home, port=47980):
        self.home = home
        self.port = port
        self.server = None
        self.thread = None

    def start(self):
        if self.server:
            return True
        root = os.path.join(self.home, "pc")
        os.makedirs(root, exist_ok=True)
        try:
            handler = functools.partial(QuietHandler, directory=root)
            self.server = ThreadingHTTPServer(("", self.port), handler)
            self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
            self.thread.start()
            return True
        except Exception:
            self.server = None
            return False

    def stop(self):
        if self.server:
            try:
                self.server.shutdown()
                self.server.server_close()
            except Exception:
                pass
        self.server = None

    def set_enabled(self, on):
        return self.start() if on else (self.stop() or True)
