"""The local web server. Listens on 127.0.0.1 only and serves both the API and the built UI."""
import asyncio
import json
import logging
import os
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import cleanup, db, download, jobs, judge, library, media, pipeline, score, settings, subtitles, update
from .jobs import UserError
from .paths import PORT, UI_DIST

log = logging.getLogger("konvix")
app = FastAPI(title="KonvixKlips", docs_url=None, redoc_url=None, openapi_url=None)  # no API browser to poke at
ALLOWED_HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}", "127.0.0.1:5173", "localhost:5173"}  # 5173 = UI dev server


# The page may only load its own files and talk to this engine; nothing may frame it. Inline styles are needed for
# React's style={...}. Links to GitHub still open (CSP doesn't limit following links).
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                               "img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; "
                               "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), usb=(), payment=()",
}


@app.middleware("http")
async def only_this_app(request: Request, call_next):
    # Websites you visit can try to talk to localhost; refuse anything that isn't our own page.
    origin = request.headers.get("origin")
    if request.headers.get("host") not in ALLOWED_HOSTS or (
            origin and origin.split("://", 1)[-1] not in ALLOWED_HOSTS):
        return JSONResponse({"detail": "Forbidden"}, status_code=403)
    response = await call_next(request)
    response.headers.update(SECURITY_HEADERS)
    if request.url.path.startswith("/assets/"):  # built files have a hash in their name; a new build = new names
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    elif not request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-cache"  # always check for a newer UI after an update
    return response


@app.exception_handler(UserError)
async def user_error(request, e):
    return JSONResponse({"detail": str(e), "report": jobs.report(request.url.path, e.report_text())}, status_code=400)


@app.exception_handler(Exception)
async def unexpected_error(request, e):
    log.exception("Request %s failed", request.url.path)
    return JSONResponse({"detail": "Something went wrong. Try again. If it keeps happening, click \"Copy error "
                                   "report\" and paste it to whoever is helping you.",
                         "report": jobs.report(request.url.path, jobs.technical(e))}, status_code=500)


# ---------- settings ----------

@app.get("/api/update")
def update_status():
    """A newer version on GitHub, if there is one: {version, url}, else {}."""
    return update.status()


@app.post("/api/update/install")
def update_install():
    """"Update now": quits the engine and runs the downloaded installer, which starts KonvixKlips again."""
    if db.one("SELECT 1 FROM sessions WHERE status IN ('queued','running')") or download.status()["status"] == "running":
        raise UserError("Wait until the scan, export or download that's running has finished, then update.")
    if not update.ready():
        raise UserError("The update isn't downloaded yet. Try again in a few minutes.")
    # Answer the browser first, then quit so the installer can replace the app's files.
    threading.Timer(1.0, lambda: update.install() and os._exit(0)).start()
    return {"ok": True}


@app.get("/api/ping")
def ping():
    return {"app": "KonvixKlips"}


@app.get("/api/settings")
def get_settings():
    return settings.public(settings.load())


@app.post("/api/settings")
def set_settings(body: dict):
    if not body.get("gemini_key"):
        body.pop("gemini_key", None)  # empty means "keep the saved key"
    return settings.public(settings.save(body))


@app.get("/api/settings/export")
def export_settings():
    """A file with the subtitle style, caption tone, censor and watermark. Never the Gemini key."""
    return JSONResponse(settings.export_shared(),
                        headers={"Content-Disposition": 'attachment; filename="KonvixKlips settings.json"'})


@app.post("/api/settings/import")
async def import_settings(request: Request):
    data = await request.body()
    try:
        if len(data) > 8_000_000:
            raise ValueError("too big")
        return settings.public(settings.import_shared(json.loads(data)))
    except ValueError:  # includes bad JSON
        raise UserError("That file isn't a KonvixKlips settings file. Pick the file made by \"Export settings\".")


@app.post("/api/settings/test-key")
def test_key(body: dict):
    s = settings.load()
    ok, message, model = judge.test_key(body.get("gemini_key") or s["gemini_key"], s["gemini_model"])
    if ok and model != s["gemini_model"]:
        settings.save({"gemini_model": model})
    return {"ok": ok, "message": message}


_dialog_lock = threading.Lock()


@app.post("/api/pick")
def pick(body: dict):
    """Opens a normal Windows file or folder picker. We keep the path; the recording is never copied."""
    import tkinter as tk
    from tkinter import filedialog
    with _dialog_lock:
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        try:
            if body.get("kind") == "folder":
                path = filedialog.askdirectory(parent=root, title="Choose a folder")
            else:
                path = filedialog.askopenfilename(parent=root, title="Choose a recording", filetypes=[
                    ("Videos", "*.mp4 *.mkv *.mov *.flv *.ts *.avi *.webm *.m4v"), ("All files", "*.*")])
        finally:
            root.destroy()
    return {"path": path or None}


