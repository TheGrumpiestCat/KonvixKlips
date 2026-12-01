"""Checks for subtitles, censoring and export naming.
Run with:  engine\\.venv\\Scripts\\python -m pytest engine\\tests"""
from konvix import export, subtitles


def w(word, s, e):
    return {"w": word, "s": s, "e": e}


def test_censor_keeps_first_letter_and_punctuation():
    assert subtitles.censor("fucking,") == "f******,"
    assert subtitles.censor("Shit!") == "S***!"
    assert subtitles.censor("hello") == "hello"
    assert subtitles.censor("class") == "class"  # 'ass' inside another word is fine


def test_chunks_group_2_to_4_words():
    words = [w("oh", 0, .2), w("my", .25, .4), w("god", .45, .8), w("no", .85, 1), w("way!", 1.05, 1.4),
             w("bro", 3.0, 3.3), w("what", 3.35, 3.6)]
    caps = subtitles.chunks(words)
    assert [len(c["words"]) for c in caps] == [4, 1, 2]  # max 4, then a pause starts a new caption
    assert caps[0]["e"] <= caps[1]["s"]                 # captions never overlap
    assert caps[2]["e"] == 4.0                          # last one lingers 0.4 s


def test_ass_highlights_one_word_at_a_time_and_censors():
    caps = subtitles.chunks([w("what", 10.0, 10.3), w("the", 10.35, 10.5), w("fuck", 10.55, 11.0)])
    text = subtitles.ass(caps, 9.0, 30.0, "#ff7a1a", "M", use_censor=True)
    events = [l for l in text.splitlines() if l.startswith("Dialogue")]
    assert len(events) == 3
    assert events[0].startswith("Dialogue: 0,0:00:01.00,0:00:01.35")  # times are relative to the clip start
    assert "{\\c&H001A7AFF}what{\\c&H00FFFFFF} the f***" in events[0]  # orange in ASS's blue-green-red order
    assert "fuck" not in text
    assert "fuck" in subtitles.ass(caps, 9.0, 30.0, "#ff7a1a", "M", use_censor=False)


def test_ass_clips_to_the_clip_range():
    caps = subtitles.chunks([w("before", 1, 2), w("inside", 12, 13)])
    events = [l for l in subtitles.ass(caps, 10, 25, "#ffffff", "L", False).splitlines() if l.startswith("Dialogue")]
    assert len(events) == 1 and "inside" in events[0]


def test_bad_color_falls_back():
    assert subtitles.safe_color("red; drop") == "#ff7a1a"


def test_file_name_is_safe_and_unique(tmp_path):
    p = export.file_name("Fortnite", 'He said "NO WAY" 😱 / clutch?', "2026-11-30", tmp_path)
    assert p.name == "Fortnite - He said NO WAY clutch - 2026-11-30.mp4"
    p.write_bytes(b"x")
    assert export.file_name("Fortnite", 'He said "NO WAY" 😱 / clutch?', "2026-11-30", tmp_path).name.endswith("(2).mp4")


def test_watermark_corner_and_limits():
    st = {"watermark_size": 500, "watermark_opacity": 80, "watermark_corner": "tl"}
    scale, place = export._watermark_filter(st)
    assert "scale=648:-1" in scale and "aa=0.8" in scale and place == "overlay=40:40"
