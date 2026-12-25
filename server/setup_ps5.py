"""Install the pinned headless PS5 engine with git and a private Python environment."""
import pathlib, subprocess, sys, venv
ROOT=pathlib.Path(__file__).resolve().parent
ENGINE=ROOT/"ps5-engine"
PIN="862ce6740520e319e2414f4bd60d872024d9d35d"
def interpreter():
    return ROOT/"ps5-venv"/("Scripts/python.exe" if sys.platform=="win32" else "bin/python")
def main():
    if not ENGINE.exists():
        subprocess.run(["git","clone","--depth","1","--branch","v0.4.31","https://github.com/earthonion/GarlicTransfer.git",str(ENGINE)],check=True)
    head=subprocess.check_output(["git","-C",str(ENGINE),"rev-parse","HEAD"],text=True).strip()
    if head!=PIN:raise SystemExit("Unexpected engine revision. Review the official upstream checkout before proceeding.")
    if subprocess.check_output(["git","-C",str(ENGINE),"status","--porcelain","--untracked-files=no"],text=True).strip():
        raise SystemExit("Engine source has local changes; refuse to install.")
    if not interpreter().exists():venv.EnvBuilder(with_pip=True).create(ROOT/"ps5-venv")
    subprocess.run([str(interpreter()),"-m","pip","install","-r",str(ENGINE/"requirements.txt")],check=True)
    subprocess.run([str(interpreter()),"-c","import poc.dt_backend, poc.dt_layout"],cwd=ENGINE,check=True)
    (ROOT/"ps5-engine-ready.txt").write_text(PIN+"\n")
    print("PS5 engine ready. Launch server/garlic_bridge.py normally.")
if __name__=="__main__":main()