@app.post("/api/probe")
def probe(body: dict):
    if "download" in body:  # "Scan it" in the Library sends a file name from the Downloads folder
        return media.probe(str(library.download_path(body["download"])))
    return media.probe(body.get("path", ""))


# ---------- paste a link ----------

@app.post("/api/download")
def start_download(body: dict):
    url = download.check_url(body.get("url"))
    if not url:
        raise UserError("That doesn't look like a YouTube or Twitch video link. Copy the link from the video's page.")
    if not download.start(url):
        raise UserError("A download is already running. Wait for it to finish or cancel it.")
    return download.status()


@app.get("/api/download")
def download_status():
    return download.status()


@app.post("/api/download/cancel")
def cancel_download():
    download.cancel()
    return download.status()


@app.post("/api/download/update")
def update_downloader():
    v = download.update_downloader()
    if not v:
        raise UserError("Couldn't update the downloader. Check your internet connection and try again.")
    return {"version": v}


# ---------- sessions ----------

def _session_out(s):
    s = {**s, "tracks": json.loads(s["tracks"]), "min_score": score.min_score(s["sensitivity"]),
         "missing": not Path(s["path"]).is_file()}
    s.pop("path")  # full paths stay in the engine
    return s


def _get_session(sid):
    s = db.one("SELECT * FROM sessions WHERE id=?", sid)
    if not s:
        raise HTTPException(404, "That session doesn't exist.")
    return s


@app.post("/api/sessions")
def create_session(body: dict):
    info = media.probe(body.get("path", ""))
    labels = body.get("labels") or {}
    tracks = [{**t, "label": labels.get(str(t["index"]), "mixed" if len(info["tracks"]) == 1 else "game")}
              for t in info["tracks"]]
    if not info["tracks"]:
        raise UserError(f"'{info['name']}' has no audio tracks, so there's nothing to listen to.")
    for t in tracks:
        if t["label"] not in ("mic", "discord", "game", "mixed", "none"):
            raise UserError("Unknown track label.")
    sens = max(0, min(100, int(body.get("sensitivity", 50))))
    game = body.get("game") if body.get("game") in ("Fortnite", "Warzone", "Apex", "Rainbow Six Siege", "For Honor") else "Other"
    sid = db.x("INSERT INTO sessions(name, path, game, tracks, sensitivity, duration) VALUES (?,?,?,?,?,?)",
               info["name"], info["path"], game, json.dumps(tracks), sens, info["duration"])
    jobs.submit(sid, "scan")
    return {"id": sid}


@app.get("/api/sessions")
def list_sessions():
    return [_session_out(s) for s in db.q(
        "SELECT s.*, "
        "(SELECT COUNT(*) FROM candidates c WHERE c.session_id=s.id AND c.rank IS NOT NULL "
        " AND c.score >= 30 - 0.3 * s.sensitivity) AS clip_count, "  # same bar as score.min_score
        "(SELECT COUNT(*) FROM candidates c WHERE c.session_id=s.id AND c.status='approved') AS approved_count, "
        "(SELECT COUNT(*) FROM candidates c WHERE c.session_id=s.id AND c.export_path IS NOT NULL) AS exported_count "
        "FROM sessions s ORDER BY s.id DESC")]


@app.post("/api/sessions/{sid}/relink")
def relink(sid: int, body: dict):
    """The recording was moved: point the session at its new place. Must be the same recording (same length)."""
    s = _get_session(sid)
    info = media.probe(body.get("path", ""))
    if abs(info["duration"] - s["duration"]) > 2:
        raise UserError(f"'{info['name']}' is {info['duration'] / 60:.0f} minutes long, but this session's recording "
                        f"was {s['duration'] / 60:.0f} minutes. Pick the same recording.")
    db.x("UPDATE sessions SET path=?, name=? WHERE id=?", info["path"], info["name"], sid)
    return _session_out(_get_session(sid))


# ---------- temporary files ----------

@app.get("/api/cleanup")
def cleanup_size():
    return {"bytes": cleanup.size()}


@app.post("/api/cleanup")
def cleanup_now():
    return {"freed": cleanup.clean(), "bytes": cleanup.size()}


def speech_note(s):
    """A warning when a finished scan had no voices to go on, so a silent recording doesn't look like a bad scan."""
    if s["status"] != "done":
        return ""
    if not any(t["label"] in pipeline.VOICE for t in json.loads(s["tracks"])):
        return ("No track was labeled Mic, Discord or Everything mixed, so shouting and speech weren't used. "
                "Picks are based on game sound only.")
    if not db.one("SELECT 1 FROM transcripts WHERE session_id=? AND words != '[]' LIMIT 1", s["id"]):
        return ("No talking was found in this recording, so picks are based on game sound only. "
                "Was your mic being recorded? Check your recorder's microphone setting.")
    return ""


