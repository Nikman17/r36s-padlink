"""Transport abstraction. Only UDP/Wi-Fi is implemented; USB is a future backend."""

import socket


class Transport:
    def open(self):
        raise NotImplementedError

    def close(self):
        pass

    def fileno(self):
        raise NotImplementedError

    def recvfrom(self, size=2048):
        raise NotImplementedError

    def sendto(self, data, addr):
        raise NotImplementedError


class UdpTransport(Transport):
    def __init__(self, port=47999):
        self.port = port
        self.sock = None

    def open(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        try:
            s.setsockopt(socket.IPPROTO_IP, socket.IP_TOS, 0xB8)
        except OSError:
            pass
        s.bind(("", self.port))
        s.setblocking(False)
        self.sock = s
        return s

    def close(self):
        if self.sock:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None

    def fileno(self):
        return self.sock.fileno() if self.sock else -1

    def recvfrom(self, size=2048):
        return self.sock.recvfrom(size)

    def sendto(self, data, addr):
        return self.sock.sendto(data, addr)


class UsbTransport(Transport):
    def __init__(self, *a, **k):
        raise NotImplementedError("USB transport is not implemented yet")
