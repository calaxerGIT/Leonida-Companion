"""Offline PS5 protocol adapter tests. All 'console' and service data are synthetic."""
import json, sys, tempfile, subprocess, unittest, time, threading, http.client
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"server"))
import ps5_transfer as p, ps5_worker as w, garlic_bridge as g

FAKE=r"""
import json,sys,pathlib
def emit(t,**kw):print(json.dumps(dict(type=t,**kw)),flush=True)
cfg=json.loads(sys.stdin.readline());root=pathlib.Path(cfg['options']['output'])
assert cfg['auth']['worker_key']=='mock' and cfg['options']['accountId']=='1234567890123456789'
emit('status',step=2);emit('powerRequired');emit('status',step=3)
rows=[dict(id=1,title='PPSA12345',kind='save',owner='00000001',size=20),dict(id=2,title='Profile',kind='profile',owner='00000001',size=20)]
emit('entries',entries=rows,users=[dict(id='00000001',name='Test user')]);emit('ready')
for line in sys.stdin:
 req=json.loads(line)
 if req.get('action')=='finish':emit('done');break
 assert req=={'entryIds':[1]}
 emit('status',step=4);emit('file-progress',received=8,total=20,path='test')
 (root/'save').mkdir();(root/'save'/'savefile').write_bytes(b'encrypted');(root/'save'/'savefile.bin').write_bytes(b'sealed')
 emit('localFiles',files=[dict(entry=1,path='save/savefile'),dict(entry=1,path='save/savefile.bin'),dict(entry=1,path='../outside')])
 emit('downloaded',entryIds=[1]);emit('entries',entries=rows,users=[dict(id='00000001',name='Test user')]);emit('ready')
"""
AUTH={"worker_key":"mock","installation_id":"installation"}
def launch():
    return subprocess.Popen([sys.executable,"-u","-c",FAKE],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
def wait(t,status):
    for _ in range(100):
        if t.public()["state"]==status:return
        time.sleep(.04)
    raise AssertionError(t.public())
class Tests(unittest.TestCase):
    def test_discovery_filter(self):
        packet=b"HTTP/1.1 200 OK\nhost-type:PS5\nhost-name:My PS5\nsystem-version:14230000\n"
        self.assertEqual(p.response_info(packet,"192.168.1.22"),{"ip":"192.168.1.22","name":"My PS5","firmware":"14.23"})
        self.assertIsNone(p.response_info(packet,"8.8.8.8"))
        self.assertIsNone(p.response_info(packet.replace(b"PS5\n",b"PS4\n"),"192.168.1.22"))
        for ip in ("127.0.0.1","255.255.255.255","example.com","169.254.1.5","10.0.0.255"):
            with self.assertRaises(p.TransferError):p.lan_ip(ip)
    def test_ppr(self):
        def remote(method,route,payload=None,content_type=None,auth=None,binary=False):
            self.assertEqual(auth,AUTH)
            if method=="POST":
                self.assertIn(b'ppr_derive',payload);self.assertIn(b'01010101010101010101010101010101',payload)
                return 201,{"job_id":"fake-1","status":"done"}
            return 200,{"key1":"11"*16,"key2":"22"*16,"nonce1":"33"*4,"nonce2":"44"*4}
        with patch.object(w,"remote",side_effect=remote):
            self.assertEqual(w.derive(AUTH,b"\x01"*16,b"\x02"*16),(b"\x11"*16,b"\x22"*16,b"\x33"*4,b"\x44"*4))
        with patch.object(w,"remote",side_effect=[(201,{"job_id":"fake","status":"done"}),(200,{"key1":"xx"})]):
            with self.assertRaises(ValueError):w.derive(AUTH,bytes(16),bytes(16))
    def test_session(self):
        t=p.Transfer(AUTH,"192.168.1.22","1234567890123456789",spawn=launch)
        try:
            wait(t,"ready");self.assertEqual([e["id"] for e in t.public()["entries"]],[1])
            with self.assertRaises(p.TransferError):t.select(2)
            with self.assertRaises(p.TransferError):p.Transfer(AUTH,"192.168.1.23","1234567890123456789",spawn=launch)
            t.select(1);wait(t,"ready")
            pair=t.public()["pairs"][0];self.assertEqual(t.files(pair["id"]),[("savefile",b"encrypted"),("savefile.bin",b"sealed")])
            with self.assertRaises(p.TransferError):t.select(1)
            t.finish();wait(t,"finished")
            self.assertEqual(t.files(pair["id"])[1][1],b"sealed")
        finally:t.cancel()
        self.assertFalse(t.root.exists())
    def test_http(self):
        srv=g.server("127.0.0.1",0);threading.Thread(target=srv.serve_forever,daemon=True).start()
        cookie=None
        def request(method,route,body=None):
            nonlocal cookie
            conn=http.client.HTTPConnection("127.0.0.1",srv.server_port,timeout=5)
            headers={"X-Leonida-Request":"1"}
            if cookie:headers["Cookie"]=cookie
            if body is not None:headers["Content-Type"]="application/json";body=json.dumps(body)
            conn.request(method,"/api/garlic/"+route,body,headers);res=conn.getresponse();data=json.loads(res.read())
            if res.getheader("Set-Cookie"):cookie=res.getheader("Set-Cookie").split(";")[0]
            conn.close();return res.status,data
        real=p.Transfer
        try:
            with patch.object(p,"ready",return_value=True),patch.object(p,"discover",return_value=[{"ip":"192.168.1.22"}]),patch.object(p,"Transfer",side_effect=lambda auth,ip,account:real(auth,ip,account,spawn=launch)),patch.object(g,"remote",return_value=(201,{"job_id":"decrypt-test","status":"queued"})) as service:
                self.assertEqual(request("GET","ps5/status")[1]["state"],"idle")
                self.assertEqual(request("POST","ps5/start",{})[0],401)
                with g.LOCK:next(iter(g.SESSIONS.values()))["auth"]=AUTH
                self.assertEqual(request("POST","ps5/start",{"ip":"192.168.1.22","accountId":"1234567890123456789","consent":False})[0],409)
                self.assertEqual(request("POST","ps5/start",{"ip":"192.168.1.22","accountId":"1234567890123456789","consent":True})[0],200)
                with g.LOCK:t=next(iter(g.SESSIONS.values()))["transfer"]
                wait(t,"ready")
                self.assertEqual(request("POST","ps5/select",{"entry":1})[0],200);wait(t,"ready")
                pair=request("GET","ps5/status")[1]["pairs"][0]["id"]
                self.assertEqual(request("POST","ps5/decrypt",{"pair":pair,"consent":False})[0],409)
                self.assertEqual(request("POST","ps5/decrypt",{"pair":pair,"consent":True})[0],200)
                self.assertIn(b"sealed",service.call_args.args[2])
                self.assertEqual(request("POST","ps5/cancel",{})[0],200);self.assertFalse(t.root.exists())
        finally:srv.shutdown();srv.server_close()
if __name__=="__main__":unittest.main(verbosity=2)
