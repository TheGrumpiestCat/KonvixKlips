from konvix import settings, update


def test_installer_note_is_kept_once(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "ROOT", tmp_path)
    saved = {}
    monkeypatch.setattr(settings, "save", saved.update)
    (tmp_path / "updated_from.txt").write_text("1.0.1\r\n", "utf-8")
    update.note_upgrade()
    assert saved == {"updated_from": "1.0.1"} and not (tmp_path / "updated_from.txt").exists()

    (tmp_path / "updated_from.txt").write_text("not a version", "utf-8")
    saved.clear()
    update.note_upgrade()
    assert saved == {}
    update.note_upgrade()  # no file: nothing happens
