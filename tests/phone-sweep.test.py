"""Checks the phone's no-broadcast PS5 search with a simulated Wi-Fi network."""
import pathlib, socket as real_socket, sys, types, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "server"), str(ROOT / "mobile/src")]
from leonida import phone_server as ps

PS5 = "192.168.1.50"
REPLY = (b"HTTP/1.1 200 Ok\nhost-type:PS5\nhost-name:Living Room PS5\n"
         b"system-version:09400004\nhost-request-port:997\n")

class FakeSocket:
    sent = []
    def __init__(self, *a, **k): self.inbox = []; self.timeout = None
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def connect(self, addr): self.peer = addr
    def getsockname(self): return ("192.168.1.23", 50000)
    def settimeout(self, t): self.timeout = t
    def sendto(self, data, addr):
        FakeSocket.sent.append(addr)
        if addr == (PS5, 1006) and data.startswith(b"SRCH"):
            self.inbox.append((REPLY, (PS5, 1006)))
        if addr == ("192.168.1.77", 1006):  # a device that is not a PS5
            self.inbox.append((b"HTTP/1.1 200 Ok\nhost-type:PS4\nsystem-version:09400004\n", addr))
    def recvfrom(self, n):
        if self.inbox: return self.inbox.pop(0)
        raise real_socket.timeout()

class SweepTest(unittest.TestCase):
    def setUp(self):
        FakeSocket.sent = []
        self.saved = ps.socket
        ps.socket = types.SimpleNamespace(socket=FakeSocket, AF_INET=2, SOCK_DGRAM=2, timeout=real_socket.timeout)
    def tearDown(self): ps.socket = self.saved

    def test_finds_ps5_on_phone_subnet(self):
        found = ps.sweep(wait=0.2)
        self.assertEqual([c["ip"] for c in found], [PS5])
        self.assertEqual(found[0]["name"], "Living Room PS5")
        targets = {a for a, _ in FakeSocket.sent}
        self.assertNotIn("192.168.1.23", targets)          # never asks itself
        self.assertTrue(all(t.startswith("192.168.1.") for t in targets))
        self.assertEqual(len(targets), 253)                 # .1-.254 minus own

    def test_phone_ip_must_be_private(self):
        FakeSocket.getsockname = lambda self: ("8.8.8.8", 1)
        try:
            with self.assertRaises(ps.desktop.TransferError):
                ps.phone_ip()
        finally:
            FakeSocket.getsockname = lambda self: ("192.168.1.23", 50000)

if __name__ == "__main__":
    unittest.main()
