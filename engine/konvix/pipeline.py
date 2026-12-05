"""The scan, start to finish: probe -> Pass 1 audio scan -> Pass 2a transcribe -> Pass 2c judge -> score/merge/trim."""
import json
from pathlib import Path

import numpy as np

from . import audio, db, judge, media, score, screen, settings, subtitles, transcribe
from .jobs import UserError

VOICE = ("mic", "discord", "mixed")
GAME = ("game", "mixed")
PREVIEW_PAD = 25  # previews (and trim handles) cover the peak +/- 25 s
TOP = 10


SPEAKERS = {"everyone": VOICE, "mic": ("mic",), "discord": ("discord",)}  # subtitle speaker choice -> track labels


def need_original(s):
    if not Path(s["path"]).is_file():
        raise UserError(f"The recording '{Path(s['path']).name}' isn't where it was (moved, renamed or deleted). "
                        "Click \"Find the recording\" at the top of this page to point to it again.")


def load_session(sid):
    """The session row with only the tracks in use."""
    s = db.one("SELECT * FROM sessions WHERE id=?", sid)
    s["tracks"] = [t for t in json.loads(s["tracks"]) if t["label"] != "none"]
    return s


def run_scan(job):
    s = load_session(job.sid)
    need_original(s)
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

    seen = {}  # screen events already read for a window (a resumed or repeated scan finds the same windows)
    for old in db.q("SELECT id, win_start, win_end, events FROM candidates WHERE session_id=?", job.sid):
        media.preview_path(old["id"]).unlink(missing_ok=True)
        seen[(old["win_start"], old["win_end"])] = old["events"]
    db.x("DELETE FROM candidates WHERE session_id=?", job.sid)
    for p, _ in peaks:
        # The window matches the preview, so subtitles exist wherever the trim handles can go.
        win = preview_range(s, p)
        db.x("INSERT INTO candidates(session_id, peak, win_start, win_end, signals, events) VALUES (?,?,?,?,?,?)",
             job.sid, p, *win, json.dumps(audio.signals(voice, gjump, T, p)), seen.get(win))

    job.phase("Writing down what was said (first scan also downloads the speech model)", 0.35, 0.75)
    cands = db.q("SELECT * FROM candidates WHERE session_id=?", job.sid)
    for k, c in enumerate(cands):
        _words(s, c["win_start"], c["win_end"])
        job.update((k + 1) / len(cands))
    _finish(job, s)


def rerun_ai(job):
    _finish(job, load_session(job.sid))


def _words(s, start, end, labels=VOICE):
    """Words said on the given kinds of track between start and end, in time order, tagged with who said them."""
    out = []
    for t in s["tracks"]:
        if t["label"] in labels:
            ws = transcribe.words_for(s["id"], t["index"], media.raw_path(s["id"], t["index"]), start, end)
            out += [{**w, "who": t["label"]} for w in ws]
    return sorted(out, key=lambda w: w["s"])


def clip_words(s, c):
    """Words for a clip's subtitles: the whole preview range, from the speaker chosen on the card.
    Older sessions transcribed a shorter window, so this may transcribe now (a few seconds)."""
    args = (s, *preview_range(s, c["peak"]), SPEAKERS.get(c["speaker"] or "everyone", VOICE))
    try:
        return _words(*args)  # cached transcripts don't need the audio files
    except FileNotFoundError:  # the temp audio was cleaned up: extract it again
        need_original(s)
        media.extract_audio(_NoJob(s["id"]), s["path"], [t["index"] for t in s["tracks"]], s["duration"])
        return _words(*args)


def clip_captions(s, c):
    """The clip's captions with the user's fixes applied. The preview and the export both use this."""
    return subtitles.edit(subtitles.chunks(clip_words(s, c)), json.loads(c["sub_edits"] or "{}"))


class _NoJob:
    """Stands in for a Job when audio has to be re-extracted outside a scan (e.g. temp files were cleaned up)."""

    def __init__(self, sid):
        self.sid = sid

    def update(self, frac):
        pass

    def check(self):
        pass


EVENT_TEXT = {"kill": "you got a kill", "win": "your team won the round or match"}


def _transcript_text(words, win_start, events=()):
    lines, cur = [], None
    for w in words:
        if cur is None or w["who"] != cur[1] or w["s"] - cur[2] > 0.7:
            cur = [f"[{w['s'] - win_start:.1f}] ({w['who']})", w["who"], w["e"]]
            lines.append(cur)
        cur[0] += " " + w["w"]
        cur[2] = w["e"]
    text = "\n".join(l[0] for l in lines)
    if events:
        text += "\nOn-screen events: " + "; ".join(f"[{e['t'] - win_start:.1f}] {EVENT_TEXT[e['type']]}"
                                                  for e in events)
    return text


