"""Windows notifications, using the toast system built into Windows PowerShell (no extra installs).
Clicking the notification opens the given link in the browser."""
import logging
import os
import subprocess
from xml.sax.saxutils import escape, quoteattr

log = logging.getLogger("konvix")

# shortcut: shows under PowerShell's name/icon; the Stage 4 installer can register KonvixKlips' own app ID.
APP_ID = r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"
SCRIPT = (
    "$null = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime];"
    "$null = [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime];"
    "$x = New-Object Windows.Data.Xml.Dom.XmlDocument; $x.LoadXml($env:KK_TOAST);"
    "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($env:KK_APP)"
    ".Show([Windows.UI.Notifications.ToastNotification]::new($x))"
)


def toast(title, body, link):
    xml = (f"<toast activationType=\"protocol\" launch={quoteattr(link)}><visual><binding template=\"ToastGeneric\">"
           f"<text>{escape(title)}</text><text>{escape(body)}</text></binding></visual></toast>")
    try:
        # Text goes in through environment variables, never into the script itself.
        subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", SCRIPT],
                         env={**os.environ, "KK_TOAST": xml, "KK_APP": APP_ID},
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError:
        log.warning("couldn't show a Windows notification")
