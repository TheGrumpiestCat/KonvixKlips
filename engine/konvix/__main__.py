"""`python -m konvix` starts the engine and opens the browser. If it's already running, just opens the browser."""
import json
import logging
import threading
import urllib.request
import webbrowser

from .paths import DATA, PORT

URL = f"http://127.0.0.1:{PORT}"


def already_running():
    try:
        with urllib.request.urlopen(URL + "/api/ping", timeout=1) as r:
            return json.load(r).get("app") == "KonvixKlips"
    except OSError:
        return False


def windows_tuning():
    """Below-normal priority: scans and exports (ffmpeg inherits it) give way to games and whatever you're doing,
    and still run at full speed when the PC is otherwise idle. Per-monitor DPI awareness: the file picker is
    sharp on scaled (125%+) screens instead of blurry."""
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), 0x4000)  # BELOW_NORMAL_PRIORITY_CLASS
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PROCESS_PER_MONITOR_DPI_AWARE
    except (AttributeError, OSError):
        pass  # not Windows, or already set


def main():
    if already_running():
        webbrowser.open(URL)
        return
    windows_tuning()
    logging.basicConfig(filename=DATA / "engine.log", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("asyncio").setLevel(logging.CRITICAL)  # a closed browser tab logs harmless connection resets
    from . import update
    from .paths import FROZEN

    if FROZEN:
        update.tidy()
        if update.install():  # a downloaded update installs now; the installer starts KonvixKlips again after
            return
        update.note_upgrade()
    import uvicorn

    from . import cleanup, db, jobs, library, tray
    from .main import app

    db.init()
    library.purge_missing()
    cleanup.clean(older_than=cleanup.KEEP_DAYS)
    jobs.start()
    update.start()
    threading.Timer(1.5, webbrowser.open, [URL]).start()
    tray.start(URL)
    print(f"KonvixKlips is running at {URL}\nClose this window, or right-click the K by the clock and Quit.")
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning", server_header=False)


main()
