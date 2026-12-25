"""Leonida's optional same-origin GarlicSaves bridge. No permanent credential or save storage.
Only personal-use device authorization and read-only decryption jobs are supported.
API reference: https://www.garlicsaves.com/api/docs?lang=en
"""
import argparse, email.policy, hmac, http.client, ipaddress, io, itertools, json, os, re, secrets, ssl, threading, time, urllib.error, urllib.parse, urllib.request, zipfile
from email.parser import BytesParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
BASE = "https://garlicsaves.com"
TRUSTED = {"garlicsaves.com", "www.garlicsaves.com"}
MAX_UPLOAD = 64 * 1024 * 1024
MAX_RESULT = 96 * 1024 * 1024
MAX_SLOT = 32 * 1024 * 1024
TTL = 3600
MAX_SESSIONS = 4
LOCK = threading.RLock()
SESSIONS = {}

class BridgeError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status

class RestrictedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url = urllib.parse.urlsplit(newurl)
        if url.scheme != "https" or url.hostname not in TRUSTED or url.port not in (None, 443):
            raise BridgeError("GarlicSaves redirected outside its trusted HTTPS hosts.", 502)
        if req.method != "GET":
            if code in (307,308) and url.path==urllib.parse.urlsplit(req.full_url).path and not url.query:
                return urllib.request.Request(newurl,data=req.data,headers=dict(req.header_items()),method=req.method)
            raise BridgeError("Unexpected GarlicSaves redirect. Try again later.", 502)
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def remote(method, route, payload=None, content_type=None, auth=None, binary=False):
    """Fixed-origin upstream; never accepts caller-supplied URLs."""
    if not re.fullmatch(r"/api/v1/(device/(code|token)|jobs(?:/[A-Za-z0-9_-]{1,128}(?:/result)?)?)", route):
        raise BridgeError("Unsupported upstream route.", 500)
    headers = {"Accept": "application/zip, application/octet-stream" if binary else "application/json",
               "User-Agent": "LeonidaCompanion/2.5"}
    if content_type: headers["Content-Type"] = content_type
    if auth:
        headers["X-Worker-Key"] = auth["worker_key"]
        headers["X-Installation-Id"] = auth["installation_id"]
    request = urllib.request.Request(BASE + route, data=payload, headers=headers, method=method)
    try:
        opener = urllib.request.build_opener(RestrictedRedirect())
        try: response = opener.open(request, timeout=75)
        except urllib.error.HTTPError as err: response = err
        with response:
            status = response.status
            cap = MAX_RESULT if binary and status == 200 else 256 * 1024
            blob = response.read(cap + 1)
            if len(blob) > cap: raise BridgeError("GarlicSaves response exceeds the size limit.", 413)
            if binary and status == 200: return status, blob
            try: result = json.loads(blob)
            except (ValueError, UnicodeError): result = {}
            return status, result if isinstance(result, dict) else {}
    except BridgeError: raise
    except (OSError, urllib.error.URLError, http.client.HTTPException):
        raise BridgeError("Could not reach GarlicSaves. Check your connection and service availability.", 502)

def remote_json(route, obj):
    return remote("POST", route, json.dumps(obj).encode(), "application/json")

def api_error(status, *, auth=False):
    messages = {400: "GarlicSaves rejected the request. Check the save format.",
                401: "GarlicSaves rejected authorization. Sign in again.",
                403: "GarlicSaves denied this operation. Confirm that your account and installation have job access.",
                404: "GarlicSaves could not find this authorization or job.",
                410: "The GarlicSaves authorization expired. Start again.",
                413: "The save exceeds a service size limit.",
                429: "GarlicSaves is rate-limiting requests or your account has reached a limit. Wait before retrying."}
    return BridgeError(messages.get(status, "GarlicSaves returned an unexpected response."), status if status in messages else 502)

