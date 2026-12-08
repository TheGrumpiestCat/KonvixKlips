"""Word-by-word subtitles. The engine groups words into 2-4 word captions and censors them once; the preview
draws those captions as an HTML overlay and the export burns the same captions in as an ASS file, so the two
always match."""
import json
import re

from .paths import PKG

SIZES = {"S": 72, "M": 90, "L": 110}  # text height in pixels on the 1080x1920 frame
CENTER_Y = 1290                        # lower-middle: over the bottom edge of the gameplay and the blur
MARGIN_X = 60
MAX_WORDS = 4
# Gameplay height on the 1080x1920 frame (None = fit the whole width) and where the title's middle goes.
# Bigger and full crop the sides of the gameplay. Captions.jsx uses the same numbers.
FRAMES = {"fit": (None, 520), "bigger": (1440, 120), "full": (1920, 300), "split": (None, 150)}
# Split: the whole game (fit) in a band at the top, and below it a close-up of the middle at 2x the fit size.
SPLIT = {"top": 300, "top_h": 608, "zoom_y": 908, "zoom_h": 1012, "zoom": 2}
TITLE_PX = 80

_swears = None


def swears():
    global _swears
    if _swears is None:
        _swears = set(json.loads((PKG / "keywords.json").read_text("utf-8"))["swears"])
    return _swears


def censor(word):
    """'fucking,' -> 'f******,'. Keeps the first letter and any punctuation."""
    m = re.fullmatch(r"(\W*)([A-Za-z']+)(\W*)", word)
    if not m or m.group(2).lower().strip("'") not in swears():
        return word
    core = m.group(2)
    return m.group(1) + core[0] + "*" * (len(core) - 1) + m.group(3)


def chunks(words):
    """Group words [{w, s, e}] into captions of up to 4 words. A pause or the end of a sentence starts a new one.
    Each caption shows until the next one starts (or 0.4 s after its last word)."""
    groups, cur = [], []
    for w in words:
        if cur and (len(cur) == MAX_WORDS or w["s"] - cur[-1]["e"] > 0.6
                    or (len(cur) >= 2 and cur[-1]["w"][-1:] in ".?!,")):
            groups.append(cur)
            cur = []
        cur.append(w)
    if cur:
        groups.append(cur)
    out = []
    for i, g in enumerate(groups):
        end = g[-1]["e"] + 0.4
        if i + 1 < len(groups):
            end = min(end, groups[i + 1][0]["s"])
        out.append({"s": g[0]["s"], "e": round(max(end, g[-1]["e"]), 2),
                    "words": [{"w": w["w"], "c": censor(w["w"]), "s": w["s"], "e": w["e"]} for w in g]})
    return out


def key(cap):
    """A caption's ID for edits: its start time. Edits stay put when the clip is trimmed."""
    return f"{cap['s']:.2f}"


def edit(caps, edits):
    """Apply the user's fixes {caption key: new text}. Empty text removes the caption. If the word count is the
    same, each word keeps its own timing; otherwise the new words share the caption's time evenly."""
    out = []
    for cap in caps:
        text = edits.get(key(cap))
        if text is None:
            out.append({**cap, "key": key(cap)})
            continue
        new, old = text.split(), cap["words"]
        if not new:
            continue
        if len(new) == len(old):
            words = [{**w, "w": n, "c": censor(n)} for w, n in zip(old, new)]
        else:
            step = (old[-1]["e"] - cap["s"]) / len(new)
            words = [{"w": n, "c": censor(n), "s": round(cap["s"] + i * step, 2),
                      "e": round(cap["s"] + (i + 1) * step, 2)} for i, n in enumerate(new)]
        out.append({**cap, "key": key(cap), "words": words, "edited": True})
    return out


def overlay_title(text):
    """The title as drawn on the video: no emoji (Arial Black has none; the preview strips the same ones)."""
    return " ".join(re.sub("[\U00010000-\U0010FFFF\u2190-\u2BFF\uFE0F\u200D]", "", text or "").split())


def clip_title(ai):
    """The clip's title: the first platform title that isn't empty (TikTok's, normally)."""
    return next((p.get("title") for p in ai.get("platforms", {}).values() if p.get("title")), "")


def _ass_time(t):
    cs = max(0, round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _ass_color(hex_rgb):
    r, g, b = hex_rgb[1:3], hex_rgb[3:5], hex_rgb[5:7]
    return f"&H00{b}{g}{r}".upper()


def safe_color(c):
    return c if isinstance(c, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", c) else "#ff7a1a"


def ass(caps, t0, t1, color, size, use_censor, title="", frame="fit"):
    """An ASS subtitle file for the clip [t0, t1]. One line per spoken word, with that word in the accent color."""
    px = SIZES.get(size, SIZES["M"])
    hi = _ass_color(safe_color(color))
    lines = [
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: 1080", "PlayResY: 1920", "WrapStyle: 0", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
        "MarginR, MarginV, Encoding",
        f"Style: Default,Arial Black,{px},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,"
        f"{round(px * 0.07)},0,5,{MARGIN_X},{MARGIN_X},0,1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    title = overlay_title(title)
    if title:  # the whole clip, same look as the subtitles
        words = " ".join(_esc({"w": w, "c": censor(w)}, use_censor) for w in title.split())
        y = FRAMES.get(frame, FRAMES["fit"])[1]
        lines.append(f"Dialogue: 1,{_ass_time(0)},{_ass_time(t1 - t0)},Default,,0,0,0,,"
                     f"{{\\an5\\pos(540,{y})\\fs{TITLE_PX}\\bord{round(TITLE_PX * 0.07)}}}{words}")
    for cap in caps:
        ws = cap["words"]
        for i in range(len(ws)):
            s = cap["s"] if i == 0 else ws[i]["s"]
            e = ws[i + 1]["s"] if i + 1 < len(ws) else cap["e"]
            s, e = max(s, t0), min(e, t1)
            if e - s < 0.01:
                continue
            text = " ".join(
                (f"{{\\c{hi}}}{_esc(w, use_censor)}{{\\c&H00FFFFFF}}" if j == i else _esc(w, use_censor))
                for j, w in enumerate(ws))
            lines.append(f"Dialogue: 0,{_ass_time(s - t0)},{_ass_time(e - t0)},Default,,0,0,0,,"
                         f"{{\\an5\\pos(540,{CENTER_Y})}}{text}")
    return "\n".join(lines) + "\n"


def _esc(w, use_censor):
    return (w["c"] if use_censor else w["w"]).replace("\\", "").replace("{", "(").replace("}", ")")
