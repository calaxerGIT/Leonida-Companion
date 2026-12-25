"""Read-only adapter for the independent GarlicTransfer backend (no desktop UI)."""
import json, sys, pathlib, re, time, secrets
from garlic_bridge import remote, api_error, BridgeError

def derive(auth, client, server):
    if len(client)!=16 or len(server)!=16:
        raise ValueError("Invalid session challenge")
    boundary="LeoPPR-"+secrets.token_hex(16)
    fields={"operation":"ppr_derive","client_value":client.hex(),"server_value":server.hex()}
    body="".join(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n' for k,v in fields.items())+f'--{boundary}--\r\n'
    status,data=remote("POST","/api/v1/jobs",body.encode("ascii"),"multipart/form-data; boundary="+boundary,auth)
    if status!=201: raise api_error(status)
    job=data.get("job_id")
    if not isinstance(job,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}",job):
        raise ValueError("Invalid PPR job ID")
    deadline=time.monotonic()+120
    while data.get("status")!="done":
        if data.get("status") not in ("queued","running") or time.monotonic()>=deadline:
            raise ValueError("GarlicSaves transfer authorization failed or timed out")
        time.sleep(3)
        status,data=remote("GET",f"/api/v1/jobs/{job}",auth=auth)
        if status!=200:raise api_error(status)
    status,result=remote("GET",f"/api/v1/jobs/{job}/result",auth=auth)
    if status!=200: raise api_error(status)
    values=[]
    for name,length in (("key1",32),("key2",32),("nonce1",8),("nonce2",8)):
        val=result.get(name)
        if not isinstance(val,str) or not re.fullmatch(r"[0-9A-Fa-f]{"+str(length)+"}",val):
            raise ValueError("Invalid PPR result")
        values.append(bytes.fromhex(val))
    return tuple(values)

def run():
    # Credentials and account ID arrive on a private pipe, never argv or disk.
    first=json.loads(sys.stdin.readline())
    root=pathlib.Path(first["engine"]).resolve(strict=True)
    sys.path.insert(0,str(root))
    from poc import dt_backend,dt_download,dt_layout
    auth=first["auth"]; options=first["options"]; output=pathlib.Path(options["output"]).resolve()
    # Replace the engine's external oracle connection with Leonida's authenticated HTTPS API.
    def oracle(_host,_port,client,server):
        try:return derive(auth,client,server)
        except Exception:
            dt_backend.emit("pprError")
            raise
    dt_download.derive_with_oracle=oracle
    emit=dt_backend.emit
    # Refuse oversized payloads before the engine writes each kept file.
    download_entry=dt_backend.download_entry
    accounted={}
    def limited(channel,entry_id,destination,package_only=False,on_progress=None):
        def progress(row):
            key=(entry_id,row.get("path"))
            if key not in accounted:
                total=row.get("total")
                if type(total)!=int or total<0 or sum(accounted.values())+total>64*1024*1024:
                    raise ValueError("Transfer exceeds local quota")
                accounted[key]=total
            if on_progress:on_progress(row)
        return download_entry(channel,entry_id,destination,package_only=package_only,on_progress=progress)
    dt_backend.download_entry=limited
    # Limit disclosed paths to the isolated transfer directory.
    def forward(kind, **val):
        if kind=="downloaded":
            files=[]
            for ident in val.get("entryIds",[]):
                manifest=dt_layout.entry_manifest(output,ident)
                data=json.loads(manifest.read_text())
                for item in data.get("files",[]):
                    q=dt_layout.existing_payload(output,ident,item)
                    if q is None:continue
                    p=pathlib.Path(q)
                    if p.is_symlink() or not p.is_file():continue
                    p=p.resolve()
                    if not p.is_relative_to(output):continue
                    files.append({"entry":ident,"path":str(p.relative_to(output))})
            emit("localFiles",files=files)
        emit(kind,**val)
    dt_backend.emit=forward
    try:
        dt_backend.download(options)
    except Exception:
        # The parent deliberately does not relay raw engine logs to the browser.
        emit("error",message="Transfer interrupted")
        raise SystemExit(1)

if __name__=="__main__":run()
