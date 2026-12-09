import pytest

from konvix import library, screen, transcribe
from konvix.jobs import UserError


def test_library_lists_only_files_still_there(tmp_path, monkeypatch):
    here, gone = tmp_path / "a.mp4", tmp_path / "b.mp4"
    here.write_bytes(b"x" * 5)
    rows = [{"id": 1, "export_path": str(here), "session_id": 3, "session": "rec.mkv", "game": "Other"},
            {"id": 2, "export_path": str(gone), "session_id": 3, "session": "rec.mkv", "game": "Other"}]
    monkeypatch.setattr(library.db, "q", lambda *a: [dict(r) for r in rows])
    assert [(c["id"], c["file"], c["size"]) for c in library.clips()] == [(1, "a.mp4", 5)]

    monkeypatch.setattr(library.db, "one", lambda sql, cid: {"export_path": rows[cid - 1]["export_path"]})
    assert library.path(1) == here
    with pytest.raises(UserError):
        library.path(2)  # moved or deleted in File Explorer


def test_idle_unload_frees_models():
    transcribe._model, transcribe._model_name, screen._ocr = object(), "small", object()
    transcribe.unload()
    screen.unload()
    assert transcribe._model is None and transcribe._model_name is None and screen._ocr is None


def test_purge_removes_moved_recordings_but_keeps_exports_and_unplugged_drives(tmp_path, monkeypatch):
    from konvix import db, media
    monkeypatch.setattr(db, "DATA", tmp_path)
    monkeypatch.setattr(db._local, "c", None, raising=False)
    monkeypatch.setattr(media, "TEMP", tmp_path / "temp")
    db.init()
    here, moved = tmp_path / "here.mkv", tmp_path / "moved.mkv"
    here.write_bytes(b"x")
    unplugged = tmp_path / "no-such-drive" / "rec.mkv"
    for path in (here, moved, unplugged):
        db.x("INSERT INTO sessions(name, path, tracks, status) VALUES (?,?,'[]','done')", path.name, str(path))
    gone = db.one("SELECT id FROM sessions WHERE path=?", str(moved))["id"]
    db.x("INSERT INTO candidates(session_id, export_path) VALUES (?, 'C:/clips/a.mp4')", gone)
    db.x("INSERT INTO candidates(session_id) VALUES (?)", gone)
    db.x("INSERT INTO transcripts VALUES (?, 0, 0, 1, 'small', '[]')", gone)
    (tmp_path / "temp" / f"session{gone}").mkdir(parents=True)

    library.purge_missing()

    assert {s["name"] for s in db.q("SELECT name FROM sessions")} == {"here.mkv", "rec.mkv"}
    assert db.q("SELECT session_id, export_path FROM candidates") == [{"session_id": None, "export_path": "C:/clips/a.mp4"}]
    assert not db.q("SELECT 1 FROM transcripts") and not (tmp_path / "temp" / f"session{gone}").exists()
    db.conn().close()