@app.get("/api/sessions/{sid}")
def get_session(sid: int):
    s = _get_session(sid)
    return {**_session_out(s), "speech_note": speech_note(s)}


@app.get("/api/sessions/{sid}/events")
async def session_events(sid: int, request: Request):
    """Live progress (server-sent events). Ends when the scan stops; the scan itself never depends on this."""
    _get_session(sid)

    async def stream():
        while not await request.is_disconnected():
            s = db.one("SELECT status, job, phase, progress, error FROM sessions WHERE id=?", sid)
            yield f"data: {json.dumps(s)}\n\n"
            if s["status"] not in ("queued", "running"):
                break
            await asyncio.sleep(0.5)

    return StreamingResponse(stream(), media_type="text/event-stream")


@app.post("/api/sessions/{sid}/cancel")
def cancel(sid: int):
    jobs.cancel(sid)
    return {"ok": True}


@app.post("/api/sessions/{sid}/rerun")
def rerun(sid: int, body: dict):
    _not_busy(sid)
    jobs.submit(sid, "ai" if body.get("kind") == "ai" else "scan")
    return {"ok": True}


def _not_busy(sid):
    if _get_session(sid)["status"] in ("queued", "running"):
        raise UserError("This session is busy. Wait for the current scan or export to finish.")


@app.post("/api/sessions/{sid}/export")
def export_clips(sid: int, body: dict):
    _not_busy(sid)
    jobs.submit(sid, "export", watermark=bool(body.get("watermark")))
    return {"ok": True}


@app.post("/api/open-export-folder")
def open_export_folder():
    folder = Path(settings.load()["export_folder"])
    folder.mkdir(parents=True, exist_ok=True)
    os.startfile(folder)  # opens File Explorer
    return {"ok": True}


# ---------- watermark ----------

@app.post("/api/watermark")
async def upload_watermark(request: Request):
    if int(request.headers.get("content-length") or 0) > settings.MAX_WATERMARK:  # refuse before reading it all
        raise UserError("That image is too big. Use a PNG under 5 MB.")
    data = await request.body()
    if len(data) > settings.MAX_WATERMARK:
        raise UserError("That image is too big. Use a PNG under 5 MB.")
    if not data.startswith(settings.PNG):
        raise UserError("The watermark has to be a PNG image (PNG keeps the see-through parts).")
    settings.WATERMARK.write_bytes(data)
    return settings.public(settings.save({"watermark_on": True}))


@app.get("/api/watermark")
def get_watermark():
    if not settings.WATERMARK.exists():
        raise HTTPException(404, "No watermark uploaded.")
    return FileResponse(settings.WATERMARK, media_type="image/png", headers={"Cache-Control": "no-store"})


@app.delete("/api/watermark")
def delete_watermark():
    settings.WATERMARK.unlink(missing_ok=True)
    return settings.public(settings.save({"watermark_on": False}))


# ---------- clips ----------

def _title_on_video(ai):
    """The title as the video shows it (no emoji), plain and censored; the preview picks one like the export."""
    words = subtitles.overlay_title(subtitles.clip_title(ai)).split()
    return {"plain": " ".join(words), "censored": " ".join(subtitles.censor(w) for w in words)}


def _clip_out(s, c):
    ai = json.loads(c["ai"] or "{}")
    lo, hi = pipeline.preview_range(s, c["peak"])
    return {"id": c["id"], "rank": c["rank"], "score": c["score"], "badges": json.loads(c["badges"] or "[]"),
            "peak": c["peak"], "start": c["clip_start"], "end": c["clip_end"], "preview_start": lo,
            "preview_end": hi, "reason": ai.get("reason", ""), "judged_by": ai.get("source", ""),
            "platforms": ai.get("platforms", {}), "title_on_video": _title_on_video(ai),
            "status": c["status"], "speaker": c["speaker"] or "everyone",
            "volume": c["volume"] if c["volume"] is not None else 1.0,
            # file name only: full paths stay in the engine
            "exported": Path(c["export_path"]).name if c["export_path"] and Path(c["export_path"]).exists() else None}


@app.get("/api/sessions/{sid}/clips")
def clips(sid: int, show_all: bool = False):
    s = _get_session(sid)
    rows = db.q("SELECT * FROM candidates WHERE session_id=? AND merged_into IS NULL AND rank IS NOT NULL "
                "AND score>=? ORDER BY rank", sid, score.min_score(s["sensitivity"]))
    return {"total": len(rows), "clips": [_clip_out(s, c) for c in (rows if show_all else rows[:pipeline.TOP])]}


