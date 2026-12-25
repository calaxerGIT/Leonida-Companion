"""In-process, read-only transfer adapter for the pinned GarlicTransfer download engine.

The engine is installed at build time. No on-phone Python setup or subprocess.
"""
import json, pathlib, queue, socket, sys, tempfile, threading, types
import ps5_transfer as base
from ps5_worker import derive

LIMIT = base.LIMIT
PIN = "862ce6740520e319e2414f4bd60d872024d9d35d"
ENGINE = pathlib.Path(__file__).resolve().parent / "engine"
STOP = object()

def ready():
    try:
        if (ENGINE / "REVISION").read_text().strip() != PIN:
            return False
        from poc import dt_backend, dt_download, dt_layout
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        return all(callable(x) for x in (dt_backend.download, dt_backend.download_entry,
                   dt_layout.existing_payload, dt_download.derive_with_oracle, AESGCM))
    except (ImportError, OSError, AttributeError):
        return False

class ManagedSockets:
    """Module-local socket facade; close only sockets owned by this transfer."""
    def __init__(self, stopped):
        self.stopped = stopped
        self.lock = threading.Lock()
        self.sockets = set()
    def __getattr__(self, key):
        return getattr(socket, key)
    def remember(self, sock):
        with self.lock:
            if self.stopped.is_set():
                sock.close()
                raise OSError("Transfer cancelled")
            self.sockets.add(sock)
        return sock
    def socket(self, *args, **kwargs):
        return self.remember(socket.socket(*args, **kwargs))
    def create_connection(self, *args, **kwargs):
        if self.stopped.is_set():
            raise OSError("Transfer cancelled")
        return self.remember(socket.create_connection(*args, **kwargs))
    def close(self):
        with self.lock:
            for sock in self.sockets:
                try: sock.shutdown(socket.SHUT_RDWR)
                except OSError: pass
                try: sock.close()
                except OSError: pass
            self.sockets.clear()

