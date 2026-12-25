"""Local-only PS5 save download orchestration. No console restore/write operations."""
import ipaddress, json, socket, tempfile, threading, time, re, os, sys
from pathlib import Path
if sys.platform != "ios":
    import subprocess
    from setup_ps5 import ROOT, ENGINE, PIN, interpreter
else:
    # The phone host overrides the desktop engine and never spawns a subprocess.
    ROOT=Path(__file__).resolve().parent
    ENGINE=ROOT/"ps5-engine"
    PIN="862ce6740520e319e2414f4bd60d872024d9d35d"
    def interpreter(): return ROOT/"unavailable-on-ios"


LIMIT=64*1024*1024
PRIVATE=tuple(ipaddress.ip_network(n) for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16"))
ACTIVE=threading.Lock()
class TransferError(Exception):pass
def lan_ip(value):
    try:ip=ipaddress.IPv4Address(value)
    except Exception:raise TransferError("Enter a private IPv4 address for your own PS5.")
    if not any(ip in n for n in PRIVATE) or int(ip)&255 in (0,255):
        raise TransferError("Only a private LAN PS5 address is allowed.")
    return str(ip)
def clean(value,limit=80):
    return re.sub(r"[\x00-\x1f\x7f]","",str(value or ""))[:limit]
def response_info(packet,source):
    try:
        ip=lan_ip(source); lines=packet.decode("utf-8","replace").splitlines()
        if not lines or not lines[0].startswith("HTTP/1.1 200"):return None
        fields={k.lower().strip():v.strip() for k,_,v in (line.partition(":") for line in lines[1:])}
        if fields.get("host-type","").upper()!="PS5":return None
        version=fields.get("system-version","")
        if not re.fullmatch(r"[a-fA-F0-9]{8}",version):return None
        return {"ip":ip,"name":clean(fields.get("host-name") or "PlayStation 5"),"firmware":version[:2]+"."+version[2:4]}
    except (TransferError,ValueError):return None
def discover(ip=None):
    target=lan_ip(ip) if ip else "255.255.255.255"
    found={}; end=time.monotonic()+3
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
        if not ip:s.setsockopt(socket.SOL_SOCKET,socket.SO_BROADCAST,1)
        s.sendto(b"SRCH * HTTP/1.1\ndevice-discovery-protocol-version:00030000\n",(target,1006))
        while time.monotonic()<end and len(found)<16:
            s.settimeout(max(.05,end-time.monotonic()))
            try:data,addr=s.recvfrom(8192)
            except socket.timeout:break
            row=response_info(data,addr[0])
            if row and (not ip or row["ip"]==target):found[row["ip"]]=row
    return list(found.values())
def ready():
    try:return interpreter().is_file() and (ENGINE/"poc/dt_backend.py").is_file() and (ROOT/"ps5-engine-ready.txt").read_text().strip()==PIN
    except OSError:return False

class Transfer:
    def __init__(self,auth,ip,account,spawn=None):
        self.lock=threading.RLock();self.state="connecting";self.message="Opening PS5 Data Transfer"
        self.entries={};self.pairs={};self.progress=None;self.ppr_error=False;self.downloaded=set()
        self.temp=tempfile.TemporaryDirectory(prefix="leonida-ps5-");self.root=Path(self.temp.name)
        self.process=None;self.closed=False;self.acquired=False
        if not ACTIVE.acquire(False):
            self.temp.cleanup();raise TransferError("Another PS5 transfer is already open on this host.")
        self.acquired=True
        try:
            if spawn is None and not ready():raise TransferError("Install the PS5 engine first using server/setup_ps5.py.")
            opts={"clientHost":lan_ip(ip),"accountId":account,"output":str(self.root),"oracleHost":"127.0.0.1","oraclePort":0,"interface":"","preferIpv6":False,"waitForSelection":True}
            self.process=(spawn or self.spawn)()
            self.process.stdin.write(json.dumps({"engine":str(ENGINE),"auth":auth,"options":opts})+"\n");self.process.stdin.flush()
            threading.Thread(target=self.read,daemon=True).start()
            self.timer=threading.Timer(900,self.cancel);self.timer.daemon=True;self.timer.start()
        except Exception:
            self.cancel();raise
    @staticmethod
    def spawn():
        return subprocess.Popen([str(interpreter()),"-u",str(ROOT/"ps5_worker.py")],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding="utf-8",errors="replace",cwd=ROOT,bufsize=1)
    def read(self):
        try:
            for line in self.process.stdout:
                try:event=json.loads(line)
                except ValueError:continue
                if not isinstance(event,dict):continue
                with self.lock:
                    if self.closed:break
                    self.handle(event)
        except (OSError,ValueError):
            pass
        finally:
            with self.lock:
                if not self.closed and self.state not in ("finished","error"):
                    self.state="error";self.message="Transfer ended unexpectedly. Check your PS5 and try again."
                if self.process:
                    for stream in (self.process.stdin,self.process.stdout):
                        try:stream.close()
                        except (OSError,AttributeError):pass
                if self.acquired:
                    ACTIVE.release();self.acquired=False
    def handle(self,e):
        kind=e.get("type")
        if kind=="pprError":
            self.ppr_error=True
        elif kind=="powerRequired":
            self.state="approval";self.message="When the PS5 prompts, briefly press its power button and release at the beep."
        elif kind=="status":
            step=e.get("step")
            if step==2:self.state="approval";self.message="Waiting for console approval. Follow the PS5 screen."
            elif step==3:self.state="catalog";self.message="Reading available game saves."
            elif step==4:self.state="downloading";self.message="Receiving selected game save."
        elif kind=="entries":
            users={str(u.get("id","")):clean(u.get("name")) for u in e.get("users",[]) if isinstance(u,dict)}
            entries={}
            for row in e.get("entries",[]):
                if not isinstance(row,dict) or row.get("kind")!="save":continue
                ident=row.get("id");size=row.get("size")
                if type(ident)!=int or ident<0 or type(size)!=int or size<0:continue
                entries[ident]={"id":ident,"title":clean(row.get("title")),"owner":users.get(str(row.get("owner","")),"Console user"),"size":size,"downloaded":ident in self.downloaded}
            self.entries=entries
        elif kind=="ready":
            self.state="ready";self.message="Select a game save to download, or finish the transfer."
        elif kind=="file-progress":
            received,total=e.get("received"),e.get("total")
            if type(received)==int and type(total)==int and 0<=received<=total:
                self.progress={"received":received,"total":total,"file":clean(Path(str(e.get("path",""))).name)}
        elif kind=="localFiles":
            self.register(e.get("files",[]))
        elif kind=="downloaded":
            self.downloaded.update(i for i in e.get("entryIds",[]) if i in self.entries)
            self.progress=None
        elif kind=="done":
            self.state="finished";self.message="Transfer closed. The console may restart."
        elif kind=="error":
            self.state="error";self.message=("GarlicSaves PPR authorization failed or timed out; check your account permissions." if self.ppr_error else "PS5 transfer failed. Verify the console is signed into PSN, its firmware is supported and the owner account ID is correct.")
    def register(self,rows):
        groups={}
        for row in rows:
            try:
                i=row["entry"];p=self.root/row["path"]
                if i not in self.entries or not p.resolve().is_relative_to(self.root) or not p.is_file():continue
                if any(x.is_symlink() for x in (p,*p.parents) if x!=self.root and x.is_relative_to(self.root)):continue
                q=p.resolve()
                if not re.fullmatch(r"[A-Za-z0-9 _().+\-]{1,180}",q.name):continue
                groups.setdefault((i,q.parent),{})[q.name.casefold()]=q
            except (OSError,KeyError,TypeError,ValueError):continue
        for (i,_),files in groups.items():
            for name,sealed in files.items():
                if not name.endswith(".bin"):continue
                base=name[:-4];image=files.get(base) or files.get("sdimg_"+base)
                if not image or image==sealed:continue
                n=image.stat().st_size+sealed.stat().st_size
                if not 0<n<=LIMIT:continue
                ident=f"{i}-{len(self.pairs)}"
                if any(p[1:]==(image,sealed) for p in self.pairs.values()):continue
                self.pairs[ident]=(i,image,sealed)
    def select(self,entry):
        with self.lock:
            if self.state!="ready" or type(entry)!=int or entry not in self.entries:raise TransferError("Select a save from the open console catalogue.")
            if self.entries[entry]["size"]>LIMIT:raise TransferError("This title exceeds the current 64 MB transfer limit.")
            if entry in self.downloaded:raise TransferError("This entry has already been downloaded.")
            if sum(self.entries[i]["size"] for i in self.downloaded if i in self.entries)+self.entries[entry]["size"]>LIMIT:
                raise TransferError("Session save size limit reached. Finish and start another transfer.")
            self.send({"entryIds":[entry]});self.state="downloading";self.message="Receiving selected game save."
    def send(self,obj):
        if not self.process or self.process.poll() is not None:raise TransferError("The console session has ended.")
        try:self.process.stdin.write(json.dumps(obj)+"\n");self.process.stdin.flush()
        except OSError:raise TransferError("Console connection closed.")
    def finish(self):
        with self.lock:
            if self.state!="ready":raise TransferError("Finish is available when the console is ready.")
            self.send({"action":"finish"});self.state="closing";self.message="Ending Data Transfer. The PS5 may reboot."
    def files(self,ident):
        with self.lock:
            if self.state not in ("ready","finished") or ident not in self.pairs:raise TransferError("Select a downloaded save pair.")
            _,a,b=self.pairs[ident]
            result=[]
            for p in (a,b):
                if p.is_symlink() or not p.resolve().is_relative_to(self.root):raise TransferError("Save path is no longer valid.")
                with p.open("rb") as f:data=f.read(LIMIT+1)
                result.append((p.name,data))
            if sum(len(d) for _,d in result)>LIMIT or not all(d for _,d in result):raise TransferError("Save files exceed the size limit or are empty.")
            return result
    def public(self):
        with self.lock:
            pairs=[{"id":k,"entry":i,"name":a.name,"size":a.stat().st_size+b.stat().st_size} for k,(i,a,b) in self.pairs.items() if a.is_file() and b.is_file()]
            return {"engine":True,"state":self.state,"message":self.message,"entries":list(self.entries.values()),"pairs":pairs,"progress":self.progress}
    def cancel(self):
        with self.lock:
            if self.closed:return
            self.closed=True
            if hasattr(self,"timer"):self.timer.cancel()
            if self.process and self.process.poll() is None:
                self.process.terminate()
                try:self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:self.process.kill();self.process.wait()
            self.temp.cleanup();self.pairs={};self.entries={};self.state="cancelled";self.message="Local transfer closed. Follow the console screen if still in Data Transfer."
            if self.acquired:ACTIVE.release();self.acquired=False
