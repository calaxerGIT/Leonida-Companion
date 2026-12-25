"""Private in-app HTTP transport for the existing interface. Never binds Wi-Fi."""
import hmac, json, pathlib, secrets, threading, urllib.parse
import garlic_bridge as bridge
import ps5_transfer as desktop
from . import phone_transfer

PORT = 18765  # Stable WebView origin preserves the existing local progress storage.

def start(app_root, open_url, allow_broadcast=False, port=PORT):
    bridge.APP = pathlib.Path(app_root)
    desktop.ready = phone_transfer.ready
    desktop.Transfer = phone_transfer.Transfer
    original_discover = desktop.discover
    def discover(ip=None):
        if ip is None and not allow_broadcast:
            raise desktop.TransferError("Enter the PS5 IPv4 address and tap Check IP. Automatic discovery needs the iOS multicast entitlement.")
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
                    return self.send_json(200,{"native":True,"broadcast":allow_broadcast,"engine":desktop.ready()})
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
