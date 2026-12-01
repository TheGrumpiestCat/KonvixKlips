"""Checks for the pure logic: peak finding, scoring, smart bounds, merging and Gemini reply parsing.
Run with:  engine\\.venv\\Scripts\\python -m pytest engine\\tests"""
import json

import numpy as np

from konvix import audio, judge, score


def test_detect_finds_spike_and_ignores_quiet():
    db = np.full(600, -40.0, dtype=np.float32)
    db[300:303] = -12  # a 3-second scream at 5:00
    voice = audio.excess(db)
    peaks = audio.detect(voice, np.zeros(600), audio.threshold(50), max_count=10)
    assert len(peaks) == 1 and 299 <= peaks[0][0] <= 303
    sig = audio.signals(voice, np.zeros(600), audio.threshold(50), peaks[0][0])
    assert sig["reaction"] > 0.5 and sig["fade_end"] <= 310


def test_loudness_reads_raw_file(tmp_path):
    f = tmp_path / "a.raw"
    tone = (np.sin(np.arange(3 * 16000) / 5) * 16000).astype(np.int16)
    tone[16000:32000] = 0
    tone.tofile(f)
    db = audio.loudness_db(f, chunk_seconds=1)
    assert len(db) == 3 and db[0] > -10 and db[1] < -90
    assert len(audio.read_slice(f, 1, 2)) == 16000


def test_score_rescales_without_killfeed():
    ai = {"funny": 10, "hype": 10, "standalone": 10, "reason": ""}
    sig = {"reaction": 1, "fail": 1}
    assert score.hype_score(sig, ai, score.weights(), has_killfeed=False) == 100
    assert score.hype_score(sig, {**ai, "standalone": 0}, score.weights(), False) == 60


def test_badges_are_relative_and_mixed_track_aware():
    ai = {"funny": 2, "hype": 3, "standalone": 5, "reason": "", "fail": 0}
    # One mixed track: gunfire with nobody talking counts much less than a shout
    assert score.reaction_signal(0.9, voice_near_peak=False, voices_on_mixed_track=True) < 0.4
    assert score.reaction_signal(0.9, voice_near_peak=True, voices_on_mixed_track=True) == 0.9
    # A loud recording: only the loudest quarter gets "Loud scream"
    reactions = [0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 0.97, 0.99]
    cut = score.loud_cut(reactions)
    shouting = {**ai, "hype": 8}
    loud = [r for r in reactions if "Loud scream" in score.badges({"reaction": r, "fail": 0}, shouting, cut)]
    assert 1 <= len(loud) <= 3
    # Just a loud talker (words aren't an outburst): no badge
    assert "Loud scream" not in score.badges({"reaction": 0.99, "fail": 0}, ai, cut)
    # Game-sound jumps alone don't make a "Fail"; Gemini saying so does
    assert score.fail_signal(1.0, ai, game_on_mixed_track=True) < 0.6
    assert score.fail_signal(0.0, {**ai, "fail": 8}, game_on_mixed_track=True) >= 0.6


def test_slow_gemini_switches_to_lite(monkeypatch):
    calls = []

    def fake_call(key, model, prompt, timeout=None):
        calls.append(model)
        if model == "gemini-new-flash":
            raise judge.AIUnavailable("slow", "TimeoutError")
        return json.dumps([{"id": 1, "funny": 5, "hype": 6, "standalone": 7, "reason": "ok"}])

    monkeypatch.setattr(judge, "call_gemini", fake_call)
    gen = ["generateContent"]
    monkeypatch.setattr(judge, "_list_models", lambda key: [
        {"name": "models/gemini-new-flash", "supportedGenerationMethods": gen},
        {"name": "models/gemini-new-flash-lite", "supportedGenerationMethods": gen}])
    results, fallbacks = judge.judge_all([{"id": 1, "text": "hi", "reaction": 0}], "Other", "k",
                                         "gemini-new-flash", on_progress=lambda f: None)
    assert calls == ["gemini-new-flash", "gemini-new-flash-lite"] and fallbacks == 0


def test_bounds_snap_to_sentence_and_clamp():
    words = [{"w": "okay", "s": 90.0, "e": 90.4}, {"w": "watch", "s": 95.1, "e": 95.5},
             {"w": "this.", "s": 95.6, "e": 96.0}, {"w": "NO", "s": 100.0, "e": 100.8}]
    start, end = score.bounds(100, words, fade_end=104, hint_start=None, hint_end=None, lo=75, hi=125)
    assert start == 94.9  # start of "watch this", just before the peak
    assert 15 <= end - start <= 30
    start, end = score.bounds(5, [], fade_end=8, hint_start=None, hint_end=None, lo=0, hi=30)
    assert start == 0 and end == 15  # near the start of the recording


def test_merge_keeps_best_and_combines_badges():
    clips = [{"id": 1, "peak": 100, "start": 94, "end": 115, "score": 40, "badges": ["Loud scream"]},
             {"id": 2, "peak": 106, "start": 100, "end": 120, "score": 70, "badges": ["Funny line"]},
             {"id": 3, "peak": 300, "start": 294, "end": 315, "score": 50, "badges": []}]
    assert score.merge(clips) == {1: 2}
    assert clips[1]["badges"] == ["Funny line", "Loud scream"]


