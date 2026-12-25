"""Build-time preparation: fetch verified GPL engine and copy existing app assets."""
import argparse, pathlib, shutil, subprocess, tempfile
ROOT = pathlib.Path(__file__).resolve().parent
DEST = ROOT / "src/leonida"
PIN = "862ce6740520e319e2414f4bd60d872024d9d35d"
MODULES = ("dt_backend","dt_download","dt_layout","dt_metadata","dt_ppr_power",
           "dt_ppr_client","dt_psk_client","dt_console_manifest")
def prepare(source=None, broadcast=False):
    with tempfile.TemporaryDirectory() as temp:
        repo = pathlib.Path(source).resolve() if source else pathlib.Path(temp)/"engine"
        if source is None:
            subprocess.run(["git","clone","--depth","1","--branch","v0.4.31",
                            "https://github.com/earthonion/GarlicTransfer.git",str(repo)],check=True)
        head=subprocess.check_output(["git","-C",str(repo),"rev-parse","HEAD"],text=True).strip()
        if head!=PIN or subprocess.check_output(["git","-C",str(repo),"status","--porcelain","--untracked-files=no"],text=True).strip():
            raise SystemExit("Unexpected or modified transfer engine; refusing to package.")
        engine=DEST/"engine"; app=DEST/"app"; server=DEST/"server"
        for target in (engine,app,server):
            if target.exists(): shutil.rmtree(target)
        (engine/"poc").mkdir(parents=True)
        (engine/"poc/__init__.py").write_text("# Pinned GarlicTransfer package.\n")
        for mod in MODULES:
            shutil.copy2(repo/"poc"/(mod+".py"),engine/"poc"/(mod+".py"))
        # Exact upstream explicit IPv4 mode never needs psutil. Make the unused
        # auto-interface dependency lazy so iOS does not need a psutil wheel.
        p=engine/"poc/dt_backend.py"; s=p.read_text()
        old="import psutil\n"; start='    resolved["preferIpv6"] = False\n    try:'
        if s.count(old)!=1 or s.count(start)!=1: raise SystemExit("Upstream module changed")
        p.write_text(s.replace(old,"",1).replace(start,'    resolved["preferIpv6"] = False\n    import psutil\n    try:',1))
        shutil.copy2(repo/"LICENSE",engine/"LICENSE")
        (engine/"REVISION").write_text(PIN+"\n")
        (engine/"MODIFICATIONS.txt").write_text("GarlicTransfer v0.4.31, GPL-3.0. Original: https://github.com/earthonion/GarlicTransfer/tree/"+PIN+"\nModification: defer psutil import for IPv4-only mobile mode. See prepare.py and phone_transfer.py for the complete changes.\n")
        shutil.copytree(ROOT.parent/"app",app)
        server.mkdir()
        for name in ("garlic_bridge.py","ps5_worker.py","ps5_transfer.py","setup_ps5.py"):
            shutil.copy2(ROOT.parent/"server"/name,server/name)
        marker=DEST/"broadcast-enabled"
        if broadcast:
            import tomllib
            config=tomllib.loads((ROOT/"pyproject.toml").read_text())
            entitlement=config["tool"]["briefcase"]["app"]["leonida"]["iOS"]["app"].get("entitlement",{})
            if entitlement.get("com.apple.developer.networking.multicast") is not True:
                raise SystemExit("Enable the Apple-approved multicast entitlement in pyproject.toml first.")
            marker.touch()
        else: marker.unlink(missing_ok=True)
        print("Verified mobile source staged. Use Briefcase on a Mac to build and sign.")
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("--engine-source"); p.add_argument("--broadcast",action="store_true")
    args=p.parse_args(); prepare(args.engine_source,args.broadcast)
