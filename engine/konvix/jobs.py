"""One background worker that runs scans. Progress is written to the database, so closing the
browser tab never stops a scan, and reopening the page picks the progress back up."""
import gc
import logging
import queue
import re
import threading
import time
import traceback

from . import db, settings
from .paths import VERSION

log = logging.getLogger("konvix")


def report(step, technical):
    """Text for the "Copy error report" button: app version, step and the technical error. Never the Gemini
    key, and folders are cut down to the file name."""
    technical = re.sub(r"[A-Za-z]:[\\/][^\s'\"]*[\\/]([^\\/\s'\"]+)", r"\1", str(technical))
    key = settings.load()["gemini_key"]
    if key:
        technical = technical.replace(key, "[key removed]")
    return f"KonvixKlips {VERSION}\nStep: {step}\nError: {technical.strip()[:1500]}"


def technical(e):
    """The exception and the last few lines of where it happened, for an error report."""
    return "".join(traceback.format_exception(e)[-4:])


class UserError(Exception):
    """A problem we can explain in plain English. The message is shown to the user as-is; detail (e.g. ffmpeg's
    output) only goes into the error report."""

    def __init__(self, message, detail=""):
        super().__init__(message)
        self.detail = detail

    def report_text(self):
        return f"{self}\n{self.detail}" if self.detail else str(self)


class Cancelled(Exception):
    pass


class Job:
    def __init__(self, session_id, cancel_event):
        self.sid = session_id
        self.cancel = cancel_event
        self.lo, self.hi, self.name = 0.0, 1.0, ""
        self._last = 0.0

    def phase(self, name, lo, hi):
        self.name, self.lo, self.hi = name, lo, hi
        db.x("UPDATE sessions SET phase=?, progress=? WHERE id=?", name, lo, self.sid)
        self.check()

    def update(self, frac):
        """frac is 0..1 within the current phase. Writes at most twice a second."""
        now = time.monotonic()
        if now - self._last > 0.5:
            self._last = now
            p = self.lo + (self.hi - self.lo) * max(0.0, min(1.0, frac))
            db.x("UPDATE sessions SET progress=? WHERE id=?", p, self.sid)
        self.check()

    def check(self):
        if self.cancel.is_set():
            raise Cancelled()


_queue = queue.Queue()
_cancels = {}


def submit(session_id, kind, **options):
    """kind is 'scan' (whole pipeline), 'ai' (re-run Gemini on cached transcripts) or 'export'."""
    db.x("UPDATE sessions SET status='queued', job=?, phase='Waiting to start', progress=0, error=NULL WHERE id=?",
         kind, session_id)
    _cancels[session_id] = threading.Event()
    _queue.put((session_id, kind, options))


def cancel(session_id):
    ev = _cancels.get(session_id)
    if ev:
        ev.set()


def _worker():
    from . import export, notify, pipeline, screen, transcribe  # imported here: they pull in heavy libraries
    from .paths import PORT

    run = {"scan": pipeline.run_scan, "ai": pipeline.rerun_ai, "export": export.run_export}
    while True:
        sid, kind, options = _queue.get()
        job = Job(sid, _cancels[sid])
        what = "Export" if kind == "export" else "Scan"
        try:
            job.check()
            db.x("UPDATE sessions SET status='running' WHERE id=?", sid)
            run[kind](job, **options)
            db.x("UPDATE sessions SET status='done', phase='Done', progress=1 WHERE id=?", sid)
            result = "Your clips are in the export folder." if kind == "export" else "Your moments are ready to review."
        except Cancelled:
            db.x("UPDATE sessions SET status='cancelled', phase='Cancelled' WHERE id=?", sid)
            continue
        except UserError as e:
            db.x("UPDATE sessions SET status='failed', error=?, error_report=? WHERE id=?", str(e),
                 report(job.name or kind, e.report_text()), sid)
            result = f"{what} failed. Click to see why."
        except Exception as e:
            log.exception("%s %s failed during %s", kind, sid, job.name)
            db.x("UPDATE sessions SET status='failed', error=?, error_report=? WHERE id=?",
                 f"Something went wrong while {job.name.lower() or 'starting'}. Try again. If it keeps happening, "
                 "click \"Copy error report\" and paste it to whoever is helping you.",
                 report(job.name or kind, technical(e)), sid)
            result = f"{what} failed. Click to see why."
        finally:
            if _cancels.get(sid) is job.cancel:
                del _cancels[sid]
            if _queue.empty():  # idle: don't keep the speech model and text reader in memory in the tray all day
                transcribe.unload()
                screen.unload()
                gc.collect()
        name = (db.one("SELECT name FROM sessions WHERE id=?", sid) or {}).get("name", "")
        notify.toast(f"KonvixKlips: {name}", result,
                     f"http://127.0.0.1:{PORT}/#/review/{sid}")


def start():
    threading.Thread(target=_worker, daemon=True, name="scan-worker").start()