def _screen_events(job, s, cands, pre):
    """Pass 2b, cached per candidate. Re-running the AI step doesn't read the screen again."""
    todo = [c for c in cands if c["events"] is None]
    for k, c in enumerate(todo):
        ev = screen.events(s["path"], c["win_start"], c["win_end"], pre, job.check)
        db.x("UPDATE candidates SET events=? WHERE id=?", json.dumps(ev), c["id"])
        c["events"] = json.dumps(ev)
        job.update((k + 1) / len(todo))
    return {c["id"]: json.loads(c["events"]) for c in cands}


def _finish(job, s):
    cands = db.q("SELECT * FROM candidates WHERE session_id=? ORDER BY peak", job.sid)
    words = {c["id"]: _words(s, c["win_start"], c["win_end"]) for c in cands}
    pre = screen.preset(s["game"])
    events = {c["id"]: [] for c in cands}
    if pre:
        job.phase("Watching the screen for kills and wins", 0.75, 0.82)
        events = _screen_events(job, s, cands, pre)

    job.phase("Asking Gemini which moments are best", 0.82, 0.9)
    st = settings.load()
    items = [{"id": c["id"], "text": _transcript_text(words[c["id"]], c["win_start"], events[c["id"]]),
              "reaction": json.loads(c["signals"])["reaction"]} for c in cands]
    results, fallbacks = judge.judge_all(items, s["game"], st["gemini_key"], st["gemini_model"], job.update,
                                         tone=st["caption_tone"])

    job.phase("Scoring and trimming", 0.9, 0.92)
    w = score.weights()
    has_killfeed = pre is not None  # games without a preset drop the kill-feed weight (spec)
    labels = {t["label"] for t in s["tracks"]}
    voices_mixed = not labels & {"mic", "discord"}  # the only voices are on a mixed track
    game_mixed = "game" not in labels
    sigs = {}
    for c in cands:
        raw, ai = json.loads(c["signals"]), results[c["id"]]
        talking = any(c["peak"] - 2 <= w_["s"] <= c["peak"] + 5 for w_ in words[c["id"]])
        sigs[c["id"]] = {**raw, "reaction": score.reaction_signal(raw["reaction"], talking, voices_mixed),
                         "fail": score.fail_signal(raw["fail"], ai, game_mixed),
                         "killfeed": score.killfeed_signal(events[c["id"]], c["peak"])}
    loud = score.loud_cut([sg["reaction"] for sg in sigs.values()])
    clips = []
    for c in cands:
        sig, ai = sigs[c["id"]], results[c["id"]]
        hint = [None if h is None else c["win_start"] + h for h in (ai["best_start"], ai["best_end"])]
        lo, hi = max(0, c["peak"] - PREVIEW_PAD), min(s["duration"], c["peak"] + PREVIEW_PAD)
        start, end = score.bounds(c["peak"], words[c["id"]], sig["fade_end"], hint[0], hint[1], lo, hi)
        # A mixed track can't tell a loud talker from a reaction, so loudness counts half toward the score
        scored = {**sig, "reaction": sig["reaction"] * 0.5} if voices_mixed else sig
        clips.append({"id": c["id"], "peak": c["peak"], "start": start, "end": end, "ai": ai,
                      "score": score.hype_score(scored, ai, w, has_killfeed), "badges": score.badges(sig, ai, loud)})
    merged = score.merge(clips)
    winners = sorted((c for c in clips if c["id"] not in merged), key=lambda c: -c["score"])
    rank = {c["id"]: r + 1 for r, c in enumerate(winners)}
    for c in clips:
        db.x("UPDATE candidates SET ai=?, score=?, badges=?, clip_start=?, clip_end=?, merged_into=?, rank=?, "
             "status='new' WHERE id=?", json.dumps(c["ai"]), c["score"], json.dumps(c["badges"]), c["start"],
             c["end"], merged.get(c["id"]), rank.get(c["id"]), c["id"])
    db.x("UPDATE sessions SET ai_fallback=? WHERE id=?", fallbacks, job.sid)  # how many moments had no AI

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
        need_original(s)
        media.make_preview(s["path"], [t["index"] for t in s["tracks"]], *preview_range(s, peak), out)
    return out