class Transfer(base.Transfer):
    def __init__(self, auth, ip, account):
        if not ready():
            raise base.TransferError("The phone transfer engine was not packaged correctly.")
        self.lock = threading.RLock()
        self.state = "connecting"
        self.message = "Opening PS5 Data Transfer from your phone"
        self.entries, self.pairs, self.downloaded = {}, {}, set()
        self.progress, self.ppr_error = None, False
        self.closed, self.acquired = False, False
        self.commands = queue.Queue()
        self.stopped = threading.Event()
        self.sockets = ManagedSockets(self.stopped)
        if not base.ACTIVE.acquire(False):
            raise base.TransferError("A transfer is still closing. Try again shortly.")
        self.acquired = True
        try:
            self.temp = tempfile.TemporaryDirectory(prefix="leonida-ps5-")
            self.root = pathlib.Path(self.temp.name)
            opts = {"clientHost":base.lan_ip(ip), "accountId":account,
                    "output":str(self.root), "oracleHost":"127.0.0.1", "oraclePort":0,
                    "interface":"", "preferIpv6":False, "waitForSelection":True}
            self.timer = threading.Timer(900, self.cancel)
            self.timer.daemon = True
            self.worker = threading.Thread(target=self.run, args=(dict(auth),opts), daemon=True)
            self.timer.start()
            self.worker.start()
        except Exception:
            if hasattr(self,"timer"): self.timer.cancel()
            if hasattr(self,"temp"): self.temp.cleanup()
            self.acquired = False
            base.ACTIVE.release()
            raise

    def send(self, obj):
        if self.stopped.is_set() or not self.worker.is_alive():
            raise base.TransferError("The console session has ended.")
        self.commands.put(json.dumps(obj) + "\n")

    def command_lines(self):
        while not self.stopped.is_set():
            item = self.commands.get()
            if item is STOP or self.stopped.is_set(): return
            yield item

    def event(self, kind, **values):
        with self.lock:
            if not self.closed:
                self.handle({"type":kind, **values})

    def run(self, auth, opts):
        saved = []
        def patch(module, name, value):
            saved.append((module, name, getattr(module, name, STOP)))
            setattr(module, name, value)
        try:
            from poc import dt_backend as backend, dt_download as download, dt_layout as layout
            # Only the independent download module is invoked; no upload/restore routes.
            patch(backend, "sys", types.SimpleNamespace(stdin=self.command_lines(), platform=sys.platform))
            patch(download, "socket", self.sockets)
            patch(backend, "socket", self.sockets)
            patch(download, "print", lambda *a, **k: None)
            original = backend.download_entry
            original_body = download.DtChannel.recv_body
            # Cap both metadata responses and selected save sizes.
            def body(channel, size):
                if self.stopped.is_set() or not 0 <= size <= LIMIT:
                    raise ValueError("Console response exceeded quota or was cancelled")
                return original_body(channel, size)
            patch(download.DtChannel, "recv_body", body)
            accounted = []
            def limited(channel, entry_id, destination, package_only=False, on_progress=None):
                with self.lock:
                    if entry_id not in self.entries or self.stopped.is_set():
                        raise ValueError("Invalid or cancelled save selection")
                def progress(row):
                    if self.stopped.is_set():
                        raise ValueError("Transfer cancelled")
                    if row.get("received") == 0:
                        size = row.get("total")
                        if type(size) is not int or size < 0 or sum(accounted) + size > LIMIT:
                            raise ValueError("Selected saves exceed local quota")
                        accounted.append(size)
                    if on_progress: on_progress(row)
                return original(channel,entry_id,destination,package_only=package_only,on_progress=progress)
            patch(backend, "download_entry", limited)
            def oracle(_host, _port, client, server):
                if self.stopped.is_set(): raise ValueError("Transfer cancelled")
                try:
                    keys = derive(auth,client,server)
                    if self.stopped.is_set(): raise ValueError("Transfer cancelled")
                    return keys
                except Exception:
                    self.event("pprError")
                    raise
            patch(download,"derive_with_oracle",oracle)
            def forward(kind, **values):
                if self.stopped.is_set(): raise ValueError("Transfer cancelled")
                if kind == "downloaded":
                    files = []
                    for ident in values.get("entryIds", []):
                        manifest = layout.entry_manifest(self.root,ident)
                        for item in json.loads(manifest.read_text()).get("files",[]):
                            q = layout.existing_payload(self.root,ident,item)
                            if q is None: continue
                            q = pathlib.Path(q)
                            if q.is_symlink() or not q.is_file(): continue
                            p = q.resolve()
                            if p.is_relative_to(self.root):
                                files.append({"entry":ident,"path":str(p.relative_to(self.root))})
                    self.event("localFiles",files=files)
                self.event(kind,**values)
            patch(backend,"emit",forward)
            if self.stopped.is_set(): return
            backend.download(opts)
        except Exception:
            self.event("error")
        finally:
            self.sockets.close()
            for module,name,previous in reversed(saved):
                if previous is STOP: delattr(module,name)
                else: setattr(module,name,previous)
            with self.lock:
                if self.closed:
                    self.temp.cleanup()
                elif self.state not in ("finished","error"):
                    self.state = "error"; self.message = "Transfer ended unexpectedly. Try again."
                if self.acquired:
                    self.acquired = False; base.ACTIVE.release()

    def cancel(self):
        with self.lock:
            if self.closed: return
            self.closed = True
            self.timer.cancel()
            self.stopped.set()
            self.commands.put(STOP)
            self.sockets.close()
            self.pairs.clear(); self.entries.clear()
            self.state = "cancelled"
            self.message = "Phone transfer closed. Follow the console screen if needed."
            # A request already submitted to GarlicSaves may still finish.
            # Never delete temp files while the worker can still access them.
            if not self.worker.is_alive() or not self.acquired:
                self.temp.cleanup()
