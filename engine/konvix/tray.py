"""The orange K by the clock while KonvixKlips runs. The installed app has no window of its own, so this is how you
reopen the page or quit. Click it to open KonvixKlips; right-click for Quit."""
import logging
import os
import subprocess
import threading
import webbrowser

from .paths import UI_DIST

log = logging.getLogger("konvix")


def quit_app():
    # Ends the engine and anything it started (ffmpeg, the downloader), so nothing keeps running unseen.
    subprocess.Popen(["taskkill", "/F", "/T", "/PID", str(os.getpid())], creationflags=subprocess.CREATE_NO_WINDOW)


def start(url):
    try:
        import pystray
        from PIL import Image

        try:
            image = Image.open(UI_DIST / "favicon.png")
        except OSError:
            image = Image.new("RGB", (64, 64), "#ff7a1a")
        icon = pystray.Icon("KonvixKlips", image, "KonvixKlips", menu=pystray.Menu(
            pystray.MenuItem("Open KonvixKlips", lambda: webbrowser.open(url), default=True),
            pystray.MenuItem("Quit KonvixKlips", quit_app)))
        threading.Thread(target=icon.run, daemon=True, name="tray").start()
    except Exception:  # no tray is no reason not to run; the page still works
        log.exception("couldn't show the tray icon")
