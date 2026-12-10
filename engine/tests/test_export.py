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


def test_subtitle_fixes():
    caps = subtitles.chunks([w("hello", 1.0, 1.3), w("wrold.", 1.3, 1.6), w("next", 3.0, 3.4), w("one", 3.4, 3.8)])
    k1, k2 = subtitles.key(caps[0]), subtitles.key(caps[1])
    same = subtitles.edit(caps, {k1: "hello world."})  # same word count: timings kept
    assert [x["w"] for x in same[0]["words"]] == ["hello", "world."] and same[0]["words"][1]["s"] == 1.3
    assert same[0]["edited"] and "edited" not in same[1] and same[1]["key"] == k2
    more = subtitles.edit(caps, {k1: "oh hello there fuck"})  # more words: share the time, still censored
    ws = more[0]["words"]
    assert len(ws) == 4 and ws[0]["s"] == 1.0 and ws[-1]["e"] == 1.6 and ws[-1]["c"] == "f***"
    assert [c["key"] for c in subtitles.edit(caps, {k2: ""})] == [k1]  # empty removes the caption


def test_clip_volume_goes_before_the_limiter():
    tracks = [{"index": 0, "label": "game"}, {"index": 1, "label": "mic"}]
    graph = export.build_args("in.mkv", tracks, 10, 25, 30, "s.ass", None, "out.mp4", 1.5)
    graph = graph[graph.index("-filter_complex") + 1]
    assert "normalize=0,volume=1.5,alimiter=limit=0.95" in graph


def test_title_line_and_gameplay_size():
    caps = subtitles.chunks([w("hello", 1.0, 1.3)])
    out = subtitles.ass(caps, 0, 20, "#ff7a1a", "M", True, "No way 🔥 fuck", "bigger")
    title = next(l for l in out.splitlines() if l.startswith("Dialogue: 1,"))
    assert title.startswith("Dialogue: 1,0:00:00.00,0:00:20.00,") and r"\pos(540,120)" in title
    assert title.endswith("No way f***") and "\x07" not in out  # emoji gone, censored, no broken escapes
    assert not any(l.startswith("Dialogue: 1,") for l in subtitles.ass(caps, 0, 20, "#fff", "M", False).splitlines())
    tracks = [{"index": 0, "label": "game"}]
    full = export.build_args("in.mkv", tracks, 0, 15, 30, "s.ass", None, "o.mp4", frame="full")
    assert "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920[fg]" in full[full.index("-filter_complex") + 1]
    fit = export.build_args("in.mkv", tracks, 0, 15, 30, "s.ass", None, "o.mp4")
    assert "force_original_aspect_ratio=decrease[fg]" in fit[fit.index("-filter_complex") + 1]


def test_split_screen_shows_the_whole_game_and_a_close_up():
    args = export.build_args("in.mkv", [{"index": 0, "label": "game"}], 0, 15, 30, "s.ass", None, "o.mp4", frame="split")
    graph = args[args.index("-filter_complex") + 1]
    assert "[b1]scale=1080:608:force_original_aspect_ratio=decrease[whole]" in graph  # nothing cut
    assert "[b2]scale=2160:1012:force_original_aspect_ratio=increase,crop=1080:1012[close]" in graph
    assert "[top][close]overlay=0:908[base]" in graph and "subtitles=s.ass" in graph


def test_ffmpeg_detail_only_in_the_error_report(monkeypatch):
    from konvix import jobs, settings
    monkeypatch.setattr(settings, "load", lambda: {"gemini_key": ""})
    e = jobs.UserError("Exporting 'clip.mp4' failed.", r"ffmpeg: C:\Users\someone\Videos\clip.part: Invalid argument")
    assert str(e) == "Exporting 'clip.mp4' failed."  # what the page shows
    rep = jobs.report("Exporting", e.report_text())
    assert "Invalid argument" in rep and "clip.part" in rep and "someone" not in rep  # detail kept, folders cut
    assert jobs.UserError("Plain.").report_text() == "Plain."