def safe_name(s):
    name = str(s or "").replace("\\", "/").rsplit("/", 1)[-1]
    if not name or len(name) > 180 or not re.fullmatch(r"[A-Za-z0-9 _().+\-]+", name):
        raise BridgeError("Choose files with ordinary filenames (letters, numbers, spaces and punctuation).")
    return name

def decode_upload(raw, content_type):
    if not content_type.lower().startswith("multipart/form-data;"):
        raise BridgeError("Expected a multipart file upload.")
    if "\n" in content_type or "\r" in content_type:
        raise BridgeError("Invalid upload header.")
    message = BytesParser(policy=email.policy.default).parsebytes(b"Content-Type: " + content_type.encode("ascii") + b"\r\nMIME-Version: 1.0\r\n\r\n" + raw)
    if not message.is_multipart(): raise BridgeError("Invalid multipart upload.")
    files = []
    for part in message.iter_parts():
        if part.get_param("name", header="content-disposition") != "files" or part.is_multipart():
            raise BridgeError("Only the selected save files are accepted.")
        name = safe_name(part.get_filename())
        data = part.get_payload(decode=True)
        if not data: raise BridgeError("An uploaded file is empty.")
        files.append((name, data))
    if len(files) == 1 and files[0][0].lower().endswith(".zip"):
        if not zipfile.is_zipfile(io.BytesIO(files[0][1])): raise BridgeError("The ZIP archive is invalid.")
    elif len(files) == 2 and sum(name.lower().endswith(".bin") for name, _ in files) == 1:
        if len({name.casefold() for name, _ in files}) != 2: raise BridgeError("Select two distinct save files.")
    else:
        raise BridgeError("Choose an encrypted save and its sealed-key .bin, or one ZIP containing both.")
    if sum(len(data) for _, data in files) > MAX_UPLOAD: raise BridgeError("Save files exceed 64 MB.", 413)
    return files

def make_multipart(files):
    boundary = "Leonida-" + secrets.token_hex(20)
    b = io.BytesIO()
    def add(s): b.write(s.encode("ascii"))
    add(f'--{boundary}\r\nContent-Disposition: form-data; name="operation"\r\n\r\ndecrypt\r\n')
    for name, data in files:
        add(f'--{boundary}\r\nContent-Disposition: form-data; name="files"; filename="{name}"\r\nContent-Type: application/octet-stream\r\n\r\n')
        b.write(data); add("\r\n")
    add(f"--{boundary}--\r\n")
    return b.getvalue(), "multipart/form-data; boundary=" + boundary

def accepted_magic(magic):
    return magic.startswith((b"JSAV", b"ASAV")) or magic.lstrip().startswith(b"{")

def export_candidates(folder):
    """Read only explicitly configured dedicated decoded export folder's direct children."""
    if not folder: return []
    rows=[]
    for q in itertools.islice(folder.iterdir(),256):
        if len(rows)>=32:break
        try:
            if q.is_symlink() or not q.is_file() or not 4<=q.stat().st_size<=MAX_SLOT:continue
            if not re.search(r"^(?:SARC\d{4}|memory\.dat|Save Game Data)$|\.(?:jsav|json|sav)$",q.name,re.I):continue
            with q.open("rb") as f: magic=f.read(8)
            if not accepted_magic(magic):continue
            rows.append({"id":q.name,"name":safe_display(q.name),"size":q.stat().st_size})
        except OSError:continue
    return sorted(rows,key=lambda row:row["name"].casefold())

def export_bytes(folder,name):
    if not folder or name not in {r["id"] for r in export_candidates(folder)}:raise BridgeError("Save export is not available.",404)
    p=folder/name
    if p.is_symlink() or p.resolve().parent!=folder:raise BridgeError("Invalid export path.",403)
    with p.open("rb") as f:blob=f.read(MAX_SLOT+1)
    if len(blob)>MAX_SLOT or not accepted_magic(blob[:8]):raise BridgeError("Export is no longer a supported save.",422)
    return blob

