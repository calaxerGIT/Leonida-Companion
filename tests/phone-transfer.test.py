"""Exercise the real pinned backend's download-session contract without a console."""
import http.client, json, pathlib, sqlite3, sys, threading, time, unittest, urllib.parse
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parents[1]
M=ROOT/"mobile/src/leonida"
sys.path[:0]=[str(M/"engine"),str(M/"server"),str(M.parent)]
from leonida import phone_transfer as phone, phone_server
import ps5_transfer as base
from poc import dt_backend as backend, dt_download, dt_layout
import garlic_bridge as g

AUTH={"worker_key":"synthetic","installation_id":"test"}
PATH="/user/home/00000001/savedata_prospero/PPSA12345"
class Channel:
    def __init__(self,*a,**k): pass
    def request(self,*a):return 1
    def response(self,*a):return 0,b""
    def close(self):pass
def metadata(channel,out):
    f=dt_layout.metadata_file(out,for_write=True);f.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(f) as db:
        db.execute("CREATE TABLE dir_entry_info_tbl(id,path,actual_size,target_type)")
        db.executemany("INSERT INTO dir_entry_info_tbl VALUES (?,?,?,?)",[(1,PATH,20,3),(2,"/profile",10,0)])
        db.execute("CREATE TABLE user_info_tbl(user_id,user_name,login_id,online_id)")
        db.execute("INSERT INTO user_info_tbl VALUES (1,'Test owner','','')")
def selected(channel,entry,output,package_only=False,on_progress=None):
    assert entry==1 and not package_only
    files=[]
    for name,blob in [("savefile",b"encrypted"),("savefile.bin",b"sealed")]:
        p=PATH+"/"+name
        on_progress({"path":p,"total":len(blob),"received":0})
        q=dt_layout.payload_directory(output,entry,p)/name;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(blob)
        files.append({"path":p,"file":name,"header":"00","size":len(blob)})
    manifest=dt_layout.entry_manifest(output,entry,for_write=True);manifest.parent.mkdir(parents=True,exist_ok=True)
    manifest.write_text(json.dumps({"files":files,str(entry):{"files":files,"final_header":"00"}}))
def wait(t,state):
    for _ in range(200):
        if t.public()["state"]==state:return
        if t.public()["state"]=="error":break
        time.sleep(.01)
    raise AssertionError(t.public())
def mocks():
    return patch.multiple(backend,
        launch_console=lambda *a,**k:b"HTTP/1.1 200 OK\nhost-id:123456789ABC\nsystem-version:14230000\n",
        DtChannel=Channel,open_data_channel=lambda *a:Channel(),download_metadata=metadata,
        save_user_registry=lambda *a:None,download_entry=selected)
class Tests(unittest.TestCase):
    def test_real_imports_and_readonly_session(self):
        self.assertTrue(phone.ready())
        with mocks():
            t=phone.Transfer(AUTH,"192.168.1.22","1234567890123456789")
            try:
                wait(t,"ready")
                self.assertEqual([x["id"] for x in t.public()["entries"]],[1])
                with self.assertRaises(base.TransferError):t.select(2)
                with self.assertRaises(base.TransferError):phone.Transfer(AUTH,"192.168.1.22","123")
                t.select(1);wait(t,"ready")
                pair=t.public()["pairs"][0]
                self.assertEqual(t.files(pair["id"]),[("savefile",b"encrypted"),("savefile.bin",b"sealed")])
                t.finish();wait(t,"finished");t.worker.join(3)
                self.assertFalse(t.worker.is_alive())
            finally:t.cancel()
            self.assertFalse(t.root.exists())
    def test_cancellation_releases_worker(self):
        with mocks():
            t=phone.Transfer(AUTH,"192.168.1.22","123")
            wait(t,"ready"); t.cancel();t.worker.join(3)
            self.assertFalse(t.worker.is_alive());self.assertFalse(t.root.exists())
            self.assertFalse(base.ACTIVE.locked())
    def test_phone_transport_token_and_api(self):
        opened=[]
        old_discover,old_ready,old_transfer=base.discover,base.ready,base.Transfer
        old_app=g.APP
        with patch.object(base,"discover",return_value=[{"ip":"192.168.1.22"}]):
            srv,url=phone_server.start(ROOT/"app",opened.append,port=0)
            token=urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["native"][0]
            cookie=None
            def req(m,r,b=None,credential=True):
                nonlocal cookie
                c=http.client.HTTPConnection("127.0.0.1",srv.server_port,timeout=5)
                h={"X-Leonida-Request":"1"}
                if credential:h["X-Leonida-Native"]=token
                if cookie:h["Cookie"]=cookie
                if b is not None:h["Content-Type"]="application/json";b=json.dumps(b)
                c.request(m,"/api/garlic/"+r,b,h);res=c.getresponse();data=json.loads(res.read())
                if res.getheader("Set-Cookie"):cookie=res.getheader("Set-Cookie").split(";")[0]
                c.close();return res.status,data
            try:
                self.assertEqual(req("GET","session",credential=False)[0],403)
                self.assertTrue(req("GET","native/status")[1]["engine"])
                self.assertEqual(req("GET","native/status")[1]["scan"],"sweep")
                self.assertEqual(req("POST","ps5/discover",{"ip":""})[0],409)
                self.assertEqual(req("POST","ps5/discover",{"ip":"192.168.1.22"})[0],200)
                self.assertEqual(req("POST","native/open",{"url":"https://example.com"})[0],400)
                self.assertEqual(req("POST","native/open",{"url":"https://garlicsaves.com/authorize"})[0],200)
                self.assertEqual(opened,["https://garlicsaves.com/authorize"])
                self.assertTrue(req("GET","session")[1]["available"])
                self.assertEqual(req("POST","ps5/start",{})[0],401)
                with g.LOCK:next(iter(g.SESSIONS.values()))["auth"]=AUTH
                with mocks():
                    self.assertEqual(req("POST","ps5/start",{"ip":"192.168.1.22","accountId":"123","consent":True})[0],200)
                    with g.LOCK:t=next(iter(g.SESSIONS.values()))["transfer"]
                    wait(t,"ready")
                    self.assertEqual(req("POST","ps5/select",{"entry":1})[0],200);wait(t,"ready")
                    pair=t.public()["pairs"][0]["id"]
                    with patch.object(g,"remote",return_value=(201,{"job_id":"test","status":"queued"})) as upstream:
                        self.assertEqual(req("POST","ps5/decrypt",{"pair":pair,"consent":False})[0],409)
                        self.assertEqual(req("POST","ps5/decrypt",{"pair":pair,"consent":True})[0],200)
                        self.assertIn(b"sealed",upstream.call_args.args[2])
                    self.assertEqual(req("POST","ps5/cancel",{})[0],200);t.worker.join(3)
            finally:srv.shutdown();srv.server_close()
        base.ready,base.Transfer,base.discover=old_ready,old_transfer,old_discover
        g.APP=old_app
if __name__=="__main__": unittest.main(verbosity=2)
