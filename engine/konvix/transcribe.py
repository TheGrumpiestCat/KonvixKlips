"""Pass 2a: Whisper on candidate windows only. Results are cached in the database, so a window is never
transcribed twice."""
import json
import os
import threading

from . import audio, db, settings
from .paths import MODELS

# The model downloader (Hugging Face) is noisy on Windows and sends usage stats by default. Must be set before
# it's imported.
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

def physical_cores():
    """Physical CPU cores. os.cpu_count() counts each core twice on CPUs with SMT/Hyper-Threading, and Whisper is
    slower with more threads than physical cores (measured on a 6-core Ryzen: 6 threads beat 10)."""
    try:
        import ctypes
        k, size = ctypes.windll.kernel32, ctypes.c_ulong(0)
        k.GetLogicalProcessorInformation(None, ctypes.byref(size))
        buf = ctypes.create_string_buffer(size.value)
        if not k.GetLogicalProcessorInformation(buf, ctypes.byref(size)):
            return None
        ptr = ctypes.sizeof(ctypes.c_void_p)  # each entry: ProcessorMask (pointer size), Relationship (4 bytes), ...
        step = 32 if ptr == 8 else 24
        return sum(buf.raw[i + ptr] == 0 for i in range(0, size.value, step)) or None  # 0 = RelationProcessorCore
    except (AttributeError, OSError):
        return None


_model = None
_model_name = None
_lock = threading.Lock()  # one transcription at a time: the scan and the subtitle preview can both ask


def _get_model(name):
    global _model, _model_name
    if _model is None or _model_name != name:
        from faster_whisper import WhisperModel  # slow import, so only when needed
        opts = dict(device="cpu", compute_type="int8", download_root=str(MODELS),
                    cpu_threads=physical_cores() or max(1, (os.cpu_count() or 4) // 2))
        try:
            _model = WhisperModel(name, local_files_only=True, **opts)  # already on this PC: no internet needed
        except Exception:  # not downloaded yet (the library raises different errors for this)
            _model = WhisperModel(name, **opts)  # first use downloads it (~250-500 MB) into app data
        _model_name = name
    return _model


def unload():
    """Frees the speech model (hundreds of MB) while nothing needs it; the next scan loads it again in seconds."""
    global _model, _model_name
    with _lock:
        _model = _model_name = None


def words_for(session_id, track_index, raw_file, start, end):
    """Word list [{w, s, e}] with times in seconds from the start of the recording."""
    name = settings.load()["whisper_model"]
    sql = "SELECT words FROM transcripts WHERE session_id=? AND track=? AND win_start=? AND win_end=? AND model=?"
    row = db.one(sql, session_id, track_index, start, end, name)
    if row:
        return json.loads(row["words"])
    with _lock:
        row = db.one(sql, session_id, track_index, start, end, name)  # done by someone else while we waited?
        if row:
            return json.loads(row["words"])
        segments, _ = _get_model(name).transcribe(audio.read_slice(raw_file, start, end), language="en",
                                                   word_timestamps=True, vad_filter=True)
        words = [{"w": w.word.strip(), "s": round(start + w.start, 2), "e": round(start + w.end, 2)}
                 for seg in segments for w in (seg.words or []) if w.word.strip()]
        db.x("INSERT OR REPLACE INTO transcripts VALUES (?,?,?,?,?,?)",
             session_id, track_index, start, end, name, json.dumps(words))
    return words
