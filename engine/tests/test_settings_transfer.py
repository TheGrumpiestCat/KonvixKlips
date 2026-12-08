import base64
import json

import pytest

from konvix import settings


@pytest.fixture
def scratch(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "FILE", tmp_path / "settings.json")
    monkeypatch.setattr(settings, "WATERMARK", tmp_path / "watermark.png")
    return tmp_path


def test_export_never_has_the_key(scratch):
    settings.save({"gemini_key": "SECRET-KEY", "sub_color": "#00ff00", "export_folder": "C:/mine"})
    settings.WATERMARK.write_bytes(settings.PNG + b"img")
    text = json.dumps(settings.export_shared())
    assert "SECRET-KEY" not in text and "gemini" not in text and "C:/mine" not in text
    assert "#00ff00" in text and "watermark_png" in text


def test_import_applies_look_and_ignores_the_rest(scratch):
    settings.save({"gemini_key": "MY-KEY"})
    data = {"konvixklips_settings": 1, "sub_color": "#123456", "sub_size": "XL", "gemini_key": "THEIR-KEY",
            "export_folder": "D:/x", "watermark_size": 30,
            "watermark_png": base64.b64encode(settings.PNG + b"img").decode()}
    s = settings.import_shared(data)
    assert s["gemini_key"] == "MY-KEY" and s["sub_color"] == "#123456" and s["watermark_size"] == 30
    assert s["sub_size"] == "M" and s["export_folder"] != "D:/x"   # bad value and PC-specific setting ignored
    assert settings.WATERMARK.read_bytes() == settings.PNG + b"img"


def test_import_refuses_other_files(scratch):
    for bad in ({}, [1], {"konvixklips_settings": 1, "watermark_png": base64.b64encode(b"GIF89a").decode()}):
        with pytest.raises(ValueError):
            settings.import_shared(bad)


def test_split_screen_is_its_own_switch(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(settings, "FILE", tmp_path / "settings.json")
    assert settings.load()["split"] is False and settings.layout(settings.load()) == "fit"  # off by default
    settings.FILE.write_text(json.dumps({"frame": "split"}))  # saved by the dropdown before it was a switch
    s = settings.load()
    assert (s["frame"], s["split"], settings.layout(s)) == ("fit", True, "split")
    assert settings.layout({**s, "split": False, "frame": "full"}) == "full"
