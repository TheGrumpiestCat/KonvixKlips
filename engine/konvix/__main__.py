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


def main():
    if already_running():
        webbrowser.open(URL)
        return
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
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")


main()
