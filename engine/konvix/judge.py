"""Pass 2c: Gemini judges each candidate from its transcript text (never audio or video).
If Gemini can't be used, a keyword list stands in so the scan still finishes."""
import json
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from . import settings
from .paths import PKG

log = logging.getLogger("konvix")
PLATFORMS = ("tiktok", "shorts", "reels")
BATCH = 8

PROMPT = """You pick the best moments from a long gaming stream to post as TikTok, YouTube Shorts and Instagram Reels clips.
Game: <<GAME>>

Each candidate below is a ~35 second window. You get its transcript (seconds from the window start, speaker in
brackets) and any on-screen events. Judge each one and return ONLY a JSON array with one object per candidate:
{"id": <candidate id>, "funny": 0-10, "hype": 0-10, "standalone": 0-10, "reason": "<one short sentence>",
 "best_start": <seconds from window start>, "best_end": <seconds from window start>,
 "tiktok": {"title": "...", "caption": "...", "hashtags": ["#..."]},
 "shorts": {"title": "...", "caption": "...", "hashtags": ["#..."]},
 "reels": {"title": "...", "caption": "...", "hashtags": ["#..."]}}

funny = funny or ridiculous things said, banter, roasts.
hype = rage, panic or hype outbursts.
standalone = would a stranger get it with no context (10 = fully).
best_start/best_end = the 15-30 seconds worth clipping.
Titles and captions: hype and funny tone, with emojis, written for each platform. 3 to 6 hashtags each.

Candidates:
<<ITEMS>>"""


class AIUnavailable(Exception):
    pass


def call_gemini(key, model, prompt, timeout=120):
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.7}}
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{urllib.parse.quote(model)}:generateContent",
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise AIUnavailable("limit") from None
        if e.code in (400, 401, 403):
            raise AIUnavailable("key") from None
        if e.code == 404:
            raise AIUnavailable("model") from None
        raise AIUnavailable("network") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise AIUnavailable("network") from None
    try:
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError):
        return ""  # e.g. blocked by safety filters: treated as bad output


BAD_MODEL_WORDS = ("lite", "image", "tts", "audio", "live", "thinking", "exp", "embedding")


def choose_flash(models):
    """From Google's model list, pick the newest general Flash model. Prefers the 'latest' alias."""
    names = [m["name"].removeprefix("models/") for m in models
             if "generateContent" in m.get("supportedGenerationMethods", [])]
    flash = [n for n in names if "flash" in n and not any(w in n for w in BAD_MODEL_WORDS)]
    if "gemini-flash-latest" in flash:
        return "gemini-flash-latest"
    version = lambda n: [float(x) for x in re.findall(r"\d+(?:\.\d+)?", n)] + [0 if "preview" in n else 1]
    return max(flash, key=version, default=None)


