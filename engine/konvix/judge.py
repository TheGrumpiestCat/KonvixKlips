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
from .score import FAIL_WORDS

log = logging.getLogger("konvix")
PLATFORMS = ("tiktok", "shorts", "reels")
BATCH = 5      # smaller batches answer faster; newer Flash models "think" before replying
TIMEOUT = 180  # seconds to wait for one batch

PROMPT = """You pick the best moments from a long gaming stream to post as TikTok, YouTube Shorts and Instagram Reels clips.
Game: <<GAME>>

Each candidate below is a ~50 second window. You get its transcript (seconds from the window start, speaker in
brackets) and any on-screen events. Judge each one and return ONLY a JSON array with one object per candidate:
{"id": <candidate id>, "funny": 0-10, "hype": 0-10, "fail": 0-10, "standalone": 0-10, "reason": "<one short sentence>",
 "best_start": <seconds from window start>, "best_end": <seconds from window start>,
 "tiktok": {"title": "...", "caption": "...", "hashtags": ["#..."]},
 "shorts": {"title": "...", "caption": "...", "hashtags": ["#..."]},
 "reels": {"title": "...", "caption": "...", "hashtags": ["#..."]}}

funny = funny or ridiculous things said, banter, roasts.
hype = rage, panic or hype outbursts. On-screen kills and wins make a moment more hype.
fail = someone clearly fails, dies, whiffs, chokes, or something unexpected or glitchy happens (0 if nothing like that).
standalone = would a stranger get it with no context (10 = fully).
best_start/best_end = the 15-30 seconds worth clipping.
Titles and captions: <<TONE>> tone, with emojis, written for each platform. 3 to 6 hashtags each.

Candidates:
<<ITEMS>>"""


class AIUnavailable(Exception):
    """str(e) is the reason (key, limit, model, busy, network); e.detail is what Google or the network said."""

    def __init__(self, reason, detail=""):
        super().__init__(reason)
        self.detail = detail


def _google_message(e):
    try:
        return json.loads(e.read().decode("utf-8", "replace"))["error"]["message"][:300]
    except (ValueError, KeyError, TypeError, OSError):
        return ""


def call_gemini(key, model, prompt, timeout=TIMEOUT):
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.7}}
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{urllib.parse.quote(model)}:generateContent",
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        detail = f"HTTP {e.code}: {_google_message(e)}"
        log.warning("Gemini %s replied %s", model, detail)  # Google's error text never contains the key
        reason = {429: "limit", 400: "key", 401: "key", 403: "key", 404: "model"}.get(
            e.code, "busy" if e.code >= 500 else "network")
        raise AIUnavailable(reason, detail) from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        slow = isinstance(e, TimeoutError) or isinstance(getattr(e, "reason", None), TimeoutError)
        log.warning("Gemini %s %s: %s", model, "too slow" if slow else "unreachable", type(e).__name__)
        raise AIUnavailable("slow" if slow else "network", type(e).__name__) from None
    try:
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError):
        return ""  # e.g. blocked by safety filters: treated as bad output


BAD_MODEL_WORDS = ("lite", "image", "tts", "audio", "live", "thinking", "exp", "embedding")


LATEST = "gemini-flash-latest"


def rank_flash(models, lite=False):
    """General Flash (or Flash-Lite) models from Google's list, best first: the 'latest' alias, then newest."""
    names = [m["name"].removeprefix("models/") for m in models
             if "generateContent" in m.get("supportedGenerationMethods", [])]
    bad = [w for w in BAD_MODEL_WORDS if not (lite and w == "lite")]
    flash = [n for n in names if "flash" in n and ("lite" in n) == lite and not any(w in n for w in bad)]
    alias = "gemini-flash-lite-latest" if lite else LATEST
    version = lambda n: [float(x) for x in re.findall(r"\d+(?:\.\d+)?", n)] + [0 if "preview" in n else 1]
    return sorted(flash, key=lambda n: (n == alias, version(n)), reverse=True)


def choose_flash(models):
    return (rank_flash(models) or [None])[0]