def result_slots(data):
    """List only plausible native JSAV/JSON candidates; never extract a path to disk."""
    if len(data) > MAX_RESULT: raise BridgeError("Decrypted result is too large.", 413)
    if data.startswith((b"JSAV", b"ASAV")): return [{"id": "raw", "name": "decrypted.jsav" if data.startswith(b"JSAV") else "decrypted.asav", "size": len(data)}] if len(data) <= MAX_SLOT else []
    if not zipfile.is_zipfile(io.BytesIO(data)): return []
    items = []
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            entries = z.infolist()
            if len(entries) > 2000: raise BridgeError("Too many result archive entries.", 413)
            for i, info in enumerate(entries):
                if len(items) >= 32: break
                if info.is_dir() or info.flag_bits & 1 or info.file_size < 4 or info.file_size > MAX_SLOT: continue
                if not re.search(r"(?:^|/)(?:SARC\d{4}|memory\.dat|[^/]+\.(?:jsav|json))$", info.filename, re.I): continue
                with z.open(info) as stream: magic = stream.read(4)
                if magic in (b"JSAV",b"ASAV") or (info.filename.lower().endswith(".json") and magic.lstrip().startswith(b"{")):
                    items.append({"id": str(i), "name": safe_display(info.filename), "size": info.file_size})
    except (RuntimeError, ValueError, OSError, zipfile.BadZipFile, NotImplementedError):
        raise BridgeError("Could not inspect the decrypted result archive.", 422)
    return items

def safe_display(path):
    return re.sub(r"[\x00-\x1f\x7f]", "", path.replace("\\", "/").rsplit("/", 1)[-1])[:180] or "save"

def slot_bytes(data, slot_id):
    options = {row["id"]: row for row in result_slots(data)}
    if slot_id not in options: raise BridgeError("Unknown decoded save slot.", 404)
    item = options[slot_id]
    if slot_id == "raw": return item, data
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            with z.open(z.infolist()[int(slot_id)]) as f: blob = f.read(MAX_SLOT + 1)
        if len(blob) > MAX_SLOT or len(blob) != item["size"]:
            raise BridgeError("Decoded slot exceeds its expected size.", 422)
        return item, blob
    except (RuntimeError, OSError, zipfile.BadZipFile, NotImplementedError):
        raise BridgeError("Could not read this decoded slot.", 422)

def start_device(state):
    status, result = remote_json("/api/v1/device/code", {"name": "Leonida Companion"})
    if status not in (200, 201): raise api_error(status)
    try:
        uri = urllib.parse.urlsplit(result["verification_uri"])
        code, device = result["user_code"], result["device_code"]
        if uri.scheme != "https" or uri.hostname not in TRUSTED or uri.port not in (None,443) or uri.username or uri.password or not isinstance(code,str) or not isinstance(device,str) or not code or len(code)>64 or not device or len(device)>512: raise ValueError()
        interval = min(60, max(3, int(result.get("interval", 3))))
        expiry = min(600, max(1, int(result.get("expires_in", 600))))
    except (ValueError, KeyError, TypeError): raise BridgeError("GarlicSaves returned an invalid authorization challenge.", 502)
    state["challenge"] = {"device_code":device,"uri":uri.geturl(),"user_code":code,"interval":interval,"expires":time.monotonic()+expiry,"next":time.monotonic()+interval}
    return {"status":"pending","verification_uri":uri.geturl(),"user_code":code,"interval":interval,"expires_in":expiry}

