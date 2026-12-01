"""Pass 2b: read on-screen events (your kills, round and match wins) for games with a preset in presets/.
Frames are sampled at 1 fps inside the candidate window only, and only the preset's regions are read."""
import json
import re
import subprocess
import threading

import numpy as np

from .media import NO_WINDOW
from .paths import FFMPEG, PKG

W, H = 1280, 720   # frames are scaled to this before cropping; big enough for the text reader
FPS = 1            # pop-ups and banners stay on screen for 2-4 s
SAME_EVENT = 4.0   # the same event seen again within this many seconds is one event

_ocr, _lock = None, threading.Lock()


def preset(game):
    p = PKG / "presets" / (re.sub(r"[^a-z0-9]+", "_", (game or "").lower()).strip("_") + ".json")
    return json.loads(p.read_text("utf-8")) if p.exists() else None


def _reader():
    global _ocr
    if _ocr is None:
        from rapidocr import RapidOCR  # slow import; only games with a preset need it
        _ocr = RapidOCR(params={"Global.use_cls": False, "Global.log_level": "critical"})
    return _ocr


def normalize(text):
    return re.sub(r"[^A-Z0-9]", "", text.upper())


def yellow_pixels(crop):
    b, g, r = (crop[..., i].astype(np.int16) for i in range(3))
    return int(((r > 190) & (g > 150) & (b < 80) & (r - b > 140)).sum())


def frame_events(frame, pre):
    """Event types visible in one BGR frame (W x H)."""
    found = set()
    for reg in pre["regions"].values():
        x0, y0, x1, y1 = reg["box"]
        crop = frame[int(y0 * H):int(y1 * H), int(x0 * W):int(x1 * W)]
        if yellow_pixels(crop) < reg.get("needs_yellow", 0):
            continue
        with _lock:  # the reader isn't thread-safe
            lines = _reader()(crop).txts or ()
        for line in map(normalize, lines):
            found |= {kind for kind, rx in reg["events"].items() if re.search(rx, line)}
    return found


def events(path, start, end, pre, check=lambda: None):
    """[{"t": seconds into the recording, "type": "kill"|"win"}] between start and end."""
    # shortcut: frames are stretched to 16:9; ultrawide recordings would need per-aspect regions in the preset.
    args = [FFMPEG, "-nostdin", "-v", "error", "-ss", f"{start:.3f}", "-i", str(path), "-t", f"{end - start:.3f}",
            "-map", "0:v:0", "-vf", f"fps={FPS},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "bgr24", "pipe:1"]
    out, last = [], {}
    proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
    try:
        i, size = 0, W * H * 3
        while len(buf := proc.stdout.read(size)) == size:  # one frame at a time, never the whole video
            t = start + i / FPS
            for kind in frame_events(np.frombuffer(buf, np.uint8).reshape(H, W, 3), pre):
                if t - last.get(kind, -1e9) > SAME_EVENT:
                    out.append({"t": round(t, 1), "type": kind})
                last[kind] = t
            i += 1
            check()
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait()
    return out
