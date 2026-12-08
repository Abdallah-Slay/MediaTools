# Troubleshooting

### “yt-dlp was not found” / “ffmpeg was not found”
Source and local builds need the tools on `PATH`; follow [INSTALL.md](INSTALL.md) and restart
MediaTools. Official release packages bundle them, so reinstall the package from the official
Releases page if a bundled tool is reported missing.

### Downloads fail with `ERROR: …`
1. Update MediaTools to its latest release; it includes the latest `yt-dlp`. For source runs,
   update `yt-dlp` with `python -m pip install -U yt-dlp`.
2. Open the link in a browser — private, age-restricted, members-only or region-locked videos
   can't be downloaded without extra yt-dlp options.
3. The failure summary at the end shows yt-dlp's message for each link; include it when you
   report a bug.

### A video downloads without sound / not in 1080p
Not every video has every quality. MediaTools asks for the best streams up to the chosen height.
Make sure **ffmpeg** is available — release packages bundle it; source runs need it on `PATH`.

### Some buttons are cut off on my laptop
Update to the latest version: the window now fits the usable screen (taskbar excluded) at any
display scale and every tab scrolls. If you still see a problem, please open an issue with your
screen resolution and scale (Windows: *Settings → System → Display*).

### Touchpad scrolling doesn't work
Move the pointer over the page content (not over a box that has its own scrollbar, such as the
file list) and scroll with two fingers. If it still doesn't move, open an issue with your OS and
touchpad model.

### Arabic file names look wrong
MediaTools keeps Unicode names intact. If a *player* shows boxes or reversed text, that is a font /
player issue. File names are only stripped of characters Windows forbids (`< > : " / \ | ? *`).

### Windows SmartScreen or antivirus warns about MediaTools.exe
The executable is built with PyInstaller and is not code-signed, which often triggers false
positives. Verify the checksum ([SECURITY.md](../SECURITY.md#verifying-a-download)) or run from
source.

### macOS blocks MediaTools.app
Release apps are not signed or notarized by Apple. Only open a release you trust, and allow it
through macOS Privacy & Security settings if Gatekeeper blocks it.

### `ModuleNotFoundError: No module named '_tkinter'` (Linux)
Install the tkinter package for your distribution — see [INSTALL.md](INSTALL.md#linux).

### Still stuck?
Open an issue with: OS + display scale, Python version if running from source, MediaTools
version (shown in the title bar), `yt-dlp --version` if available, and the exact error text.
