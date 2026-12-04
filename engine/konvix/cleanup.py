"""Temporary files: extracted audio, preview videos and half-finished downloads in app data's temp folder.
Everything here can be made again (transcripts and screen events are kept in the database). Original
recordings and exported clips never live here, so they can never be deleted by this."""
import time

from . import db
from .paths import TEMP

KEEP_DAYS = 14  # files untouched for this long are deleted at start-up (spec default)


def _busy_dirs():
    """Folders a scan or export is using right now."""
    return {TEMP / f"session{r['id']}" for r in db.q("SELECT id FROM sessions WHERE status IN ('queued','running')")}


def _files(older_than=None):
    busy = _busy_dirs()
    cutoff = time.time() - older_than * 86400 if older_than is not None else None
    for f in TEMP.rglob("*"):
        if not f.is_file() or any(b in f.parents for b in busy) or (TEMP / "download") in f.parents:
            continue  # the download folder is wiped by every download itself
        st = f.stat()
        if cutoff is None or st.st_mtime < cutoff:
            yield f, st.st_size


def size():
    return sum(s for _, s in _files())


def clean(older_than=None):
    """Deletes temp files (all of them, or only those older than N days). Returns bytes freed."""
    freed = 0
    for f, s in list(_files(older_than)):
        try:
            f.unlink()
            freed += s
        except OSError:
            pass  # in use (e.g. a preview being played); skipped
    for d in sorted((d for d in TEMP.rglob("*") if d.is_dir()), reverse=True):
        try:
            d.rmdir()  # only removes empty folders
        except OSError:
            pass
    return freed