def poll_device(state):
    c = state.get("challenge")
    if not c or c["expires"] <= time.monotonic():
        state.pop("challenge", None); raise BridgeError("Authorization expired. Start again.", 410)
    if time.monotonic() < c["next"]: return {"status":"pending","interval":c["interval"]}
    c["next"] = time.monotonic() + c["interval"]
    status, result = remote_json("/api/v1/device/token", {"device_code": c["device_code"]})
    if status in (202,429): return {"status":"pending","interval":max(c["interval"],5 if status==429 else 3)}
    if status != 200:
        state.pop("challenge",None); raise api_error(status)
    key, install = result.get("worker_key"), result.get("installation_id")
    if not isinstance(key,str) or not key or len(key)>1024 or not isinstance(install,str) or not install or len(install)>256 or any(x in key+install for x in "\r\n"):
        state.pop("challenge",None); raise BridgeError("GarlicSaves returned an invalid authorization.",502)
    state["auth"] = {"worker_key":key,"installation_id":install}
    state["username"] = str(result.get("username") or "Authorized user")[:100]
    state.pop("challenge",None)
    return {"status":"connected","username":state["username"]}

def require_auth(state):
    if not state.get("auth"): raise BridgeError("Connect your GarlicSaves account first.",401)
    return state["auth"]

def submit_job(state, files):
    auth = require_auth(state)
    if state.get("job",{}).get("status") in ("queued","running"):
        raise BridgeError("A decryption job is already active in this session.",409)
    payload, ct = make_multipart(files)
    status, result = remote("POST", "/api/v1/jobs", payload, ct, auth)
    if status != 201:
        if status == 401: state.pop("auth",None)
        raise api_error(status)
    job = result.get("job_id")
    if not isinstance(job,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}",job):
        raise BridgeError("GarlicSaves returned an invalid job identifier.",502)
    state.pop("result",None)
    state["job"]={"id":job,"status":result.get("status") if result.get("status") in ("queued","running","done","failed") else "queued","next":0}
    return {"status":state["job"]["status"]}

def poll_job(state):
    auth=require_auth(state); job=state.get("job")
    if not job: raise BridgeError("No active decryption job.",404)
    if job["status"]=="failed": return {"status":"failed"}
    if "result" in state: return {"status":"done", "slots":result_slots(state["result"])}
    if job["status"] != "done":
        if time.monotonic() < job["next"]: return {"status":job["status"]}
        job["next"]=time.monotonic()+3
        status, result=remote("GET",f"/api/v1/jobs/{job['id']}",auth=auth)
        if status!=200: raise api_error(status)
        if result.get("status") not in ("queued","running","done","failed"): raise BridgeError("Unknown GarlicSaves job state.",502)
        job["status"]=result["status"]
        public={"status":job["status"]}
        for key in ("queue_position","queue_total"):
            val=result.get(key)
            if isinstance(val,int) and 0<=val<100000: public[key]=val
        if job["status"]!="done": return public
    status, data=remote("GET", f"/api/v1/jobs/{job['id']}/result",auth=auth,binary=True)
    if status!=200: raise api_error(status)
    if not isinstance(data,bytes) or not data: raise BridgeError("GarlicSaves returned an empty result.",502)
    state["result"]=data
    return {"status":"done","slots":result_slots(data)}

def close_transfer(state):
    transfer=state.pop("transfer",None)
    if transfer:transfer.cancel()