def find_model(key):
    """Ask Google which models this key can use. Returns a Flash model name or None."""
    req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=1000",
                                 headers={"x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return choose_flash(json.load(r).get("models", []))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None


def test_key(key, model):
    """Returns (ok, plain-English message, working model name)."""
    if not key:
        return False, "No key entered yet.", model
    for attempt in range(2):
        try:
            call_gemini(key, model, 'Reply with the JSON {"ok": true}', timeout=30)
            return True, f"The key works (using {model}).", model
        except AIUnavailable as e:
            if str(e) == "model" and attempt == 0 and (found := find_model(key)) and found != model:
                model = found  # Google renamed/retired the model: switch to the newest Flash and try again
                continue
            return False, {"key": "Google says this key isn't valid. Copy it again from AI Studio and paste it in.",
                           "limit": "The key works, but today's free limit is used up. It resets tomorrow.",
                           "model": f"The key works, but no usable Gemini Flash model was found ('{model}' "
                                    "wasn't available). Try again later, or tell Claude.",
                           "network": "Couldn't reach Google. Check your internet connection and try again."}[str(e)], model


def _num(v):
    try:
        return max(0.0, min(10.0, float(v)))
    except (TypeError, ValueError):
        return None


def validate(text, ids):
    """Parse Gemini's reply. Returns {id: judgement} for the ids that came back well-formed."""
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        return {}
    if isinstance(data, dict):
        data = next((v for v in data.values() if isinstance(v, list)), [data])
    out = {}
    for item in data if isinstance(data, list) else []:
        if not isinstance(item, dict) or item.get("id") not in ids:
            continue
        nums = {k: _num(item.get(k)) for k in ("funny", "hype", "standalone")}
        if None in nums.values():
            continue
        plats = {}
        for p in PLATFORMS:
            d = item.get(p) if isinstance(item.get(p), dict) else {}
            tags = d.get("hashtags") if isinstance(d.get("hashtags"), list) else []
            plats[p] = {"title": str(d.get("title", ""))[:150], "caption": str(d.get("caption", ""))[:2200],
                        "hashtags": " ".join(str(t) for t in tags)[:300]}
        hint = [item.get("best_start"), item.get("best_end")]
        hint = [float(h) if isinstance(h, (int, float)) else None for h in hint]
        out[item["id"]] = {**nums, "reason": str(item.get("reason", ""))[:200], "best_start": hint[0],
                           "best_end": hint[1], "platforms": plats, "source": "gemini"}
    return out


_KW = None


def _count(text, phrases):
    return sum(len(re.findall(r"\b" + re.escape(p) + r"\b", text)) for p in phrases)


def fallback(text, game, reaction):
    """Keyword stand-in for Gemini: rough funny/hype scores and plain titles."""
    global _KW
    if _KW is None:
        _KW = json.loads((PKG / "keywords.json").read_text("utf-8"))
    t = text.lower()
    hype = min(10.0, 2 * _count(t, _KW["hype"]) + 1.5 * _count(t, _KW["swears"]) + 4 * reaction)
    funny = min(10.0, 2.5 * _count(t, _KW["funny"]))
    reason = "Loud reaction" if reaction >= 0.5 else ("Lots of hype talk" if hype >= funny else "Funny banter")
    tag = "#" + re.sub(r"[^a-z0-9]", "", game.lower()) if game != "Other" else "#gaming"
    plat = {"title": f"{game} moment 🔥" if game != "Other" else "Gaming moment 🔥",
            "caption": "You have to see this 😂🔥", "hashtags": f"{tag} #gaming #clips #fyp"}
    return {"funny": funny, "hype": hype, "standalone": 6.0, "reason": reason, "best_start": None,
            "best_end": None, "platforms": {p: dict(plat) for p in PLATFORMS}, "source": "keywords"}


def judge_all(items, game, key, model, on_progress):
    """items: [{id, text, reaction}] where text is the window's transcript. Returns ({id: judgement}, used_fallback)."""
    results = {}
    dead = not key
    for b in range(0, len(items), BATCH):
        batch = items[b:b + BATCH]
        if not dead:
            listing = "\n\n".join(f"Candidate id {it['id']}:\n{it['text'] or '(nobody talks)'}" for it in batch)
            prompt = PROMPT.replace("<<GAME>>", game).replace("<<ITEMS>>", listing)
            ids = {it["id"] for it in batch}
            for attempt in range(2):  # retry once on bad output or a per-minute limit
                try:
                    got = validate(call_gemini(key, model, prompt), ids)
                except AIUnavailable as e:
                    log.warning("Gemini unavailable: %s", e)
                    if str(e) == "limit" and attempt == 0:
                        time.sleep(30)
                        continue
                    if str(e) == "model" and attempt == 0 and (found := find_model(key)) and found != model:
                        model = found
                        settings.save({"gemini_model": model})
                        continue
                    dead = True
                    break
                results.update(got)
                if ids <= got.keys():
                    break
        for it in batch:
            if it["id"] not in results:
                results[it["id"]] = fallback(it["text"], game, it["reaction"])
        on_progress((b + len(batch)) / len(items))
    return results, any(r["source"] == "keywords" for r in results.values())
