import pathlib, threading, functools, http.server
import toga

class Static(http.server.SimpleHTTPRequestHandler):
    def list_directory(self, path):
        self.send_error(403)
    def log_message(self, *args):
        pass

class Leonida(toga.App):
    def startup(self):
        root = pathlib.Path(__file__).parent / "app"
        handler = functools.partial(Static, directory=str(root))
        self.main_window = toga.MainWindow(title="Leonida")
        try:
            self.server = http.server.ThreadingHTTPServer(("127.0.0.1",18765), handler)
            threading.Thread(target=self.server.serve_forever,daemon=True).start()
            self.main_window.content = toga.WebView(url="http://127.0.0.1:18765/")
        except OSError:
            self.main_window.content = toga.Label("Local port unavailable. Restart Leonida.")
        self.main_window.show()

def main():
    return Leonida()