def ps5_api(state,method,path,body=None):
    import ps5_transfer as ps
    body=body or {}
    transfer=state.get("transfer")
    try:
        if method=="GET" and path=="ps5/status":
            return transfer.public() if transfer else {"engine":ps.ready(),"state":"idle","entries":[],"pairs":[]}
        if method=="POST" and path=="ps5/discover":
            if transfer and transfer.public()["state"] not in ("finished","error","cancelled"):
                raise ps.TransferError("Finish or close the active transfer first.")
            return {"consoles":ps.discover(body.get("ip") or None)}
        if method=="POST" and path=="ps5/start":
            auth=require_auth(state)
            if body.get("consent") is not True:raise ps.TransferError("Confirm that this is your PS5 and authorize PPR session derivation.")
            account=body.get("accountId")
            if not isinstance(account,str) or not re.fullmatch(r"[0-9]{1,20}",account) or not 0<int(account)<2**64:
                raise ps.TransferError("Enter your unsigned decimal PSN account ID, not your username or password.")
            ip=ps.lan_ip(body.get("ip"))
            if not ps.ready():raise ps.TransferError("The local PS5 transfer engine is not available. Check its installation.")
            if transfer and transfer.public()["state"] not in ("finished","error","cancelled"):
                raise ps.TransferError("Close the existing session before starting another.")
            if not ps.discover(ip):raise ps.TransferError("No responding PS5 at this address. Wake the console and retry.")
            close_transfer(state);state["transfer"]=ps.Transfer(auth,ip,account)
            return state["transfer"].public()
        if method=="POST" and path=="ps5/cancel":
            close_transfer(state);return {"state":"idle","engine":ps.ready(),"entries":[],"pairs":[]}
        if not transfer:raise ps.TransferError("Start a PS5 transfer first.")
        if method=="POST" and path=="ps5/select":
            transfer.select(body.get("entry"));return transfer.public()
        if method=="POST" and path=="ps5/finish":
            transfer.finish();return transfer.public()
        if method=="POST" and path=="ps5/decrypt":
            if body.get("consent") is not True:raise ps.TransferError("Authorize sending this selected pair to GarlicSaves.")
            return submit_job(state,transfer.files(body.get("pair")))
        raise BridgeError("Unknown PS5 route.",404)
    except ps.TransferError as e:raise BridgeError(str(e),409)
    except OSError:raise BridgeError("Could not contact the local PS5. Keep the console awake on the same private network.",502)

def session_public(state):
    c=state.get("challenge"); job=state.get("job")
    out={"available":True,"connected":bool(state.get("auth")),"username":state.get("username") if state.get("auth") else None,"job":job["status"] if job else None}
    if c and c["expires"]>time.monotonic(): out["challenge"]={"status":"pending","user_code":c["user_code"],"verification_uri":c["uri"],"interval":c["interval"],"expires_in":int(c["expires"]-time.monotonic())}
    return out

