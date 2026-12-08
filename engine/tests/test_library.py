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
