import os
import time

from konvix import cleanup


def test_cleanup_keeps_busy_and_recent(tmp_path, monkeypatch):
    monkeypatch.setattr(cleanup, "TEMP", tmp_path)
    monkeypatch.setattr(cleanup.db, "q", lambda *a: [{"id": 2}])  # session 2 is scanning right now
    old = time.time() - 20 * 86400
    files = {name: tmp_path / name for name in ("session1/track1.raw", "session2/track1.raw", "previews/clip9.mp4")}
    for f in files.values():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"x" * 10)
    os.utime(files["session1/track1.raw"], (old, old))
    os.utime(files["session2/track1.raw"], (old, old))

    assert cleanup.clean(older_than=14) == 10           # only the old file of the idle session
    assert not files["session1/track1.raw"].exists() and not (tmp_path / "session1").exists()
    assert files["session2/track1.raw"].exists() and files["previews/clip9.mp4"].exists()
    assert cleanup.size() == 10                          # the busy session's file isn't counted
    assert cleanup.clean() == 10 and files["session2/track1.raw"].exists()
