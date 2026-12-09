"""The Library tab: exported clips, recordings, and downloaded videos not scanned yet. Deleting a clip moves it
to the Recycle Bin, so a mistake can be undone. Sessions whose recording is gone are removed with their leftovers."""
import ctypes
import os
import shutil
import subprocess
from ctypes import wintypes
from pathlib import Path

from . import db, download, media
from .jobs import UserError

VIDEO = {".mp4", ".mkv", ".mov", ".webm", ".flv", ".ts", ".avi", ".m4v"}


def purge_missing():
    """Removes sessions whose recording was moved or deleted: found moments, transcripts, previews, extracted audio.
    Exported clips stay (in their folder and in the Library). If the recording's folder is gone too (an unplugged
    drive), the session is kept, so plugging the drive back in finds everything as it was."""
    for s in db.q("SELECT id, path FROM sessions WHERE status IS NULL OR status NOT IN ('queued','running')"):
        p = Path(s["path"])
        if p.is_file() or not p.parent.is_dir():
            continue
        for c in db.q("SELECT id FROM candidates WHERE session_id=?", s["id"]):
            media.preview_path(c["id"]).unlink(missing_ok=True)
        shutil.rmtree(media.raw_path(s["id"], 0).parent, ignore_errors=True)
        db.x("DELETE FROM candidates WHERE session_id=? AND export_path IS NULL", s["id"])
        # exported clips lose their session, so a new session that gets the same id never picks them up
        db.x("UPDATE candidates SET session_id=NULL WHERE session_id=?", s["id"])
        db.x("DELETE FROM transcripts WHERE session_id=?", s["id"])
        db.x("DELETE FROM sessions WHERE id=?", s["id"])


def recordings():
    """Recordings with a session (newest first) and downloaded videos that haven't been scanned yet."""
    purge_missing()
    rows = db.q("SELECT s.id, s.name, s.path, s.game, s.created, s.status, s.duration, "
                "(SELECT COUNT(*) FROM candidates c WHERE c.session_id=s.id AND c.export_path IS NOT NULL) AS exported "
                "FROM sessions s ORDER BY s.id DESC")
    used = {os.path.normcase(r["path"]) for r in rows}
    out = []
    for r in rows:
        p = Path(r.pop("path"))  # full paths stay in the engine
        out.append({**r, "size": p.stat().st_size if p.is_file() else None})  # None = its drive isn't connected
    downloads = []
    folder = download.folder()
    if folder.is_dir():
        for f in folder.iterdir():
            if f.suffix.lower() in VIDEO and f.is_file() and os.path.normcase(str(f)) not in used:
                st = f.stat()
                downloads.append({"name": f.name, "size": st.st_size, "made": st.st_mtime})
    return out, sorted(downloads, key=lambda d: -d["made"])


def download_path(name):
    """A video in the Downloads folder, by file name only (the browser never sends a folder)."""
    p = download.folder() / str(name)
    if p.name != name or p.suffix.lower() not in VIDEO or not p.is_file():
        raise UserError("That video isn't in the Downloads folder any more.")
    return p


def recording_path(sid):
    r = db.one("SELECT path FROM sessions WHERE id=?", sid)
    p = Path(r["path"]) if r else None
    if not p or not p.is_file():
        raise UserError("That recording isn't there any more. It may have been moved or deleted.")
    return p


def reveal(p):
    # A plain string, so Explorer gets /select,"path" exactly (it reads its own command line, and names can hold commas).
    subprocess.Popen(f'explorer /select,"{p}"')


def clips():
    """Exported clips whose file is still there, newest first."""
    rows = db.q("SELECT c.id, c.export_path, s.id AS session_id, s.name AS session, s.game FROM candidates c "
                "LEFT JOIN sessions s ON s.id=c.session_id WHERE c.export_path IS NOT NULL")
    out = []
    for r in rows:
        p = Path(r.pop("export_path"))
        if p.is_file():
            st = p.stat()
            out.append({**r, "file": p.name, "size": st.st_size, "made": st.st_mtime})
    return sorted(out, key=lambda c: -c["made"])


def path(cid):
    """The file of one exported clip. Only paths the export wrote are ever used, never one from the browser."""
    r = db.one("SELECT export_path FROM candidates WHERE id=?", cid)
    p = Path(r["export_path"]) if r and r["export_path"] else None
    if not p or not p.is_file():
        raise UserError("That clip isn't there any more. It may have been moved or deleted in File Explorer.")
    return p


def show(cid):
    reveal(path(cid))


class _FileOp(ctypes.Structure):  # SHFILEOPSTRUCTW
    _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
                ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_uint16), ("fAnyOperationsAborted", wintypes.BOOL),
                ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]


def delete(cid):
    p = path(cid)
    # FO_DELETE with ALLOWUNDO (Recycle Bin), NOCONFIRMATION, SILENT, NOERRORUI. pFrom must end in two NULs.
    op = _FileOp(None, 3, str(p) + "\0", None, 0x40 | 0x10 | 0x04 | 0x400, False, None, None)
    if ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) or op.fAnyOperationsAborted or p.exists():
        raise UserError(f"Couldn't delete '{p.name}'. Is it open in another program? Close it and try again.")
    db.x("UPDATE candidates SET export_path=NULL WHERE id=?", cid)
