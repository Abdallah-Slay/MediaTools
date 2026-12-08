<div align="center">

# 🎬 MediaTools

**A friendly all-in-one desktop toolbox for downloading and converting audio & video.**
YouTube videos · playlists · YouTube Music · audio conversion · ringtones · bulk renaming — in one app.

[![CI](https://github.com/Abdallah-Slay/MediaTools/actions/workflows/ci.yml/badge.svg)](https://github.com/Abdallah-Slay/MediaTools/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB)
![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey)

**English** · [العربية](README.ar.md)

</div>

![MediaTools — YouTube tab](docs/images/youtube-tab.png)

## ✨ Features

| Tab | What it does |
|-----|--------------|
| 🎬 **YouTube** | Video (MP4, 144p → 1080p) **or** audio (M4A / MP3). Paste **many links** — they download one after another. Playlist links are detected automatically. |
| 📋 **Playlist** | Download a whole playlist as video or audio into its own folder; retries items that failed. |
| 🎧 **YT Music** | Many links (tracks, playlists, albums) → MP3 / M4A / FLAC / Opus with cover art and metadata. |
| 🖼 **Thumbnail** | Save a video's thumbnail as a JPG. |
| ✏ **Add Prefix** / ✂ **Remove Prefix** | Bulk add or remove text at the start of file names. |
| 🔄 **Audio Conv.** | Convert many audio/video files at once to MP3, M4A, FLAC, WAV, OGG, Opus, AAC, ALAC, WMA or AIFF at the best quality each format allows. |
| 🎞→🎵 **Extract** | Pull the audio out of a video (MP3 / WAV / M4A). |
| 📳 **M4R Ringtone** | Make an iPhone ringtone (≤ 40 s) from any audio file. |
| 🔢 **Rename Files** | Number files `1, 2, 3 …` (optionally zero-padded) in alphabetical order. |

Also:
- 🌍 **Arabic-safe** — Arabic titles and file names are preserved everywhere.
- 📐 **Responsive** — fits any screen and display scale (100 % – 200 %); every tab scrolls, and the
  progress bar and action button always stay visible. Works with mouse wheels **and touchpads**.
- 🔒 **Private & local** — no accounts, no telemetry; the app has no network code of its own.

## 🚀 Build and run

MediaTools is provided as source code; build it on the operating system where you plan to use it.
Install Python 3.10 or later, then download the project:

```bash
git clone https://github.com/Abdallah-Slay/MediaTools.git
cd MediaTools
```

Build the app:

- **Windows:** run `build.bat`
- **Linux / macOS:** run `python3 build.py`

The build script installs or updates the app and PyInstaller dependencies and checks for
`ffmpeg` and `ffprobe`, attempting to install them through the system package manager when
needed. See **[build instructions](docs/BUILD.md)** for details and output locations.

Every launch shows a bilingual usage notice; click **حسنًا** to continue.

To run directly from source instead:

```bash
python -m pip install -r requirements.txt
python media_tools.py
```

Source runs need **ffmpeg** and **ffprobe** on `PATH`; full setup steps, including Linux `tkinter`,
are in **[docs/INSTALL.md](docs/INSTALL.md)**.

## 📚 Documentation
- [Installation](docs/INSTALL.md)
- [User guide](docs/USAGE.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Building the app](docs/BUILD.md)
- [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

## ⚖️ Responsible use
MediaTools is a front-end for [yt-dlp](https://github.com/yt-dlp/yt-dlp) and
[FFmpeg](https://ffmpeg.org). Only download or convert content that you own, that is in the public
domain / under a licence that allows it, or that you otherwise have the right to copy, and respect
the terms of service of the websites you use and the laws of your country. The authors are not
responsible for how this software is used. MediaTools is an independent project and is **not
affiliated with or endorsed by YouTube or Google**.

## 🤝 Contributing
Pull requests are welcome — please read [CONTRIBUTING.md](CONTRIBUTING.md) first.

## 🙏 Built with
[CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) ·
[CTkMessagebox](https://github.com/Akascape/CTkMessagebox) ·
[yt-dlp](https://github.com/yt-dlp/yt-dlp) · [FFmpeg](https://ffmpeg.org) · [Pillow](https://python-pillow.org)

## 📄 License
[MIT](LICENSE) © 2026 Abdallah
