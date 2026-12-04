"""Entry point of the installed app (built with PyInstaller; see build.bat)."""
import sys

if sys.argv[1:2] == ["--yt-dlp"]:  # the installed app runs its built-in downloader as "KonvixKlips.exe --yt-dlp ..."
    import yt_dlp

    sys.exit(yt_dlp.main(sys.argv[2:]))

import konvix.__main__  # noqa: E402,F401  (importing it starts the app; this form lets PyInstaller find it)