def _list_models(key):
    req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=1000",
                                 headers={"x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r).get("models", [])
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return []


def find_model(key):
    """Ask Google which models this key can use. Returns a Flash model name or None."""
    return choose_flash(_list_models(key))


def backup_model(models, busy_model):
    """When Flash is overloaded, Flash-Lite is usually free. Without a Lite model, an older Flash."""
    lite = [n for n in rank_flash(models, lite=True) if n != busy_model]
    return lite[0] if lite else older_flash(rank_flash(models), busy_model)


def older_flash(ranked, busy_model):
    """When the newest Flash is overloaded, the next-newest one is usually free. The 'latest' alias points at
    the newest explicit version, so both are skipped."""
    skip = 2 if ranked[:1] == [LATEST] else 1
    return next((n for n in ranked[skip:] if n != busy_model), None)


def test_key(key, model):
    """Returns (ok, plain-English message, working model name)."""
    if not key:
        return False, "No key entered yet.", model
    for attempt in range(2):
        try:
            call_gemini(key, model, 'Reply with the JSON {"ok": true}', timeout=90)
            return True, f"The key works (using {model}).", model
        except AIUnavailable as e:
            if str(e) == "busy":  # Google only says "busy" after accepting the key
                return True, ("Your key works. Google's AI is very busy right now, so a scan may use the backup "
                              "scoring until it calms down; you can re-run the AI step later."), model
            if str(e) == "model" and attempt == 0 and (found := find_model(key)) and found != model:
                model = found  # Google renamed/retired the model: switch to the newest Flash and try again
                continue
            msg = {"key": "Google didn't accept this key. Copy it again from AI Studio and paste it in.",
                   "limit": "The key works, but the free limit is used up for now. Try again in a minute, or tomorrow.",
                   "model": f"The key works, but no usable Gemini Flash model was found ('{model}' wasn't available).",
                   "busy": "Google's AI is busy right now. Wait a minute and try again.",
                   "slow": "Google took too long to answer. Wait a minute and try again.",
                   "network": "Couldn't reach Google. Check your internet connection and try again."}[str(e)]
            return False, f"{msg} (Google said: {e.detail})" if e.detail else msg, model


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
        nums["fail"] = _num(item.get("fail")) or 0.0  # optional: older replies didn't have it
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
    fail = min(10.0, 4 * len(FAIL_WORDS.findall(t)))
    reason = "Loud reaction" if reaction >= 0.5 else ("Lots of hype talk" if hype >= funny else "Funny banter")
    tag = "#" + re.sub(r"[^a-z0-9]", "", game.lower()) if game != "Other" else "#gaming"
    plat = {"title": f"{game} moment 🔥" if game != "Other" else "Gaming moment 🔥",
            "caption": "You have to see this 😂🔥", "hashtags": f"{tag} #gaming #clips #fyp"}
    return {"funny": funny, "hype": hype, "fail": fail, "standalone": 6.0, "reason": reason, "best_start": None,
            "best_end": None, "platforms": {p: dict(plat) for p in PLATFORMS}, "source": "keywords"}


def judge_all(items, game, key, model, on_progress, tone="hype and funny"):
    """items: [{id, text, reaction}] where text is the window's transcript.
    Returns ({id: judgement}, how many fell back to keywords)."""
    results = {}
    dead = not key          # stop asking Google for the rest of this scan
    strikes = 0             # batches in a row that Gemini couldn't answer
    def make_prompt(its):
        listing = "\n\n".join(f"Candidate id {it['id']}:\n{it['text'] or '(nobody talks)'}" for it in its)
        return (PROMPT.replace("<<GAME>>", game).replace("<<TONE>>", tone[:100] or "hype and funny")
                .replace("<<ITEMS>>", listing))

    for b in range(0, len(items), BATCH):
        batch = items[b:b + BATCH]
        if not dead:
            prompt = make_prompt(batch)
            ids = {it["id"] for it in batch}
            failed = False
            for attempt in range(2):  # retry once on bad output, a busy/slow model, or a per-minute limit
                failed = False
                try:
                    got = validate(call_gemini(key, model, prompt), ids)
                except AIUnavailable as e:
                    failed = True
                    reason = str(e)
                    if attempt == 1:
                        break
                    if reason in ("busy", "slow") and (alt := backup_model(_list_models(key), model)):
                        log.warning("%s is %s, switching to %s for this scan", model, reason, alt)
                        model = alt  # only for this scan; the saved setting stays on the newest model
                        continue
                    if reason in ("limit", "busy", "slow"):
                        time.sleep(30)
                        continue
                    if reason == "model" and (found := find_model(key)) and found != model:
                        model = found
                        settings.save({"gemini_model": model})
                        continue
                    dead = reason in ("key", "model")  # no point trying again this scan
                    break
                results.update(got)
                ids -= got.keys()
                if not ids:
                    break
                prompt = make_prompt([it for it in batch if it["id"] in ids])  # ask again only for the missing ones
            strikes = strikes + 1 if failed else 0
            dead = dead or strikes >= 2  # Google is having a bad time; don't make the scan wait forever
        for it in batch:
            if it["id"] not in results:
                results[it["id"]] = fallback(it["text"], game, it["reaction"])
        on_progress((b + len(batch)) / len(items))
    return results, sum(r["source"] == "keywords" for r in results.values())
