"""The Library tab: exported clips. Deleting moves the file to the Recycle Bin, so a mistake can be undone."""
import ctypes
import subprocess
from ctypes import wintypes
from pathlib import Path

from . import db
from .jobs import UserError


def clips():
    """Exported clips whose file is still there, newest first."""
    rows = db.q("SELECT c.id, c.export_path, s.id AS session_id, s.name AS session, s.game FROM candidates c "
                "JOIN sessions s ON s.id=c.session_id WHERE c.export_path IS NOT NULL")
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
    # A plain string, so Explorer gets /select,"path" exactly (it reads its own command line, and names can hold commas).
    subprocess.Popen(f'explorer /select,"{path(cid)}"')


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
