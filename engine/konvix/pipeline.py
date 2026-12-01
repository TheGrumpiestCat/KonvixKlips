"""The scan, start to finish: probe -> Pass 1 audio scan -> Pass 2a transcribe -> Pass 2c judge -> score/merge/trim."""
import json

import numpy as np

from . import audio, db, judge, media, score, settings, transcribe
from .jobs import UserError

VOICE = ("mic", "discord", "mixed")
GAME = ("game", "mixed")
PREVIEW_PAD = 25  # previews (and trim handles) cover the peak +/- 25 s
TOP = 10


def _session(job):
    s = db.one("SELECT * FROM sessions WHERE id=?", job.sid)
    s["tracks"] = [t for t in json.loads(s["tracks"]) if t["label"] != "none"]
    return s


def run_scan(job):
    s = _session(job)
    if not s["tracks"]:
        raise UserError("No audio tracks are selected, so there's nothing to listen to. "
                        "Start a new session and label at least one track.")

    job.phase("Reading the audio tracks", 0.0, 0.3)
    media.extract_audio(job, s["path"], [t["index"] for t in s["tracks"]], s["duration"])

    job.phase("Finding loud moments", 0.3, 0.35)
    T = audio.threshold(s["sensitivity"])
    loud = {t["index"]: audio.loudness_db(media.raw_path(job.sid, t["index"])) for t in s["tracks"]}
    n = min(len(v) for v in loud.values())
    voice_ids = [t["index"] for t in s["tracks"] if t["label"] in VOICE]
    game_ids = [t["index"] for t in s["tracks"] if t["label"] in GAME]
    voice = np.maximum.reduce([audio.excess(loud[i][:n]) for i in voice_ids]) if voice_ids else np.zeros(n)
    gjump = np.maximum.reduce([audio.jumps(loud[i][:n]) for i in game_ids]) if game_ids else np.zeros(n)
    peaks = audio.detect(voice, gjump, T, max_count=max(20, int(40 * s["duration"] / 3600)))

    for old in db.q("SELECT id FROM candidates WHERE session_id=?", job.sid):
        media.preview_path(old["id"]).unlink(missing_ok=True)
    db.x("DELETE FROM candidates WHERE session_id=?", job.sid)
    for p, _ in peaks:
        db.x("INSERT INTO candidates(session_id, peak, win_start, win_end, signals) VALUES (?,?,?,?,?)",
             job.sid, p, max(0, p - 20), min(s["duration"], p + 15),
             json.dumps(audio.signals(voice, gjump, T, p)))

    job.phase("Writing down what was said (first scan also downloads the speech model)", 0.35, 0.75)
    cands = db.q("SELECT * FROM candidates WHERE session_id=?", job.sid)
    for k, c in enumerate(cands):
        _words(s, c)
        job.update((k + 1) / len(cands))
    _finish(job, s)


def rerun_ai(job):
    _finish(job, _session(job))


def _words(s, c):
    """All voice-track words in the candidate window, in time order, tagged with who said them."""
    out = []
    for t in s["tracks"]:
        if t["label"] in VOICE:
            ws = transcribe.words_for(s["id"], t["index"], media.raw_path(s["id"], t["index"]),
                                      c["win_start"], c["win_end"])
            out += [{**w, "who": t["label"]} for w in ws]
    return sorted(out, key=lambda w: w["s"])


def _transcript_text(words, win_start):
    lines, cur = [], None
    for w in words:
        if cur is None or w["who"] != cur[1] or w["s"] - cur[2] > 0.7:
            cur = [f"[{w['s'] - win_start:.1f}] ({w['who']})", w["who"], w["e"]]
            lines.append(cur)
        cur[0] += " " + w["w"]
        cur[2] = w["e"]
    return "\n".join(l[0] for l in lines)


def _finish(job, s):
    cands = db.q("SELECT * FROM candidates WHERE session_id=? ORDER BY peak", job.sid)
    words = {c["id"]: _words(s, c) for c in cands}

    job.phase("Asking Gemini which moments are best", 0.75, 0.9)
    st = settings.load()
    items = [{"id": c["id"], "text": _transcript_text(words[c["id"]], c["win_start"]),
              "reaction": json.loads(c["signals"])["reaction"]} for c in cands]
    results, used_fallback = judge.judge_all(items, s["game"], st["gemini_key"], st["gemini_model"], job.update)

    job.phase("Scoring and trimming", 0.9, 0.92)
    w = score.weights()
    has_killfeed = False  # shortcut: no game presets until Stage 3 (pass 2b), so kill feed is always dropped
    clips = []
    for c in cands:
        sig, ai = json.loads(c["signals"]), results[c["id"]]
        hint = [None if h is None else c["win_start"] + h for h in (ai["best_start"], ai["best_end"])]
        lo, hi = max(0, c["peak"] - PREVIEW_PAD), min(s["duration"], c["peak"] + PREVIEW_PAD)
        start, end = score.bounds(c["peak"], words[c["id"]], sig["fade_end"], hint[0], hint[1], lo, hi)
        clips.append({"id": c["id"], "peak": c["peak"], "start": start, "end": end, "ai": ai,
                      "score": score.hype_score(sig, ai, w, has_killfeed), "badges": score.badges(sig, ai)})
    merged = score.merge(clips)
    winners = sorted((c for c in clips if c["id"] not in merged), key=lambda c: -c["score"])
    rank = {c["id"]: r + 1 for r, c in enumerate(winners)}
    for c in clips:
        db.x("UPDATE candidates SET ai=?, score=?, badges=?, clip_start=?, clip_end=?, merged_into=?, rank=?, "
             "status='new' WHERE id=?", json.dumps(c["ai"]), c["score"], json.dumps(c["badges"]), c["start"],
             c["end"], merged.get(c["id"]), rank.get(c["id"]), c["id"])
    db.x("UPDATE sessions SET ai_fallback=? WHERE id=?", int(used_fallback), job.sid)

    job.phase("Making previews", 0.92, 1.0)
    top = [c for c in winners if c["score"] >= score.min_score(s["sensitivity"])][:TOP]
    for k, c in enumerate(top):
        ensure_preview(s, c["id"], c["peak"])
        job.update((k + 1) / len(top))


def preview_range(s, peak):
    return max(0, peak - PREVIEW_PAD), min(s["duration"], peak + PREVIEW_PAD)


def ensure_preview(s, clip_id, peak):
    out = media.preview_path(clip_id)
    if not out.exists():
        media.make_preview(s["path"], [t["index"] for t in s["tracks"]], *preview_range(s, peak), out)
    return out
