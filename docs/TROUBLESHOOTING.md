# Troubleshooting

### “yt-dlp was not found” / “ffmpeg was not found”
Source runs and locally built apps need the tools on `PATH`; follow [INSTALL.md](INSTALL.md),
then restart MediaTools.

### Downloads fail with `ERROR: …`
1. Update the source code and rebuild the app. For source runs, update `yt-dlp` with
   `python -m pip install -U yt-dlp`.
2. Open the link in a browser — private, age-restricted, members-only or region-locked videos
   can't be downloaded without extra yt-dlp options.
3. The failure summary at the end shows yt-dlp's message for each link; include it when you
   report a bug.

### A video downloads without sound / not in 1080p
Not every video has every quality. MediaTools asks for the best streams up to the chosen height.
Make sure **ffmpeg** is available on `PATH`.

### Some buttons are cut off on my laptop
Update the source code and rebuild: the window fits the usable screen (taskbar excluded) at any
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
Locally built executables are not signed with a publicly trusted certificate, which can trigger
warnings. Build from the project source and only run software you trust.

### macOS blocks MediaTools.app
Locally built apps are not signed or notarized by Apple. Build from the project source and only
open apps you trust; review macOS Privacy & Security settings if Gatekeeper blocks the app.

### `ModuleNotFoundError: No module named '_tkinter'` (Linux)
Install the tkinter package for your distribution — see [INSTALL.md](INSTALL.md).

### Still stuck?
Open an issue with: OS + display scale, Python version if running from source, MediaTools
version (shown in the title bar), `yt-dlp --version` if available, and the exact error text.
