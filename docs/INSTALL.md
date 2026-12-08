# Installation

The prebuilt release packages contain the app and its `yt-dlp`, `ffmpeg`, and `ffprobe`
helpers. They do not require a separate Python installation. Source runs still need Python,
the Python requirements, and FFmpeg tools on `PATH`.

Download installers only from the official [GitHub Releases](https://github.com/Abdallah-Slay/MediaTools/releases)
page. Release assets include SHA-256 checksums; see [SECURITY.md](../SECURITY.md#verifying-a-download).

## Windows

1. Download `MediaTools-windows-x86_64.exe`.
2. Open it. Windows may show SmartScreen because public releases are not signed with a
   trusted commercial code-signing certificate.

The release is self-contained; you do not need Python, `yt-dlp`, or FFmpeg installed.

## Linux

The published Linux packages target x86_64 and ARM64 and include the runtime tools.

### Debian, Ubuntu, and compatible distributions

Install the `.deb` package:

```bash
sudo apt install ./MediaTools-linux-x86_64.deb
```

For ARM64, use `MediaTools-linux-arm64.deb` instead. The ARM64 build targets Ubuntu 24.04
or compatible distributions; x86_64 packages target Ubuntu 22.04 or compatible systems.

MediaTools appears in the desktop applications menu and can be removed with the system
package manager.

### Portable AppImage

```bash
chmod +x MediaTools-linux-x86_64.AppImage
./MediaTools-linux-x86_64.AppImage
```

Use `MediaTools-linux-arm64.AppImage` on ARM64.

The AppImage is portable and includes desktop metadata. Whether it is automatically added
to the applications menu depends on the desktop environment; use the `.deb` package for
reliable menu installation.

## macOS

Choose the `.dmg` matching your Mac:

- `MediaTools-macos-x86_64.dmg` for Intel
- `MediaTools-macos-arm64.dmg` for Apple Silicon

Open the disk image and drag `MediaTools.app` to **Applications**. The app includes the
runtime tools. It is not signed or notarized by Apple, so Gatekeeper may show a warning.
This is expected for the current release because the project has no Apple Developer
signing/notarization account.

## Run from source

Install Python 3.10 or later, then install the project requirements:

```bash
python -m pip install -r requirements.txt
python media_tools.py
```

Install `ffmpeg` (including `ffprobe`) using your operating system's package manager and
ensure both commands are on `PATH`. `yt-dlp` is included in `requirements.txt`. Linux source
runs also need the distribution's Tkinter package, commonly `python3-tk`.

## License notices

Release applications and installers include `THIRD_PARTY_NOTICES.txt`. The bundled FFmpeg
builds disable GPL and nonfree components; the release workflow verifies upstream SHA-256
digests for downloaded helper binaries. The notices identify the upstream projects, license
texts, source links, and FFmpeg build configuration.
