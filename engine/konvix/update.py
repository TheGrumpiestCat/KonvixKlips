"""Update check: at most once a day, ask GitHub for the latest release of the public repo. If it's newer, the
UI shows a banner with a download button. Nothing is ever downloaded or installed without the user clicking.
Only the release list is fetched; nothing about the user is sent."""
import json
import logging
import re
import threading
import time
import urllib.request

from .paths import DATA, VERSION

log = logging.getLogger("konvix")
REPO = "TheGrumpiestCat/KonvixKlips"
CACHE = DATA / "update.json"
DAY = 86400


def newer(tag, current=VERSION):
    """'v1.2.0' > '1.1.9'? Tags that aren't versions are ignored."""
    nums = lambda v: [int(x) for x in re.findall(r"\d+", v)][:3]
    return bool(re.search(r"\d", tag or "")) and nums(tag) > nums(current)


def _fetch():
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest",
                                 headers={"User-Agent": "KonvixKlips", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        rel = json.load(r)
    exe = next((a["browser_download_url"] for a in rel.get("assets", []) if a["name"].lower().endswith(".exe")), None)
    return {"tag": rel.get("tag_name", ""), "url": exe or rel.get("html_url", "")}


def _load():
    try:
        return json.loads(CACHE.read_text("utf-8"))
    except (FileNotFoundError, ValueError):
        return {}


def check():
    """Runs at start-up in the background. Failures (offline, no release yet) are silent."""
    cache = _load()
    if time.time() - cache.get("checked", 0) < DAY:
        return
    try:
        cache = {**_fetch(), "checked": time.time()}
    except Exception as e:  # offline, rate-limited, no releases yet (404): try again tomorrow
        log.info("Update check skipped: %s", type(e).__name__)
        cache = {**cache, "checked": time.time()}
    CACHE.write_text(json.dumps(cache), "utf-8")


def start():
    threading.Thread(target=check, daemon=True, name="update-check").start()


def status():
    c = _load()
    if newer(c.get("tag")) and c.get("url", "").startswith(f"https://github.com/{REPO}/"):
        return {"version": c["tag"].lstrip("v"), "url": c["url"]}
    return {}
