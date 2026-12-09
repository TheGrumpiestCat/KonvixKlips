"""Settings stored as JSON in app data. The Gemini key lives here and nowhere else."""
import base64
import json
import re
import threading
from pathlib import Path

from .paths import DATA, VERSION

FILE = DATA / "settings.json"
DEFAULTS = {
    "gemini_key": "",
    "gemini_model": "gemini-flash-latest",  # Google's alias for the newest Flash; replaced automatically if it 404s
    "whisper_model": "small",
    "export_folder": str(Path.home() / "Videos" / "KonvixKlips"),
    "first_run_done": False,
    "caption_tone": "hype and funny",
    "sub_color": "#ff7a1a",      # highlight color of the word being spoken
    "sub_size": "M",             # S, M or L
    "censor": False,
    "frame": "fit",              # how big the gameplay is: fit, bigger, full (subtitles.FRAMES)
    "show_title": True,          # the clip's title at the top of the video
    "split": False,              # split screen (whole game + close-up); overrides "frame" when on
    "watermark_on": False,
    "watermark_corner": "br",    # tl, tr, bl, br
    "watermark_size": 20,        # percent of the video width
    "watermark_opacity": 80,     # percent
    "updated_from": "",          # the version the installer last replaced (for Patch notes); "" = none
}
WATERMARK = DATA / "watermark.png"


def load():
    try:
        data = json.loads(FILE.read_text("utf-8"))
    except (FileNotFoundError, ValueError):
        data = {}
    if data.get("frame") == "split":  # split screen used to be a gameplay size; it's its own switch now
        data.update(frame="fit", split=True)
    return {**DEFAULTS, **data}


def layout(s):
    """The video layout for the export: split screen when it's on, else the gameplay size."""
    return "split" if s["split"] else s["frame"]


_lock = threading.Lock()  # sliders can send several saves at once; don't let them overwrite each other


def save(changes):
    with _lock:
        s = load()
        s.update({k: v for k, v in changes.items() if k in DEFAULTS})
        tmp = FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(s, indent=2), "utf-8")
        tmp.replace(FILE)  # write-then-rename so a crash never leaves a half-written file
    return s


def public(s):
    """What the browser may see: never the key itself."""
    return {**s, "gemini_key": "", "has_key": bool(s["gemini_key"]), "has_watermark": WATERMARK.exists(),
            "version": VERSION}


# ---------- settings export / import (to share a look with a friend's install) ----------
# Only the look of the clips travels. Never the Gemini key, and nothing tied to this PC (folders, models).
SHARED = {
    "caption_tone": lambda v: isinstance(v, str) and 0 < len(v) <= 100,
    "sub_color": lambda v: isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v),
    "sub_size": lambda v: v in ("S", "M", "L"),
    "censor": lambda v: isinstance(v, bool),
    "frame": lambda v: v in ("fit", "bigger", "full"),
    "split": lambda v: isinstance(v, bool),
    "show_title": lambda v: isinstance(v, bool),
    "watermark_on": lambda v: isinstance(v, bool),
    "watermark_corner": lambda v: v in ("tl", "tr", "bl", "br"),
    "watermark_size": lambda v: isinstance(v, int) and 5 <= v <= 60,
    "watermark_opacity": lambda v: isinstance(v, int) and 0 <= v <= 100,
}
PNG = b"\x89PNG\r\n\x1a\n"
MAX_WATERMARK = 5_000_000


def export_shared():
    s = load()
    out = {"konvixklips_settings": 1, **{k: s[k] for k in SHARED}}
    if WATERMARK.exists():
        out["watermark_png"] = base64.b64encode(WATERMARK.read_bytes()).decode()
    return out


def import_shared(data):
    """Checks a settings file and applies it. Returns the saved settings; raises ValueError if it isn't one."""
    if not isinstance(data, dict) or data.get("konvixklips_settings") != 1:
        raise ValueError("not a settings file")
    changes = {k: data[k] for k in SHARED if k in data and SHARED[k](data[k])}
    png = None
    if "watermark_png" in data:
        try:
            png = base64.b64decode(data["watermark_png"], validate=True)
        except (ValueError, TypeError):
            png = b""
        if not png.startswith(PNG) or len(png) > MAX_WATERMARK:
            raise ValueError("bad watermark")
    if png:
        WATERMARK.write_bytes(png)
    return save(changes)