def test_validate_gemini_reply():
    reply = json.dumps([{"id": 7, "funny": 12, "hype": "4", "standalone": 8, "reason": "Rage quit",
                         "best_start": 3, "best_end": 25, "tiktok": {"title": "t", "hashtags": ["#a", "#b"]}},
                        {"id": 99, "funny": 1, "hype": 1, "standalone": 1}])
    out = judge.validate(reply, {7})
    assert list(out) == [7] and out[7]["funny"] == 10 and out[7]["hype"] == 4
    assert out[7]["platforms"]["tiktok"]["hashtags"] == "#a #b"
    assert judge.validate("not json", {7}) == {}


def test_choose_flash_model():
    gen = ["generateContent"]
    models = [{"name": "models/gemini-2.0-flash", "supportedGenerationMethods": gen},
              {"name": "models/gemini-3.1-flash", "supportedGenerationMethods": gen},
              {"name": "models/gemini-3.5-flash-preview", "supportedGenerationMethods": gen},
              {"name": "models/gemini-3.5-flash-lite", "supportedGenerationMethods": gen},
              {"name": "models/gemini-3.5-pro", "supportedGenerationMethods": gen},
              {"name": "models/gemini-4-flash-image", "supportedGenerationMethods": gen},
              {"name": "models/text-embedding-9", "supportedGenerationMethods": ["embedContent"]}]
    assert judge.choose_flash(models) == "gemini-3.5-flash-preview"
    models.append({"name": "models/gemini-flash-latest", "supportedGenerationMethods": gen})
    assert judge.choose_flash(models) == "gemini-flash-latest"
    assert judge.choose_flash([]) is None
    ranked = judge.rank_flash(models)
    assert ranked == ["gemini-flash-latest", "gemini-3.5-flash-preview", "gemini-3.1-flash", "gemini-2.0-flash"]
    assert judge.older_flash(ranked, "gemini-flash-latest") == "gemini-3.1-flash"
    assert judge.older_flash(ranked[1:], "gemini-3.5-flash-preview") == "gemini-3.1-flash"
    assert judge.older_flash(["gemini-flash-latest"], "gemini-flash-latest") is None
    # Flash-Lite is the busy backup; without one, an older Flash
    assert judge.backup_model(models, "gemini-flash-latest") == "gemini-3.5-flash-lite"
    models.append({"name": "models/gemini-flash-lite-latest", "supportedGenerationMethods": gen})
    assert judge.backup_model(models, "gemini-flash-latest") == "gemini-flash-lite-latest"
    no_lite = [m for m in models if "lite" not in m["name"]]
    assert judge.backup_model(no_lite, "gemini-flash-latest") == "gemini-3.1-flash"


def test_busy_switches_to_older_model(monkeypatch):
    calls = []

    def fake_call(key, model, prompt, timeout=120):
        calls.append(model)
        if model == "gemini-new-flash":
            raise judge.AIUnavailable("busy", "HTTP 503")
        return json.dumps([{"id": 1, "funny": 5, "hype": 6, "standalone": 7, "reason": "ok"}])

    monkeypatch.setattr(judge, "call_gemini", fake_call)
    gen = ["generateContent"]
    monkeypatch.setattr(judge, "_list_models", lambda key: [
        {"name": "models/gemini-new-flash", "supportedGenerationMethods": gen},
        {"name": "models/gemini-new-flash-lite", "supportedGenerationMethods": gen}])
    results, used_fallback = judge.judge_all([{"id": 1, "text": "hi", "reaction": 0}], "Other", "k",
                                             "gemini-new-flash", on_progress=lambda f: None)
    assert calls == ["gemini-new-flash", "gemini-new-flash-lite"]
    assert not used_fallback and results[1]["source"] == "gemini"


def test_google_error_is_explained(monkeypatch):
    import io
    import urllib.error

    def busy(*a, **k):
        body = io.BytesIO(b'{"error": {"message": "The model is overloaded."}}')
        raise urllib.error.HTTPError("u", 503, "Service Unavailable", {}, body)

    monkeypatch.setattr(judge.urllib.request, "urlopen", busy)
    ok, msg, _ = judge.test_key("fake-key", "gemini-x")
    assert ok and "busy" in msg  # busy means Google accepted the key

    def bad_key(*a, **k):
        body = io.BytesIO(b'{"error": {"message": "API key not valid."}}')
        raise urllib.error.HTTPError("u", 400, "Bad Request", {}, body)

    monkeypatch.setattr(judge.urllib.request, "urlopen", bad_key)
    ok, msg, _ = judge.test_key("fake-key", "gemini-x")
    assert not ok and "HTTP 400: API key not valid." in msg and "fake-key" not in msg


def test_fallback_without_gemini():
    results, used = judge.judge_all([{"id": 1, "text": "oh my god no way lol", "reaction": 0.8}],
                                    "Fortnite", key="", model="x", on_progress=lambda f: None)
    assert used and results[1]["hype"] > 0 and results[1]["platforms"]["tiktok"]["hashtags"].startswith("#fortnite")
