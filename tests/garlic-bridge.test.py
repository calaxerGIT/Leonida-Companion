"""Offline tests with fake GarlicSaves upstream; no account or real save transmitted."""
import io,json,http.client,os,sys,tempfile,threading,time,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"server"))
import garlic_bridge as g

def archive():
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w") as z:
        z.writestr("slot/SARC0004",b"JSAV"+bytes(80))
        z.writestr("slot/sce_sys/param.sfo",b"private metadata")
        z.writestr("../foreign.txt",b"never extracted")
        z.writestr("irrelevant.json",b"not JSON")
        z.writestr("example/SARC0007",b"ASAV"+bytes(400))
    return b.getvalue()

class BridgeTests(unittest.TestCase):
    def test_multipart_and_slots(self):
        raw,ct=g.make_multipart([("savedata",b"encrypted"),("savedata.bin",b"sealed")])
        self.assertIn(b"decrypt",raw)
        # The client has no operation parameter; strip the server-added form field for an incoming test.
        boundary=ct.split("boundary=")[1].encode()
        split=raw.find(b"--"+boundary,2)
        files=g.decode_upload(raw[split:],ct)
        self.assertEqual(files,[("savedata",b"encrypted"),("savedata.bin",b"sealed")])
        self.assertEqual([f["name"] for f in g.result_slots(archive())],["SARC0004","SARC0007"])
        self.assertEqual(g.slot_bytes(archive(),"0")[1],b"JSAV"+bytes(80))
        with self.assertRaises(g.BridgeError):g.slot_bytes(archive(),"2")

    def test_http_flow(self):
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td);(folder/"SARC0004").write_bytes(b"JSAV"+bytes(80));(folder/"raw.txt").write_bytes(b"JSAV"+bytes(80))
            with g.LOCK:g.SESSIONS.clear()
            srv=g.server("127.0.0.1",0,export_dir=folder)
            t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
            calls=[]
            def upstream(method,route,payload=None,content_type=None,auth=None,binary=False):
                calls.append((method,route,auth))
                if route.endswith("device/code"):return 200,{"device_code":"private-device","user_code":"ABCD-EFGH","verification_uri":"https://garlicsaves.com/device?code=ABCD-EFGH","expires_in":600,"interval":3}
                if route.endswith("device/token"):
                    self.assertEqual(json.loads(payload),{"device_code":"private-device"})
                    return 200,{"worker_key":"secret-worker-key","installation_id":"test-installation","username":"test-user"}
                self.assertEqual(auth,{"worker_key":"secret-worker-key","installation_id":"test-installation"})
                if route=="/api/v1/jobs":
                    self.assertIn(b'name="operation"\r\n\r\ndecrypt',payload)
                    self.assertIn(b'filename="savedata.bin"',payload)
                    return 201,{"job_id":"job-123","status":"queued"}
                if route.endswith("/result"):return 200,archive()
                if route.endswith("job-123"):return 200,{"status":"done"}
                raise AssertionError(route)
            cookie=None
            def req(method,route,body=None,headers=None,cookie_ok=True):
                nonlocal cookie
                conn=http.client.HTTPConnection("127.0.0.1",srv.server_port,timeout=10)
                h={"X-Leonida-Request":"1"}
                if cookie and cookie_ok:h["Cookie"]=cookie
                if headers:h.update(headers)
                conn.request(method,"/api/garlic/"+route,body=body,headers=h)
                r=conn.getresponse();raw=r.read()
                if r.getheader("Set-Cookie") and cookie_ok:cookie=r.getheader("Set-Cookie").split(";")[0]
                status=r.status;conn.close()
                return status,raw
            try:
                with patch.object(g,"remote",side_effect=upstream):
                    self.assertEqual(req("GET","session",headers={"Origin":"https://evil.example"})[0],403)
                    st,raw=req("GET","session");self.assertEqual(st,200);self.assertFalse(json.loads(raw)["connected"])
                    self.assertTrue(json.loads(raw)["exports_enabled"])
                    self.assertEqual([x["name"] for x in json.loads(req("GET","exports")[1])["files"]],["SARC0004"])
                    self.assertEqual(req("GET","export/SARC0004")[1][:4],b"JSAV")
                    self.assertEqual(req("GET","export/..%2Fraw.txt")[0],404)
                    st,raw=req("POST","connect",b"{}");self.assertEqual(st,200);self.assertNotIn(b"private-device",raw)
                    st,raw=req("POST","authorize",b"{}");self.assertEqual(json.loads(raw)["status"],"pending");self.assertEqual(len(calls),1)
                    for s in g.SESSIONS.values():s["challenge"]["next"]=0
                    st,raw=req("POST","authorize",b"{}");self.assertEqual(json.loads(raw)["status"],"connected");self.assertNotIn(b"secret-worker-key",raw)
                    raw,ct=g.make_multipart([("savedata",b"encrypted"),("savedata.bin",b"sealed")]);boundary=ct.split("boundary=")[1].encode();body=raw[raw.find(b"--"+boundary,2):]
                    st,raw=req("POST","decrypt",body,{"Content-Type":ct});self.assertEqual(st,200);self.assertEqual(json.loads(raw)["status"],"queued")
                    st,raw=req("GET","job");self.assertEqual(st,200);self.assertEqual(json.loads(raw)["slots"][0]["name"],"SARC0004")
                    self.assertEqual(req("GET","slot/0")[1][:4],b"JSAV")
                    self.assertEqual(req("GET","result")[1],archive())
                    self.assertEqual(req("GET","slot/0",cookie_ok=False)[0],401)
                    self.assertEqual(req("POST","disconnect",b"{}")[0],200)
                    self.assertFalse(json.loads(req("GET","session")[1])["connected"]);self.assertEqual(req("GET","result")[0],401)
            finally:
                srv.shutdown();srv.server_close();t.join(5)
                with g.LOCK:g.SESSIONS.clear()

    def test_safety_limits(self):
        with self.assertRaises(ValueError):g.server("0.0.0.0",0)
        with self.assertRaises(g.BridgeError):g.safe_name('bad\r\nname')
        with self.assertRaises(g.BridgeError):g.remote("GET","/anything")
        with self.assertRaises(g.BridgeError):g.decode_upload(b"bad","text/plain")
        with self.assertRaises(g.BridgeError):g.require_auth({})
        with patch.object(g,"remote_json",return_value=(200,{"verification_uri":"https://evil.example/","user_code":"123","device_code":"abc"})):
            with self.assertRaises(g.BridgeError):g.start_device({})
if __name__=="__main__":unittest.main(verbosity=2)
