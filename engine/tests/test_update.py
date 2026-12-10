import time
import json

import pytest

from konvix import update


def test_newer():
    assert update.newer("v1.0.1", "1.0.0") and update.newer("2.0", "1.9.9")
    assert not update.newer("v1.0.0", "1.0.0") and not update.newer("v0.9", "1.0.0")
    assert not update.newer("latest", "1.0.0") and not update.newer(None, "1.0.0")


def test_status_only_trusts_this_repo(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "CACHE", tmp_path / "update.json")
    good = f"https://github.com/{update.REPO}/releases/download/v99.0.0/KonvixKlips-Setup.exe"
    update.CACHE.write_text(json.dumps({"tag": "v99.0.0", "url": good}))
    assert update.status() == {"version": "99.0.0", "url": good, "ready": False, "downloading": False}  # dev setup
    monkeypatch.setattr(update, "FROZEN", True)
    assert update.status()["downloading"]  # installed app: downloading by itself, no manual link
    monkeypatch.setattr(update, "_failed", True)
    assert not update.status()["downloading"]  # the download failed: offer the manual link
    monkeypatch.setattr(update, "FROZEN", False)
    update.CACHE.write_text(json.dumps({"tag": "v99.0.0", "url": "https://evil.example/x.exe"}))
    assert update.status() == {}


def test_download_rejects_a_changed_installer(tmp_path, monkeypatch):
    import hashlib
    import io
    monkeypatch.setattr(update, "FOLDER", tmp_path)
    data = b"installer bytes"
    monkeypatch.setattr(update.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(data))
    rel = {"tag": "v9.0.0", "url": "https://github.com/x", "size": len(data)}
    with pytest.raises(ValueError):
        update._download({**rel, "digest": "sha256:" + "0" * 64})
    assert not list(tmp_path.iterdir())  # wrong checksum: nothing kept
    update._download({**rel, "digest": "sha256:" + hashlib.sha256(data).hexdigest()})
    assert (tmp_path / "KonvixKlips-Setup-9.0.0.exe").read_bytes() == data


def test_check_runs_every_start_and_keeps_last_answer_when_offline(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "CACHE", tmp_path / "update.json")
    update.CACHE.write_text(json.dumps({"tag": "v1.0.3", "checked": time.time()}), "utf-8")  # checked a minute ago
    monkeypatch.setattr(update, "_fetch", lambda: {"tag": "v1.0.4", "url": "", "size": 0, "digest": ""})
    update.check()
    assert update._load()["tag"] == "v1.0.4"  # no 24-hour wait

    def offline():
        raise OSError("offline")
    monkeypatch.setattr(update, "_fetch", offline)
    update.check()
    assert update._load()["tag"] == "v1.0.4"
