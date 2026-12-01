"""Combine signals into a hype score, pick smart clip bounds, merge overlapping moments."""
import json
import re

from .paths import PKG

MIN_LEN, MAX_LEN = 15.0, 30.0
FAIL_WORDS = re.compile(r"\b(fail|died|dies|death|missed|whiff|glitch|bug|choke|unexpected|oops|throw)", re.I)


def min_score(sensitivity):
    """Lowest score shown on the Review screen: 30 for "only the best", 15 balanced, 0 "catch everything"."""
    return 30 - 0.3 * sensitivity


def weights():
    return json.loads((PKG / "scoring.json").read_text("utf-8"))["weights"]


def hype_score(sig, ai, w, has_killfeed):
    fail = min(1.0, sig["fail"] + (0.3 if FAIL_WORDS.search(ai.get("reason", "")) else 0))
    parts = {"reaction": sig["reaction"], "hype": ai["hype"] / 10, "funny": ai["funny"] / 10,
             "fail": fail, "killfeed": sig.get("killfeed", 0)}
    used = {k: v for k, v in w.items() if has_killfeed or k != "killfeed"}  # no preset: rescale the rest to 1
    total = sum(v * parts[k] for k, v in used.items()) / sum(used.values())
    return round(100 * total * (0.6 + 0.4 * ai["standalone"] / 10), 1)


def badges(sig, ai):
    b = []
    if sig["reaction"] >= 0.5:
        b.append("Loud scream")
    if ai["hype"] >= 7:
        b.append("Hype")
    if ai["funny"] >= 7:
        b.append("Funny line")
    if sig["fail"] >= 0.5 or FAIL_WORDS.search(ai.get("reason", "")):
        b.append("Fail")
    if sig.get("killfeed", 0) >= 0.5:
        b.append("Kill feed")
    return b


def _sentence_starts(words):
    return [w["s"] for i, w in enumerate(words)
            if i == 0 or w["s"] - words[i - 1]["e"] >= 0.7 or words[i - 1]["w"].rstrip().endswith((".", "?", "!"))]


def bounds(peak, words, fade_end, hint_start, hint_end, lo, hi):
    """Start a few seconds before the peak at a sentence start, end after the reaction fades.
    Gemini's hint is used only when it's sensible. Always 15-30 s and inside [lo, hi]."""
    start = peak - 6
    if hint_start is not None and peak - 15 <= hint_start <= peak - 1:
        start = hint_start
    near = [s for s in _sentence_starts(words) if start - 6 <= s <= peak - 2]
    if near:
        start = min(near, key=lambda s: abs(s - start)) - 0.2  # the sentence start closest to the target
    else:
        inside = [w for w in words if w["s"] <= start < w["e"]]
        if inside:
            start = inside[0]["s"] - 0.2  # never start mid-word

    end = max(fade_end, peak + 3)
    if hint_end is not None and peak + 2 <= hint_end <= peak + 20:
        end = (end + hint_end) / 2
    inside = [w for w in words if w["s"] < end < w["e"]]
    if inside:
        end = inside[-1]["e"] + 0.3  # never cut a word off

    if end - start < MIN_LEN:
        end = start + MIN_LEN
    if end - start > MAX_LEN:
        end = start + MAX_LEN
    if end > hi:
        start, end = start - (end - hi), hi
    if start < lo:
        start, end = lo, min(hi, end + (lo - start))
    return round(start, 2), round(end, 2)


def merge(clips):
    """clips: dicts with id, peak, start, end, score, badges. Moments within 10 s of each other or overlapping
    by more than 30% become one; the best one wins and collects the badges. Returns {loser_id: winner_id}."""
    merged = {}
    kept = []
    for c in sorted(clips, key=lambda c: c["peak"]):
        prev = kept[-1] if kept else None
        if prev:
            overlap = min(prev["end"], c["end"]) - max(prev["start"], c["start"])
            shorter = min(prev["end"] - prev["start"], c["end"] - c["start"])
            if abs(c["peak"] - prev["peak"]) <= 10 or overlap > 0.3 * shorter:
                win, lose = (prev, c) if prev["score"] >= c["score"] else (c, prev)
                win["badges"] = win["badges"] + [b for b in lose["badges"] if b not in win["badges"]]
                merged[lose["id"]] = win["id"]
                for k, v in merged.items():  # anything the loser had absorbed now belongs to the winner
                    if v == lose["id"]:
                        merged[k] = win["id"]
                kept[-1] = win
                continue
        kept.append(c)
    return merged
