"""Paste a link: download the owner's own Twitch or YouTube video with yt-dlp, then it's scanned like a file.
One download at a time, in its own thread (it's network-bound, so it doesn't wait behind scans)."""
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.parse
from pathlib import Path

from . import settings
from .media import NO_WINDOW
from .paths import ROOT, TEMP, VERSION

log = logging.getLogger("konvix")
HOSTS = ("youtube.com", "youtu.be", "twitch.tv")
PARTS = TEMP / "download"  # half-downloaded pieces; wiped after every download

_lock = threading.Lock()
_state = {"status": "idle"}
_proc = None


def folder():
    return Path(settings.load()["export_folder"]) / "Downloads"


def check_url(url):
    """Returns the cleaned link, or None if it isn't a YouTube or Twitch video link."""
    url = (url or "").strip()
    p = urllib.parse.urlparse(url)
    host = (p.hostname or "").lower()
    if p.scheme not in ("http", "https") or not any(host == h or host.endswith("." + h) for h in HOSTS):
        return None
    return url


# (words in yt-dlp's error, what to tell the owner, offer the "update yt-dlp" button)
REASONS = [
    (("private video", "this video is private"), "This video is private. Make it public or unlisted for a moment, "
     "or download it yourself and choose the file instead.", False),
    (("members-only", "subscriber", "sign in to confirm your age", "age-restricted"), "This video needs you to be "
     "signed in (members-only or age-restricted). Download it yourself and choose the file instead.", False),
    (("not available in your country", "geo restrict", "geo-restrict"), "This video is blocked in your region. "
     "Download it yourself and choose the file instead.", False),
    (("unsupported url",), "That link isn't a single video. Copy the link from the video's own page.", False),
    (("video unavailable", "is unavailable", "does not exist", "has been removed", "http error 404", "vod is gone"),
     "That video wasn't found. It may have been deleted, or the link is incomplete. Check the link and try again.",
     False),
    (("getaddrinfo", "timed out", "connection reset", "network is unreachable", "temporary failure"),
     "Couldn't reach the website. Check your internet connection and try again.", False),
    (("http error 403", "not a bot", "nsig", "signature", "requested format is not available", "unable to extract"),
     "The website changed something and the downloader needs an update. Click \"Update downloader\", then try again.",
     True),
]


def explain(error_text):
    t = error_text.lower()
    for words, msg, update in REASONS:
        if any(w in t for w in words):
            return msg, update
    return ("The download failed. Try again; if it keeps failing, click \"Update downloader\", or download the video "
            "yourself and choose the file instead."), True


def report(step, technical):
    """For the "Copy error report" button: no key, and file paths cut down to the file name."""
    technical = re.sub(r"[A-Za-z]:\\[^\s'\"]*\\([^\\\s'\"]+)", r"\1", technical)
    return f"KonvixKlips {VERSION}\nStep: {step}\nError: {technical.strip()[:1000]}"


def status():
    with _lock:
        return dict(_state)


def start(url):
    global _state
    with _lock:
        if _state["status"] == "running":
            return False
        _state = {"status": "running", "progress": 0.0, "phase": "Starting the download", "url": url}
    threading.Thread(target=_run, args=(url,), daemon=True).start()
    return True


def cancel():
    with _lock:
        if _state["status"] == "running":
            _state["cancelled"] = True
            if _proc and _proc.poll() is None:
                _proc.kill()


def _set(**kw):
    with _lock:
        _state.update(kw)


PROGRESS = "download:KK %(progress.downloaded_bytes)s %(progress.total_bytes)s %(progress.total_bytes_estimate)s"


def args_for(url, out_dir):
    ffmpeg_dir = ROOT / "tools" / "ffmpeg"
    return [sys.executable, "-m", "yt_dlp", "--no-playlist", "--newline", "--progress", "--no-mtime",
            "--progress-template", PROGRESS, "--print", "after_move:KKFILE %(filepath)s", "--no-simulate",
            "-f", "bv*[height<=1080]+ba/b[height<=1080]/b",  # 1080p is plenty for a 1080-wide vertical clip
            "--merge-output-format", "mkv", "-o", "%(title).80B [%(id)s].%(ext)s",
            "-P", f"home:{out_dir}", "-P", f"temp:{PARTS}",
            *(["--ffmpeg-location", str(ffmpeg_dir)] if ffmpeg_dir.exists() else []), "--", url]


def _run(url):
    global _proc
    out_dir = folder()
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(PARTS, ignore_errors=True)
    PARTS.mkdir(parents=True, exist_ok=True)
    errors, path, part = [], None, 0
    # shortcut: no free-space check before downloading (the size often isn't known up front); the audio step
    # checks before extracting.
    try:
        _proc = subprocess.Popen(args_for(url, out_dir), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW,
                                 env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        threading.Thread(target=lambda: errors.extend(_proc.stderr), daemon=True).start()
        last_done = None
        for line in _proc.stdout:
            if line.startswith("KK "):
                done, total, est = (_int(x) for x in line.split()[1:4])
                if last_done is not None and done < last_done:
                    part += 1  # video finished, now the separate audio file
                last_done, size = done, total or est
                if size:
                    _set(progress=min(0.99, done / size), phase=("Downloading the video" if part == 0 else
                                                                 "Downloading the audio"))
            elif line.startswith("KKFILE "):
                path = line[7:].strip()
            elif "Merger" in line or "merging" in line.lower():
                _set(phase="Putting video and audio together", progress=0.99)
        _proc.wait()
        if status().get("cancelled"):
            _set(status="cancelled")
        elif _proc.returncode == 0 and path and Path(path).exists():
            _set(status="done", progress=1.0, path=path, phase="Downloaded")
        else:
            tech = next((e for e in reversed(errors) if "ERROR" in e), errors[-1] if errors else "no output")
            msg, update = explain(tech)
            log.warning("Download failed: %s", tech.strip()[:300])
            _set(status="failed", error=msg, can_update=update, report=report("Downloading a link", tech))
    except OSError as e:
        _set(status="failed", error="The downloader couldn't start. Click \"Update downloader\" and try again.",
             can_update=True, report=report("Downloading a link", repr(e)))
    finally:
        shutil.rmtree(PARTS, ignore_errors=True)


def _int(x):
    try:
        return int(float(x))
    except ValueError:
        return 0  # yt-dlp prints NA when it doesn't know


def update_downloader():
    """pip-updates yt-dlp inside the engine's own Python. Returns the new version text."""
    r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "yt-dlp"], capture_output=True,
                       text=True, creationflags=NO_WINDOW, timeout=300)
    if r.returncode != 0:
        log.warning("yt-dlp update failed: %s", r.stderr.strip()[-300:])
        return None
    v = subprocess.run([sys.executable, "-m", "yt_dlp", "--version"], capture_output=True, text=True,
                       creationflags=NO_WINDOW)
    return v.stdout.strip()
