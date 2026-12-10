"""Everything that calls ffmpeg / ffprobe. Big files are only ever streamed through ffmpeg, never read into memory."""
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from .jobs import UserError
from .paths import FFMPEG, FFPROBE, TEMP

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)  # don't flash a console window on Windows
SR = 16000  # audio sample rate used for analysis and Whisper


def probe(path):
    p = Path(path)
    if not p.is_file():
        raise UserError(f"Can't find the file '{p.name}'. It may have been moved or deleted.")
    out = subprocess.run([FFPROBE, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(p)],
                         capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    info = json.loads(out.stdout or "{}") if out.returncode == 0 else {}
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    try:
        duration = float(info["format"]["duration"])
    except (KeyError, ValueError):
        duration = 0
    if not video or duration <= 0:
        raise UserError(f"'{p.name}' couldn't be read as a video. It may be corrupt or in an unsupported "
                        "format. Try re-recording it, or converting it to MP4 first.")
    num, _, den = video.get("avg_frame_rate", "0/1").partition("/")
    fps = float(num) / float(den) if den and float(den) else 0
    audio = [s for s in streams if s.get("codec_type") == "audio"]
    tracks = [{"index": i, "title": (s.get("tags") or {}).get("title") or f"Track {i + 1}",
               "codec": s.get("codec_name"), "channels": s.get("channels")} for i, s in enumerate(audio)]
    return {"name": p.name, "path": str(p), "duration": duration, "width": video.get("width"),
            "height": video.get("height"), "fps": round(fps, 2), "tracks": tracks}


def raw_path(session_id, track_index):
    return TEMP / f"session{session_id}" / f"track{track_index}.raw"


def extract_audio(job, path, track_indexes, duration):
    """One pass over the recording writes each wanted track as 16 kHz mono raw audio. Cached between runs."""
    todo = [i for i in track_indexes if not raw_path(job.sid, i).exists()]
    if not todo:
        return
    out_dir = raw_path(job.sid, 0).parent
    out_dir.mkdir(parents=True, exist_ok=True)
    need = duration * SR * 2 * len(todo)
    free = shutil.disk_usage(out_dir).free
    if free < need + 1e9:
        raise UserError(f"Not enough disk space. Scanning this recording needs about {need / 1e9 + 1:.1f} GB free "
                        f"on the drive with {out_dir.anchor}, but only {free / 1e9:.1f} GB is free.")

    args = [FFMPEG, "-nostdin", "-v", "error", "-y", "-i", path]
    for i in todo:
        args += ["-map", f"0:a:{i}", "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le",
                 str(raw_path(job.sid, i).with_suffix(".part"))]
    error = run_with_progress(job, args, duration)
    if error is not None:
        raise UserError(f"Couldn't read the audio from '{Path(path).name}'. The file may be damaged.",
                        f"ffmpeg: {error}")
    for i in todo:
        raw_path(job.sid, i).with_suffix(".part").replace(raw_path(job.sid, i))


def run_with_progress(job, args, duration, cwd=None):
    """Runs ffmpeg, reporting progress to the job and stopping it if the job is cancelled.
    Returns None on success, or the last line ffmpeg printed on failure."""
    args = args[:1] + ["-progress", "pipe:1", "-nostats"] + args[1:]
    with tempfile.TemporaryFile() as err:
        proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=err, text=True, cwd=cwd,
                                creationflags=NO_WINDOW)
        try:
            for line in proc.stdout:
                if line.startswith("out_time_us="):
                    try:
                        job.update(int(line.split("=")[1]) / 1e6 / duration)
                    except ValueError:
                        pass  # ffmpeg prints N/A before the first frame
                job.check()
            proc.wait()
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        if proc.returncode == 0:
            return None
        err.seek(0)
        return (err.read().decode("utf-8", "replace").strip().splitlines() or [""])[-1]


def preview_path(clip_id):
    return TEMP / "previews" / f"clip{clip_id}.mp4"


def make_preview(path, track_indexes, start, end, out):
    """Small 540p MP4 the browser can play, with all used tracks mixed together."""
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_suffix(".part.mp4")
    if len(track_indexes) > 1:
        ins = "".join(f"[0:a:{i}]" for i in track_indexes)
        audio = [f"{ins}amix=inputs={len(track_indexes)}:normalize=0,alimiter=limit=0.95[a]"]
    else:
        audio = [f"[0:a:{track_indexes[0]}]anull[a]"] if track_indexes else []
    graph = ";".join(["[0:v:0]scale=-2:540,fps=30[v]"] + audio)
    args = [FFMPEG, "-nostdin", "-v", "error", "-y", "-ss", f"{start:.3f}", "-i", path, "-t", f"{end - start:.3f}",
            "-filter_complex", graph, "-map", "[v]"] + (["-map", "[a]"] if audio else []) + [
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "28", "-c:a", "aac", "-b:a", "96k",
            "-movflags", "+faststart", str(part)]
    r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    if r.returncode != 0:
        part.unlink(missing_ok=True)
        raise UserError(f"Couldn't make a preview from '{Path(path).name}'. The file may be damaged.",
                        f"ffmpeg: {r.stderr.strip()[-500:]}")
    part.replace(out)
