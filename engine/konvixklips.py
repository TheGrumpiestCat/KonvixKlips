"""Entry point of the installed app (built with PyInstaller; see build.bat)."""
import os
import sys

if sys.argv[1:2] == ["--yt-dlp"]:  # the installed app runs its built-in downloader as "KonvixKlips.exe --yt-dlp ..."
    import yt_dlp

    sys.exit(yt_dlp.main(sys.argv[2:]))

# Built without a console window, so there's nowhere for printed text to go.
if sys.stdout is None:
    sys.stdout = sys.stderr = open(os.devnull, "w")

import konvix.__main__  # noqa: E402,F401  (importing it starts the app; this form lets PyInstaller find it)
