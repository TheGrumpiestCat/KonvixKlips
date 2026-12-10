"""Export: one finished 1080x1920 MP4 per approved clip, with the blurred background, burned-in subtitles
and an optional watermark."""
import json
import re
import shutil
from datetime import date
from pathlib import Path

from . import db, media, pipeline, settings, subtitles
from .jobs import UserError
from .paths import FFMPEG, TEMP

W, H = 1080, 1920
VOLUME = {"game": 0.8, "mic": 1.0, "discord": 1.0, "mixed": 1.0}  # game a bit lower so voices stay clear
WM_MARGIN = 40


def run_export(job, watermark):
    s = pipeline.load_session(job.sid)
    pipeline.need_original(s)
    clips = db.q("SELECT * FROM candidates WHERE session_id=? AND status='approved' AND merged_into IS NULL "
                 "ORDER BY rank", job.sid)
    if not clips:
        raise UserError("No clips are approved yet. Click Approve on the clips you want, then export.")
    st = settings.load()
    folder = Path(st["export_folder"])
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError:
        raise UserError(f"Can't create the export folder '{folder.name}'. Choose a different one in Settings.")
    info = media.probe(s["path"])  # also checks the recording is still there
    for i, c in enumerate(clips):
        job.phase(f"Exporting clip {i + 1} of {len(clips)}", i / len(clips), (i + 1) / len(clips))
        out = export_clip(job, s, c, info, st, watermark and settings.WATERMARK.exists(), folder)
        db.x("UPDATE candidates SET export_path=? WHERE id=?", str(out), c["id"])


def file_name(game, title, day, folder):
    """'<game> - <short title> - <date>.mp4', with characters Windows or phones dislike removed."""
    t = re.sub(r"[^A-Za-z0-9 '!&(),._-]", "", title)
    t = re.sub(r"\s+", " ", t).strip(" .")[:50].strip(" .") or "clip"
    base = f"{game} - {t} - {day}"
    p, n = folder / f"{base}.mp4", 2
    while p.exists():
        p, n = folder / f"{base} ({n}).mp4", n + 1
    return p


def _watermark_filter(st):
    size = max(5, min(60, int(st["watermark_size"])))
    alpha = max(5, min(100, int(st["watermark_opacity"]))) / 100
    corner = st["watermark_corner"] if st["watermark_corner"] in ("tl", "tr", "bl", "br") else "br"
    x = WM_MARGIN if corner[1] == "l" else f"W-w-{WM_MARGIN}"
    y = WM_MARGIN if corner[0] == "t" else f"H-h-{WM_MARGIN}"
    return f"[1:v]scale={W * size // 100}:-1,format=rgba,colorchannelmixer=aa={alpha}[wm]", f"overlay={x}:{y}"


def build_args(src, tracks, start, end, fps, ass_name, wm_settings, out, volume=1.0, frame="fit"):
    """The ffmpeg command. The background is blurred at quarter size, which looks the same and is much faster."""
    gh = subtitles.FRAMES.get(frame, subtitles.FRAMES["fit"])[0]
    graph = [
        f"[0:v]fps={fps},split=2[a][b]",
        f"[a]scale={W // 4}:{H // 4}:force_original_aspect_ratio=increase,crop={W // 4}:{H // 4},"
        f"gblur=sigma=12,eq=brightness=-0.3,scale={W}:{H}[bg]",
    ]
    if frame == "split":  # the whole game on top, a close-up of the middle below: fills the phone, nothing cut
        top, top_h, zoom_y, zoom_h, zoom = (subtitles.SPLIT[k] for k in ("top", "top_h", "zoom_y", "zoom_h", "zoom"))
        graph += [
            "[b]split=2[b1][b2]",
            f"[b1]scale={W}:{top_h}:force_original_aspect_ratio=decrease[whole]",
            f"[b2]scale={W * zoom}:{zoom_h}:force_original_aspect_ratio=increase,crop={W}:{zoom_h}[close]",
            f"[bg][whole]overlay=(W-w)/2:{top}+({top_h}-h)/2[top]",
            f"[top][close]overlay=0:{zoom_y}[base]",
        ]
    else:
        graph += [
            f"[b]scale={W}:{gh}:force_original_aspect_ratio=increase,crop={W}:{gh}[fg]" if gh  # bigger/full: cut sides
            else f"[b]scale={W}:{H}:force_original_aspect_ratio=decrease[fg]",
            "[bg][fg]overlay=(W-w)/2:(H-h)/2[base]",
        ]
    last = "base"
    if wm_settings:
        scale, place = _watermark_filter(wm_settings)
        graph += [scale, f"[base][wm]{place}[marked]"]
        last = "marked"
    # Subtitles: the .ass file sits in ffmpeg's working folder, so its name needs no escaping.
    graph.append(f"[{last}]subtitles={ass_name}:fontsdir='C\\:/Windows/Fonts',format=yuv420p[v]")
    ins = "".join(f"[0:a:{t['index']}]volume={VOLUME[t['label']]}[t{t['index']}];" for t in tracks)
    mix = "".join(f"[t{t['index']}]" for t in tracks)
    if tracks:
        graph.append(f"{ins}{mix}amix=inputs={len(tracks)}:normalize=0,volume={volume:g},alimiter=limit=0.95,aresample=48000[aout]")
    args = [FFMPEG, "-nostdin", "-v", "error", "-y", "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}", "-i", src]
    if wm_settings:
        args += ["-i", str(settings.WATERMARK)]
    args += ["-filter_complex", ";".join(graph), "-map", "[v]"] + (["-map", "[aout]"] if tracks else [])
    args += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-profile:v", "high", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-f", "mp4", str(out)]
    return args


def export_clip(job, s, c, info, st, watermark, folder):
    start, end = c["clip_start"], c["clip_end"]
    need = (end - start) * 1.5e6 + 200e6
    if shutil.disk_usage(folder).free < need:
        raise UserError(f"Not enough disk space in the export folder. Exporting needs about {need / 1e9:.1f} GB free.")

    ai = json.loads(c["ai"] or "{}")
    title = subtitles.clip_title(ai)
    caps = pipeline.clip_captions(s, c)
    ass_file = TEMP / f"export_{c['id']}.ass"
    ass_file.write_text(subtitles.ass(caps, start, end, st["sub_color"], st["sub_size"], st["censor"],
                                      title if st["show_title"] else "", settings.layout(st)), "utf-8")
    out = file_name(s["game"], title or "clip", (s["created"] or str(date.today()))[:10], folder)
    part = out.with_name(out.stem + ".part")
    fps = min(30, info["fps"] or 30)
    try:
        error = media.run_with_progress(
            job, build_args(s["path"], s["tracks"], start, end, fps, ass_file.name, st if watermark else None, part,
                       c["volume"] if c["volume"] is not None else 1.0, settings.layout(st)),
            end - start, cwd=TEMP)
        if error is not None:
            raise UserError(f"Exporting '{out.name}' failed. Try again. If it keeps happening, click \"Copy error "
                            "report\" and paste it to whoever is helping you.", f"ffmpeg: {error}")
        part.replace(out)
    finally:
        part.unlink(missing_ok=True)  # never leave half-written files behind, even when cancelled
        ass_file.unlink(missing_ok=True)
    return out
