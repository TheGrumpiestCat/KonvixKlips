@echo off
rem Starts KonvixKlips and opens it in your browser. Close this window to quit.
cd /d "%~dp0"
title KonvixKlips

if not exist engine\.venv\Scripts\python.exe (
  echo First start: installing the Python libraries. This takes a few minutes...
  python -m venv engine\.venv || goto :nopython
  engine\.venv\Scripts\python -m pip install -r engine\requirements.txt || goto :failed
)
if not exist ui\dist\index.html (
  echo Building the screens...
  pushd ui
  call npm install || goto :failed
  call npm run build || goto :failed
  popd
)
if not exist tools\ffmpeg\ffmpeg.exe echo WARNING: ffmpeg is missing from tools\ffmpeg. See README.md, "Install".

cd engine
.venv\Scripts\python -m konvix
if errorlevel 1 goto :failed
exit /b 0

:nopython
echo Python was not found. Install Python 3.11 or newer from python.org, then run start.bat again.
pause
exit /b 1

:failed
echo Something went wrong. Scroll up for the error, or see README.md, "Troubleshooting".
pause
exit /b 1