class Handler(SimpleHTTPRequestHandler):
    protocol_version="HTTP/1.0"
    def __init__(self,*args,**kw): super().__init__(*args,directory=str(APP),**kw)
    def log_message(self,fmt,*args):
        # Never print upstream responses, credentials, file names, or HTTP request logs.
        pass
    def end_headers(self):
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        if self.path.startswith("/api/"): self.send_header("Cache-Control","no-store")
        super().end_headers()
    def send_json(self,status,obj):
        data=json.dumps(obj,ensure_ascii=True).encode()
        self.send_response(status);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(data)))
        if getattr(self,"new_sid",None):
            secure="; Secure" if self.server.tls else ""
            self.send_header("Set-Cookie",f"leo_garlic={self.new_sid}; HttpOnly; SameSite=Strict; Path=/api/garlic{secure}")
        self.end_headers();self.wfile.write(data)
    def send_blob(self,blob,name):
        self.send_response(200);self.send_header("Content-Type","application/octet-stream");self.send_header("Content-Length",str(len(blob)))
        self.send_header("Content-Disposition",'attachment; filename="'+safe_name(name)+'"')
        self.end_headers();self.wfile.write(blob)
    def allowed(self):
        host=self.headers.get("Host","")
        if host not in self.server.allowed_hosts: raise BridgeError("Unrecognized local server host.",403)
        origin=self.headers.get("Origin")
        expected=("https" if self.server.tls else "http")+"://"+host
        if origin and origin!=expected: raise BridgeError("Cross-origin requests are not permitted.",403)
        if self.headers.get("X-Leonida-Request")!="1": raise BridgeError("Same-origin app request required.",403)
    def get_session(self):
        from http.cookies import SimpleCookie
        cookie=SimpleCookie()
        try: cookie.load(self.headers.get("Cookie",""))
        except Exception: pass
        sid=cookie["leo_garlic"].value if "leo_garlic" in cookie else None
        now=time.monotonic()
        with LOCK:
            for key in list(SESSIONS):
                if now-SESSIONS[key]["seen"]>TTL and not SESSIONS[key]["lock"].locked(): close_transfer(SESSIONS.pop(key))
            if sid not in SESSIONS:
                if len(SESSIONS)>=MAX_SESSIONS: raise BridgeError("Too many local sessions; wait for an existing session to expire.",429)
                sid=secrets.token_urlsafe(32); self.new_sid=sid
                SESSIONS[sid]={"seen":now,"lock":threading.Lock()}
            state=SESSIONS[sid]; state["seen"]=now
        return state
    def read_body(self,limit):
        if self.headers.get("Transfer-Encoding"): raise BridgeError("Chunked request unsupported.",400)
        try: length=int(self.headers.get("Content-Length","0"))
        except ValueError: raise BridgeError("Invalid request length.")
        if length<0 or length>limit: raise BridgeError("Request exceeds the allowed size.",413)
        data=self.rfile.read(length)
        if len(data)!=length: raise BridgeError("Incomplete request.")
        return data
    def api(self,method,path):
        try:
            self.allowed(); state=self.get_session()
            with state["lock"]:
                if method=="GET" and path=="session":
                    out=session_public(state);out["exports_enabled"]=bool(self.server.export_dir);out["locked"]=bool(self.server.bridge_code and not state.get("unlocked"))
                elif method=="POST" and path=="unlock":
                    body=self.read_body(1024)
                    try:code=json.loads(body).get("code")
                    except (ValueError,AttributeError):code=None
                    if not self.server.bridge_code or state.get("unlocked"):out={"status":"unlocked"}
                    elif self.server.failed_codes>=12 or state.get("failed_codes",0)>=5:raise BridgeError("Too many attempts. Restart the local bridge to reset.",429)
                    elif not isinstance(code,str) or not hmac.compare_digest(code,self.server.bridge_code):
                        with LOCK:self.server.failed_codes+=1
                        state["failed_codes"]=state.get("failed_codes",0)+1
                        raise BridgeError("Incorrect local access code.",403)
                    else:state["unlocked"]=True;out={"status":"unlocked"}
                elif self.server.bridge_code and not state.get("unlocked"):raise BridgeError("Unlock the local bridge first.",403)
                elif path.startswith("ps5/"):
                    try:body=json.loads(self.read_body(4096)) if method=="POST" else {}
                    except (ValueError,TypeError):raise BridgeError("Invalid PS5 request.")
                    if not isinstance(body,dict):raise BridgeError("Invalid PS5 request.")
                    out=ps5_api(state,method,path,body)
                elif method=="GET" and path=="exports": out={"enabled":bool(self.server.export_dir),"files":export_candidates(self.server.export_dir)}
                elif method=="GET" and path.startswith("export/"):
                    name=urllib.parse.unquote(path[7:]);return self.send_blob(export_bytes(self.server.export_dir,name),"console-save.bin")
                elif method=="POST" and path=="connect": self.read_body(1024); out=start_device(state)
                elif method=="POST" and path=="authorize": self.read_body(1024); out=poll_device(state)
                elif method=="POST" and path=="disconnect":
                    self.read_body(1024)
                    close_transfer(state)
                    for k in ("auth","username","challenge","job","result"): state.pop(k,None)
                    out={"status":"disconnected"}
                elif method=="POST" and path=="decrypt":
                    require_auth(state)
                    raw=self.read_body(MAX_UPLOAD+65536);files=decode_upload(raw,self.headers.get("Content-Type",""));out=submit_job(state,files)
                elif method=="GET" and path=="job": out=poll_job(state)
                elif method=="GET" and path=="result":
                    require_auth(state)
                    if "result" not in state: raise BridgeError("The decrypted result is not ready.",404)
                    blob=state["result"]; name="garlicsaves-decrypted.zip" if zipfile.is_zipfile(io.BytesIO(blob)) else "garlicsaves-decrypted.bin"
                    return self.send_blob(blob,name)
                elif method=="GET" and path.startswith("slot/"):
                    require_auth(state)
                    if "result" not in state: raise BridgeError("The decrypted result is not ready.",404)
                    item,blob=slot_bytes(state["result"],path[5:]);return self.send_blob(blob,"decoded-save.jsav")
                else: raise BridgeError("Unknown bridge route.",404)
            self.send_json(200,out)
        except BridgeError as e: self.send_json(e.status,{"error":str(e)})
        except (BrokenPipeError,ConnectionResetError): pass
        except Exception: self.send_json(500,{"error":"The bridge could not process the request. No game save was changed."})
    def do_GET(self):
        path=urllib.parse.urlsplit(self.path).path
        if path.startswith("/api/garlic/"): return self.api("GET",path[len("/api/garlic/"):])
        if self.headers.get("Host","") not in self.server.allowed_hosts: return self.send_error(403)
        super().do_GET()
    def do_POST(self):
        path=urllib.parse.urlsplit(self.path).path
        if path.startswith("/api/garlic/"): return self.api("POST",path[len("/api/garlic/"):])
        self.send_error(404)
    def list_directory(self,path): self.send_error(403)