def _get_clip(cid):
    c = db.one("SELECT * FROM candidates WHERE id=?", cid)
    if not c:
        raise HTTPException(404, "That clip doesn't exist.")
    return c


@app.patch("/api/clips/{cid}")
def update_clip(cid: int, body: dict):
    c = _get_clip(cid)
    s = _get_session(c["session_id"])
    if "status" in body:
        if body["status"] not in ("new", "approved", "skipped"):
            raise UserError("Unknown clip status.")
        db.x("UPDATE candidates SET status=? WHERE id=?", body["status"], cid)
    if "start" in body or "end" in body:
        start, end = float(body.get("start", c["clip_start"])), float(body.get("end", c["clip_end"]))
        lo, hi = pipeline.preview_range(s, c["peak"])
        if not (lo - 0.01 <= start < end <= hi + 0.01 and score.MIN_LEN - 0.01 <= end - start <= score.MAX_LEN + 0.01):
            raise UserError("Clips have to be 15 to 30 seconds long.")
        db.x("UPDATE candidates SET clip_start=?, clip_end=? WHERE id=?", round(start, 2), round(end, 2), cid)
    if "platforms" in body:
        ai = json.loads(c["ai"] or "{}")
        for p, fields in body["platforms"].items():
            if p in judge.PLATFORMS:
                ai.setdefault("platforms", {}).setdefault(p, {}).update(
                    {k: str(v) for k, v in fields.items() if k in ("title", "caption", "hashtags")})
        db.x("UPDATE candidates SET ai=? WHERE id=?", json.dumps(ai), cid)
    if "speaker" in body:
        if body["speaker"] not in pipeline.SPEAKERS:
            raise UserError("Unknown speaker choice.")
        db.x("UPDATE candidates SET speaker=? WHERE id=?", body["speaker"], cid)
    if "subtitle" in body:  # {"key": caption key, "text": new text ("" removes it, null undoes the fix)}
        key, text = body["subtitle"].get("key"), body["subtitle"].get("text")
        if not isinstance(key, str) or len(key) > 20 or not (text is None or isinstance(text, str) and len(text) <= 200):
            raise UserError("That subtitle fix isn't valid.")
        edits = json.loads(c["sub_edits"] or "{}")
        if text is None:
            edits.pop(key, None)
        else:
            edits[key] = " ".join(text.split())
        db.x("UPDATE candidates SET sub_edits=? WHERE id=?", json.dumps(edits), cid)
    if "volume" in body:
        v = body["volume"]
        if not isinstance(v, (int, float)) or not 0 <= v <= 2:
            raise UserError("Volume has to be between 0% and 200%.")
        db.x("UPDATE candidates SET volume=? WHERE id=?", round(v, 2), cid)
    if body.get("subtitle_reset"):
        db.x("UPDATE candidates SET sub_edits=NULL WHERE id=?", cid)
    return _clip_out(s, _get_clip(cid))


_clip_locks = {}


@app.get("/api/clips/{cid}/preview")
def preview(cid: int):
    c = _get_clip(cid)
    s = pipeline.load_session(c["session_id"])
    with _clip_locks.setdefault(cid, threading.Lock()):  # two requests for one clip make it once
        out = pipeline.ensure_preview(s, cid, c["peak"])
    return FileResponse(out, media_type="video/mp4")


@app.get("/api/clips/{cid}/subtitles")
def clip_subtitles(cid: int):
    """Captions for the whole preview range, from the speaker chosen on the card. Each word comes with its
    censored form; the export uses exactly the same captions."""
    c = _get_clip(cid)
    return {"captions": pipeline.clip_captions(pipeline.load_session(c["session_id"]), c)}


# ---------- library (exported clips) ----------

@app.get("/api/library")
def library_list():
    recordings, downloads = library.recordings()  # also removes sessions whose recording is gone
    return {"clips": library.clips(), "recordings": recordings, "downloads": downloads}


@app.post("/api/library/recordings/{sid}/show")
def library_show_recording(sid: int):
    library.reveal(library.recording_path(sid))
    return {"ok": True}


@app.post("/api/library/downloads/show")
def library_show_download(body: dict):
    library.reveal(library.download_path(body.get("name")))
    return {"ok": True}


@app.get("/api/library/{cid}/video")
def library_video(cid: int):
    return FileResponse(library.path(cid), media_type="video/mp4")


@app.post("/api/library/{cid}/show")
def library_show(cid: int):
    library.show(cid)
    return {"ok": True}


@app.delete("/api/library/{cid}")
def library_delete(cid: int):
    library.delete(cid)
    return {"ok": True}


# The built UI. Mounted last so /api routes win.
if UI_DIST.exists():
    app.mount("/", StaticFiles(directory=UI_DIST, html=True), name="ui")
