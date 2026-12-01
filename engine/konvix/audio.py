"""Pass 1: cheap loudness scan. Works in 1-second steps on the raw audio files, reading 10 minutes at a time."""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

SR = 16000


def loudness_db(raw_file, chunk_seconds=600):
    """Loudness of every 1-second window, in dB. Memory use stays ~40 MB however long the recording is."""
    with open(raw_file, "rb") as f:
        f.seek(0, 2)
        n = f.tell() // 2 // SR
        f.seek(0)
        out = np.empty(n, dtype=np.float32)
        for i in range(0, n, chunk_seconds):
            j = min(n, i + chunk_seconds)
            x = np.fromfile(f, dtype=np.int16, count=(j - i) * SR).astype(np.float32) / 32768
            out[i:j] = 10 * np.log10(np.mean(x.reshape(-1, SR) ** 2, axis=1) + 1e-10)
    return out


def read_slice(raw_file, start, end):
    """A short piece of audio (float32, -1..1) for Whisper."""
    with open(raw_file, "rb") as f:
        f.seek(int(start * SR) * 2)
        return np.fromfile(f, dtype=np.int16, count=int((end - start) * SR)).astype(np.float32) / 32768


def excess(db, win=60, floor=-50):
    """How much louder each second is than the surrounding minute (the rolling baseline)."""
    if len(db) == 0:
        return db
    pad = np.pad(db, win // 2, mode="edge")
    base = np.median(sliding_window_view(pad, win + 1), axis=1)
    return db - np.maximum(base, floor)  # floor: a muted mic shouldn't make tiny noises look huge


def jumps(db):
    """Sudden change: this second vs the average of the 3 before it (up or down)."""
    out = np.zeros_like(db)
    if len(db) > 3:
        c = np.cumsum(np.insert(db, 0, 0))
        prev3 = (c[3:-1] - c[:-4]) / 3
        out[3:] = np.abs(db[3:] - prev3)
    return out


def threshold(sensitivity):
    """Slider 0 ("only the best") .. 100 ("catch everything") -> dB above baseline. Balanced (50) = 10 dB."""
    return 15 - 0.1 * sensitivity


def detect(voice, game_jump, T, max_count):
    """Find candidate peaks. voice = per-second excess dB of the voice tracks, game_jump = per-second jumps
    of the game track. Returns [(peak_second, strength)] strongest first."""
    n = len(voice)
    if n == 0:
        return []
    sustained = np.convolve(voice, np.ones(4) / 4, mode="same")  # 4 seconds of shouting
    strength = np.maximum.reduce([voice, sustained + 3, game_jump - 3])
    hot = np.flatnonzero((voice > T) | (sustained > T - 3) | (game_jump > T + 3))
    peaks = []
    if len(hot):
        groups = np.split(hot, np.flatnonzero(np.diff(hot) > 8) + 1)  # hot seconds within 8 s = one moment
        for g in groups:
            p = int(g[np.argmax(strength[g])])
            peaks.append((p, float(strength[p])))
    peaks.sort(key=lambda t: -t[1])
    return peaks[:max_count]


def signals(voice, game_jump, T, peak):
    """Per-candidate audio signals, 0..1, plus where the reaction fades out."""
    n = len(voice)
    a, b = max(0, peak - 3), min(n, peak + 7)
    v = voice[a:b]
    reaction = 0.7 * np.clip((v.max() - T / 2) / 20, 0, 1) + 0.3 * float(np.mean(v > T))
    fail = float(np.clip((game_jump[a:b].max() - T / 2) / 20, 0, 1)) if len(game_jump) else 0.0
    fade = peak + 1
    while fade < min(n - 1, peak + 20) and not (voice[fade] < T / 2 and voice[fade + 1] < T / 2):
        fade += 1
    return {"reaction": round(float(reaction), 3), "fail": round(fail, 3), "fade_end": float(fade + 1)}