class LocalServer(ThreadingHTTPServer):
    def server_close(self):
        with LOCK:
            for state in SESSIONS.values():close_transfer(state)
            SESSIONS.clear()
        super().server_close()
    def service_actions(self):
        now=time.monotonic()
        with LOCK:
            for sid in list(SESSIONS):
                if now-SESSIONS[sid]["seen"]>TTL and not SESSIONS[sid]["lock"].locked():close_transfer(SESSIONS.pop(sid))

def server(host="127.0.0.1", port=8000, cert=None, key=None, export_dir=None):
    ip=ipaddress.ip_address(host)
    if ip.version != 4 or (not ip.is_loopback and (not ip.is_private or not (cert and key))): raise ValueError("Choose loopback, or a private IPv4 address with a trusted TLS certificate and key. Public/wildcard binding is not supported.")
    if ip.is_unspecified or ip.is_multicast: raise ValueError("Invalid server bind address.")
    srv=LocalServer((host,port),Handler)
    srv.tls=bool(cert and key)
    srv.bridge_code=secrets.token_urlsafe(9) if not ip.is_loopback else None
    srv.failed_codes=0
    srv.export_dir=Path(export_dir).expanduser().resolve(strict=True) if export_dir else None
    if srv.export_dir and not srv.export_dir.is_dir():raise ValueError("Decoded export directory must be a folder.")
    p=srv.server_port
    srv.allowed_hosts={f"{host}:{p}"}
    if ip.is_loopback: srv.allowed_hosts|={f"localhost:{p}",f"127.0.0.1:{p}"}
    if srv.tls:
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(cert,key)
        srv.socket=ctx.wrap_socket(srv.socket,server_side=True)
    return srv

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host",default="127.0.0.1")
    parser.add_argument("--port",type=int,default=8000)
    parser.add_argument("--cert");parser.add_argument("--key");parser.add_argument("--export-dir","--save-garage-dir",dest="export_dir",help="Dedicated decoded export folder, read-only in Leonida.")
    a=parser.parse_args()
    if bool(a.cert)!=bool(a.key): parser.error("Provide both --cert and --key.")
    with server(a.host,a.port,a.cert,a.key,a.export_dir) as srv:
        print(f"Leonida Companion: {'https' if srv.tls else 'http'}://{a.host}:{srv.server_port}\nGarlicSaves credentials and result files stay in this process's memory; Ctrl+C discards them.",flush=True)
        if srv.bridge_code:print(f"Local mobile access code: {srv.bridge_code}",flush=True)
        try:srv.serve_forever()
        except KeyboardInterrupt:pass
