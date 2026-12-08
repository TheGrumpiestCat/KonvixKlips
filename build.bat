@echo off
rem Builds the Windows installer: installer\Output\KonvixKlips-Setup-<version>.exe
rem Needs what start.bat needs (Python, Node.js, tools\ffmpeg) plus Inno Setup 6 from jrsoftware.org.
rem The version number comes from engine\konvix\paths.py (VERSION).
cd /d "%~dp0"
title Building KonvixKlips

set ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe
if not exist "%ISCC%" set ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe
if not exist "%ISCC%" (
  echo Inno Setup 6 is missing. Install it from https://jrsoftware.org/isdl.php and run build.bat again.
  goto :failed
)
if not exist tools\ffmpeg\ffmpeg.exe (
  echo ffmpeg is missing from tools\ffmpeg. See README.md, "Install".
  goto :failed
)
if not exist engine\.venv\Scripts\python.exe python -m venv engine\.venv || goto :failed

echo [1/4] Python libraries...
engine\.venv\Scripts\python -m pip install -q -r engine\requirements.txt -r engine\requirements-build.txt || goto :failed

echo [2/4] Screens...
pushd ui
call npm install --silent || goto :failed
call npm run build || goto :failed
popd

echo [3/4] Engine (takes a few minutes)...
pushd engine
for /f %%v in ('.venv\Scripts\python -c "from konvix.paths import VERSION; print(VERSION)"') do set VERSION=%%v
rem konvix has no __init__.py, so its data files are listed one by one.
.venv\Scripts\pyinstaller --noconfirm --clean --log-level ERROR --name KonvixKlips ^
  --distpath dist --workpath build --specpath build --paths . ^
  --add-data "%CD%\konvix\scoring.json;konvix" --add-data "%CD%\konvix\keywords.json;konvix" ^
  --add-data "%CD%\konvix\presets;konvix\presets" ^
  --collect-all rapidocr --collect-all faster_whisper --collect-all ctranslate2 ^
  --collect-submodules uvicorn --collect-submodules yt_dlp --hidden-import pystray._win32 --noconsole ^
  --icon "%CD%\..\installer\KonvixKlips.ico" konvixklips.py || goto :failed
popd
rem The engine looks for the screens and ffmpeg next to KonvixKlips.exe.
xcopy /e /i /q /y ui\dist engine\dist\KonvixKlips\ui\dist >nul || goto :failed
xcopy /i /q /y tools\ffmpeg\ffmpeg.exe engine\dist\KonvixKlips\tools\ffmpeg\ >nul || goto :failed
xcopy /i /q /y tools\ffmpeg\ffprobe.exe engine\dist\KonvixKlips\tools\ffmpeg\ >nul || goto :failed
if exist tools\yt-dlp.exe xcopy /i /q /y tools\yt-dlp.exe engine\dist\KonvixKlips\tools\ >nul

echo [4/4] Installer...
"%ISCC%" /Q /DAppVersion=%VERSION% installer\KonvixKlips.iss || goto :failed

echo.
echo Done: installer\Output\KonvixKlips-Setup-%VERSION%.exe
exit /b 0

:failed
echo Build failed. Scroll up for the error.
exit /b 1
