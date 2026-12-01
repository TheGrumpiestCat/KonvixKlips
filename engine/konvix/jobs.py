"""One background worker that runs scans. Progress is written to the database, so closing the
browser tab never stops a scan, and reopening the page picks the progress back up."""
import logging
import queue
import threading
import time

from . import db

log = logging.getLogger("konvix")


class UserError(Exception):
    """A problem we can explain in plain English. The message is shown to the user as-is."""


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


def submit(session_id, kind):
    """kind is 'scan' (whole pipeline) or 'ai' (re-run Gemini on cached transcripts)."""
    db.x("UPDATE sessions SET status='queued', phase='Waiting to start', progress=0, error=NULL WHERE id=?",
         session_id)
    _cancels[session_id] = threading.Event()
    _queue.put((session_id, kind))


def cancel(session_id):
    ev = _cancels.get(session_id)
    if ev:
        ev.set()


def _worker():
    from . import pipeline  # imported here: it pulls in heavy libraries

    while True:
        sid, kind = _queue.get()
        job = Job(sid, _cancels[sid])
        try:
            job.check()
            db.x("UPDATE sessions SET status='running' WHERE id=?", sid)
            (pipeline.run_scan if kind == "scan" else pipeline.rerun_ai)(job)
            db.x("UPDATE sessions SET status='done', phase='Done', progress=1 WHERE id=?", sid)
        except Cancelled:
            db.x("UPDATE sessions SET status='cancelled', phase='Cancelled' WHERE id=?", sid)
        except UserError as e:
            db.x("UPDATE sessions SET status='failed', error=? WHERE id=?", str(e), sid)
        except Exception as e:
            log.exception("scan %s failed during %s", sid, job.name)
            db.x("UPDATE sessions SET status='failed', error=? WHERE id=?",
                 f"Something went wrong while {job.name.lower() or 'starting'}. "
                 f"Try scanning again; if it keeps happening, copy this message to Claude. ({type(e).__name__}: {e})",
                 sid)


def start():
    threading.Thread(target=_worker, daemon=True, name="scan-worker").start()
