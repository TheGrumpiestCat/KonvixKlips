import json

from konvix import update


def test_newer():
    assert update.newer("v1.0.1", "1.0.0") and update.newer("2.0", "1.9.9")
    assert not update.newer("v1.0.0", "1.0.0") and not update.newer("v0.9", "1.0.0")
    assert not update.newer("latest", "1.0.0") and not update.newer(None, "1.0.0")


def test_status_only_trusts_this_repo(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "CACHE", tmp_path / "update.json")
    good = f"https://github.com/{update.REPO}/releases/download/v99.0.0/KonvixKlips-Setup.exe"
    update.CACHE.write_text(json.dumps({"tag": "v99.0.0", "url": good}))
    assert update.status() == {"version": "99.0.0", "url": good}
    update.CACHE.write_text(json.dumps({"tag": "v99.0.0", "url": "https://evil.example/x.exe"}))
    assert update.status() == {}
