"""Settings stored as JSON in app data. The Gemini key lives here and nowhere else."""
import json
import threading
from pathlib import Path

from .paths import DATA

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
    "watermark_on": False,
    "watermark_corner": "br",    # tl, tr, bl, br
    "watermark_size": 20,        # percent of the video width
    "watermark_opacity": 80,     # percent
}
WATERMARK = DATA / "watermark.png"


def load():
    try:
        data = json.loads(FILE.read_text("utf-8"))
    except (FileNotFoundError, ValueError):
        data = {}
    return {**DEFAULTS, **data}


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
    return {**s, "gemini_key": "", "has_key": bool(s["gemini_key"]), "has_watermark": WATERMARK.exists()}
