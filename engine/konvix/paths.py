"""Where everything lives. User data always goes to %LOCALAPPDATA%\\KonvixKlips, never the project folder."""
import os
import shutil
from pathlib import Path

PORT = 47821

DATA = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "KonvixKlips"
TEMP = DATA / "temp"
MODELS = DATA / "models"
for _p in (DATA, TEMP, MODELS):
    _p.mkdir(parents=True, exist_ok=True)

PKG = Path(__file__).resolve().parent          # engine/konvix
ROOT = PKG.parents[1]                          # project folder
UI_DIST = ROOT / "ui" / "dist"

# ffmpeg is found relative to the engine, so the installer can ship it next to it. Falls back to PATH.
_bundled = ROOT / "tools" / "ffmpeg"
FFMPEG = str(_bundled / "ffmpeg.exe") if (_bundled / "ffmpeg.exe").exists() else (shutil.which("ffmpeg") or "ffmpeg")
FFPROBE = str(_bundled / "ffprobe.exe") if (_bundled / "ffprobe.exe").exists() else (shutil.which("ffprobe") or "ffprobe")

VERSION = "0.3.0"  # stage 3
