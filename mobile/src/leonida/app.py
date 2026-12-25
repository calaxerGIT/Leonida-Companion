import pathlib, os, sys
import toga

class Leonida(toga.App):
    def startup(self):
        root = pathlib.Path(__file__).resolve().parent
        # Entrypoints and verified engine are embedded at build time.
        sys.path.insert(0,str(root / "server"))
        sys.path.insert(0,str(root / "engine"))
        import certifi
        os.environ["SSL_CERT_FILE"] = certifi.where()
        from .phone_server import start
        self.main_window = toga.MainWindow(title="Leonida")
        self.main_window.content = toga.Label("Starting Leonida…")
        self.main_window.show()
        try:
            self.server, url = start(root / "app", self.open_garlic,
                                      allow_broadcast=(root / "broadcast-enabled").is_file())
            self.webview = toga.WebView(url=url)
            self.main_window.content = self.webview
        except Exception:
            self.main_window.content = toga.Label("Leonida could not start its phone-local networking engine. Rebuild or restart the app.",style=toga.style.Pack(padding=20))
    def open_garlic(self,url):
        def open_on_main():
            from rubicon.objc import ObjCClass
            UIApplication = ObjCClass("UIApplication")
            NSURL = ObjCClass("NSURL")
            UIApplication.sharedApplication.openURL_options_completionHandler_(NSURL.URLWithString_(url), {}, None)
        self.loop.call_soon_threadsafe(open_on_main)

def main():
    return Leonida()
