# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the
project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.0.0] - 2026-12-07

First public release.

### Added
- **Unified YouTube tab**: video (MP4, 144p–1080p) *and* audio (M4A / MP3) in one place.
- **Multi-link downloads** in the YouTube and YouTube Music tabs: paste any number of links
  (one per line); they are downloaded one after another with overall progress. A failing link
  never stops the others, and a summary lists what failed and why.
- Automatic detection of single videos/tracks vs. playlists/albums for every pasted link.
- Startup check that warns when `yt-dlp`, `ffmpeg` or `ffprobe` are missing.
- Test suite (`pytest`), linting (`ruff`) and GitHub Actions CI.

### Changed
- **Responsive layout**: the window is sized from the usable screen area (taskbar excluded)
  and the display scale, so buttons are never hidden on 125 % / 150 % screens.
  Every tab scrolls, and the progress bar + action button stay pinned at the bottom.
- Tabs are now a side menu, so they never overflow in a narrow window.
- Smooth, pixel-accurate scrolling that works with **laptop touchpads** and mouse wheels.
- Option rows (qualities, formats, small buttons) wrap onto new lines in narrow windows.

### Security
- External programs are now started **without a shell** (argument lists), and links are
  validated and passed after `--`, so a pasted link can no longer inject commands.
