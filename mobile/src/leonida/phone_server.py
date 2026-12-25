"""Private in-app HTTP transport for the existing interface. Never binds Wi-Fi."""
import hmac, ipaddress, json, pathlib, secrets, socket, threading, time, urllib.parse
import garlic_bridge as bridge
import ps5_transfer as desktop
from . import phone_transfer

PORT = 18765  # Stable WebView origin preserves the existing local progress storage.
SRCH = b"SRCH * HTTP/1.1\ndevice-discovery-protocol-version:00030000\n"

def phone_ip():
    """The phone's own Wi-Fi address. connect() on UDP sends nothing."""
    for probe in ("192.168.1.1", "10.0.0.1", "172.16.0.1"):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect((probe, 9))
                ip = s.getsockname()[0]
            return desktop.lan_ip(ip)
        except (OSError, desktop.TransferError):
            continue
    raise desktop.TransferError("Join the same Wi-Fi as your PS5, then scan again.")

def sweep(own=None, wait=3.0):
    """Find a PS5 without broadcast: ask every address on the phone's /24 directly.
    Unicast needs only Local Network permission, not Apple's multicast entitlement."""
    own = own or phone_ip()
    net = ipaddress.IPv4Network(own + "/24", strict=False)
    found = {}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        for round_ in range(2):  # second pass catches replies lost to the permission prompt
            for host in net.hosts():
                target = str(host)
                if target == own:
                    continue
                try:
                    s.sendto(SRCH, (target, 1006))
                except OSError:
                    time.sleep(0.01)
                if int(host) % 32 == 0:
                    time.sleep(0.005)
            end = time.monotonic() + wait / 2
            while time.monotonic() < end and len(found) < 16:
                s.settimeout(max(0.05, end - time.monotonic()))
                try:
                    data, addr = s.recvfrom(8192)
                except (socket.timeout, OSError):
                    break
                row = desktop.response_info(data, addr[0])
                if row:
                    found[row["ip"]] = row
            if found:
                break
    return list(found.values())

def start(app_root, open_url, allow_broadcast=False, port=PORT):
    bridge.APP = pathlib.Path(app_root)
    desktop.ready = phone_transfer.ready
    desktop.Transfer = phone_transfer.Transfer
    original_discover = desktop.discover
    def discover(ip=None):
        if ip is None and not allow_broadcast:
            return sweep()
        return original_discover(ip)
    desktop.discover = discover
    token = secrets.token_urlsafe(32)
    class PhoneHandler(bridge.Handler):
        def allowed(self):
            super().allowed()
            if not hmac.compare_digest(self.headers.get("X-Leonida-Native",""), token):
                raise bridge.BridgeError("Open the installed Leonida app to access phone networking.",403)
        def api(self,method,path):
            if method == "GET" and path == "native/status":
                try:
                    self.allowed()
                    return self.send_json(200,{"native":True,"broadcast":True,"scan":"broadcast" if allow_broadcast else "sweep","engine":desktop.ready()})
                except bridge.BridgeError as e: return self.send_json(e.status,{"error":str(e)})
            if method == "POST" and path == "native/open":
                try:
                    self.allowed()
                    value = json.loads(self.read_body(4096)).get("url","")
                    url = urllib.parse.urlsplit(value)
                    if url.scheme != "https" or url.hostname not in bridge.TRUSTED or url.port not in (None,443) or url.username or url.password:
                        raise bridge.BridgeError("Only official GarlicSaves links are supported.")
                    open_url(url.geturl())
                    return self.send_json(200,{"status":"opened"})
                except (ValueError,TypeError,AttributeError):
                    return self.send_json(400,{"error":"Invalid authorization link."})
                except bridge.BridgeError as e: return self.send_json(e.status,{"error":str(e)})
            return super().api(method,path)
    srv = bridge.LocalServer(("127.0.0.1",port),PhoneHandler)
    srv.allowed_hosts = {f"127.0.0.1:{srv.server_port}"}
    srv.tls = False; srv.bridge_code = None; srv.failed_codes = 0; srv.export_dir = None
    threading.Thread(target=srv.serve_forever,daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_port}/?native={token}"
