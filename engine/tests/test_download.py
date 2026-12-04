from konvix import download, jobs


def test_only_youtube_and_twitch_links():
    assert download.check_url(" https://www.youtube.com/watch?v=abc ") == "https://www.youtube.com/watch?v=abc"
    assert download.check_url("https://youtu.be/abc")
    assert download.check_url("https://www.twitch.tv/videos/123")
    assert not download.check_url("https://evil-youtube.com/x")
    assert not download.check_url("file:///C:/x.mp4")
    assert not download.check_url("--exec calc")


def test_errors_are_explained():
    msg, update = download.explain("ERROR: [youtube] abc: Private video. Sign in if you've been granted access")
    assert "private" in msg and not update
    msg, update = download.explain("ERROR: unable to download video data: HTTP Error 403: Forbidden")
    assert update
    assert download.explain("something odd")[1]


def test_report_hides_folders():
    r = jobs.report("Downloading a link", r"ERROR: could not write C:\Users\someone\Videos\clip.mkv")
    assert "clip.mkv" in r and "someone" not in r and "KonvixKlips" in r


def test_url_goes_after_double_dash():
    a = download.args_for("https://youtu.be/abc", "out")
    assert a[-2:] == ["--", "https://youtu.be/abc"]


def test_report_hides_key_and_folders(monkeypatch):
    monkeypatch.setattr(jobs.settings, "load", lambda: {"gemini_key": "test-secret123"})
    r = jobs.report("Asking Gemini", r"key=test-secret123 in C:/Users/someone/AppData/x.db and D:\Games\rec.mkv")
    assert "secret123" not in r and "someone" not in r and "Games" not in r
    assert "x.db" in r and "rec.mkv" in r and r.startswith("KonvixKlips ")
