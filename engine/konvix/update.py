"""Updates: every time the app starts, ask GitHub for the latest release of the public repo. Only the release list and
the installer are fetched; nothing about the user is sent.

The installed app downloads a newer installer in the background and installs it the next time KonvixKlips starts
(or right away when the user clicks "Update now"). Inno Setup's /SILENT mode shows only a progress window and
starts the app again when it's done. The dev setup (start.bat) only shows a banner with a link."""
import hashlib
import json
import logging
import re
import subprocess
import threading
import time
import urllib.request

from .paths import DATA, FROZEN, ROOT, VERSION

log = logging.getLogger("konvix")
REPO = "TheGrumpiestCat/KonvixKlips"
CACHE = DATA / "update.json"
FOLDER = DATA / "update"
_failed = False  # this start's background download failed: the banner offers the manual download instead


def note_upgrade():
    """The installer leaves updated_from.txt (the version it replaced); keep it for the Patch notes tab."""
    from . import settings
    f = ROOT / "updated_from.txt"
    try:
        old = f.read_text("utf-8").strip()
        f.unlink()
    except OSError:
        return
    if re.fullmatch(r"\d+\.\d+\.\d+", old):
        settings.save({"updated_from": old})


def newer(tag, current=VERSION):
    """'v1.2.0' > '1.1.9'? Tags that aren't versions are ignored."""
    nums = lambda v: [int(x) for x in re.findall(r"\d+", v)][:3]
    return bool(re.search(r"\d", tag or "")) and nums(tag) > nums(current)


def _fetch():
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest",
                                 headers={"User-Agent": "KonvixKlips", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        rel = json.load(r)
    exe = next((a for a in rel.get("assets", []) if a["name"].lower().endswith(".exe")), None)
    return {"tag": rel.get("tag_name", ""), "url": exe["browser_download_url"] if exe else rel.get("html_url", ""),
            "size": exe["size"] if exe else 0, "digest": (exe or {}).get("digest") or ""}


def _load():
    try:
        return json.loads(CACHE.read_text("utf-8"))
    except (FileNotFoundError, ValueError):
        return {}


def _trusted(c):
    return c.get("url", "").startswith(f"https://github.com/{REPO}/")


def installer(c=None):
    """Where the installer for the cached release goes (or is)."""
    c = c or _load()
    return FOLDER / f"KonvixKlips-Setup-{re.sub(r'[^0-9.]', '', c.get('tag', ''))}.exe"


def check():
    """Runs at start-up in the background. Failures (offline, no release yet) are silent."""
    global _failed
    cache = _load()
    try:  # every start (owner's choice); one small request, well under GitHub's 60 an hour
        cache = {**_fetch(), "checked": time.time()}
        CACHE.write_text(json.dumps(cache), "utf-8")
    except Exception as e:  # offline, rate-limited, no releases yet (404): keep the last answer, try at next start
        log.info("Update check skipped: %s", type(e).__name__)
    if FROZEN and newer(cache.get("tag")) and _trusted(cache) and "/releases/download/" in cache["url"]:
        try:
            _download(cache)
        except Exception as e:  # tried again at the next start
            _failed = True
            log.info("Update download failed: %s", type(e).__name__)


def _download(c):
    out = installer(c)
    if out.exists():
        return
    FOLDER.mkdir(exist_ok=True)
    part = out.with_suffix(".part")
    sha = hashlib.sha256()
    req = urllib.request.Request(c["url"], headers={"User-Agent": "KonvixKlips"})
    with urllib.request.urlopen(req, timeout=60) as r, open(part, "wb") as f:
        while block := r.read(1 << 20):
            f.write(block)
            sha.update(block)
    # Only a complete, unchanged file is ever run: same size as GitHub says, same SHA-256 when GitHub gives one.
    if part.stat().st_size != c.get("size") or (c.get("digest") and c["digest"] != "sha256:" + sha.hexdigest()):
        part.unlink()
        raise ValueError("installer size or checksum doesn't match")
    part.replace(out)
    log.info("Update %s downloaded", c["tag"])


def ready():
    """The downloaded installer for a newer version, or None."""
    exe = installer() if newer(_load().get("tag")) else None
    return exe if exe and exe.exists() else None


def install():
    """Starts the downloaded update. Returns False if there's none, or if this one was already tried and the app
    came back on the old version (it then starts normally instead of trying again and again)."""
    exe = ready()
    if not exe:
        return False
    tried = exe.with_suffix(".tried")
    if tried.exists():
        log.warning("Update %s didn't install; starting the old version", exe.name)
        exe.unlink(missing_ok=True)
        tried.unlink()
        return False
    tried.touch()
    run(exe)
    return True


def tidy():
    """At start-up, before any download: delete old installers, markers and half-downloaded files."""
    keep = ready()
    for f in FOLDER.glob("*") if FOLDER.exists() else ():
        if not keep or f not in (keep, keep.with_suffix(".tried")):
            f.unlink(missing_ok=True)


def run(exe):
    """Starts the installer on its own, so it keeps going after the engine quits. It closes nothing that's open,
    because the engine quits right after this; it starts KonvixKlips again when it's done."""
    subprocess.Popen([str(exe), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART"],
                     creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP, close_fds=True)


def start():
    threading.Thread(target=check, daemon=True, name="update-check").start()


def status():
    c = _load()
    if newer(c.get("tag")) and _trusted(c):
        is_ready = bool(FROZEN and ready())
        # The installed app downloads it by itself; until that's done the banner says so instead of offering a link
        downloading = FROZEN and not is_ready and not _failed and "/releases/download/" in c["url"]
        return {"version": c["tag"].lstrip("v"), "url": c["url"], "ready": is_ready, "downloading": downloading}
    return {}
