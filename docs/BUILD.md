# Building MediaTools

Build on the operating system and CPU architecture you want to target; PyInstaller does not
cross-compile.

## Local application build

On Windows:

```powershell
build.bat
```

On Linux or macOS:

```bash
python3 build.py
```

The local build script checks for `ffmpeg` and `ffprobe`, installs them through the detected
system package manager if needed, installs/updates the Python build requirements, runs lint
and tests, then builds the current platform's app. This prepares the build computer; a
regular local build uses the installed tools from `PATH`.

Local outputs:

- Windows: `dist\MediaTools.exe`
- Linux: `dist/MediaTools`
- macOS: `dist/MediaTools.app`

## Self-contained release builds

The GitHub Release workflow prepares the latest standalone `yt-dlp`, `ffmpeg`, and `ffprobe`
for each target, verifies upstream SHA-256 digests, bundles them with the application, and
creates these assets:

- Windows x86_64: `MediaTools-windows-x86_64.exe`
- Linux x86_64 and ARM64: `.deb` installer and portable `.AppImage`
- macOS Intel and Apple Silicon: separate `.dmg` files

The Windows and Linux FFmpeg archives are the upstream LGPL variants. On macOS, the workflow
builds FFmpeg from source with GPL and nonfree components disabled. All release packages
include third-party license notices and build/source information. The Linux `.deb` registers
a desktop application entry. The x86_64 Linux package targets Ubuntu 22.04 or compatible
systems; ARM64 targets Ubuntu 24.04 or compatible systems. The macOS `.dmg` contains the
`.app` and an Applications-folder shortcut.

To prepare bundled tools and package installers locally on Linux or macOS, use the same order
as the release workflow:

```bash
python -m pip install --upgrade --upgrade-strategy eager -r requirements-dev.txt
python prepare_release_tools.py
python build.py
python package_installers.py
```

On macOS, the tool-preparation step also requires Homebrew packages `lame`, `opus`,
`libvorbis`, `pkgconf`, and `nasm`. Linux installer packaging requires `dpkg-deb`; creating
the AppImage downloads the verified `appimagetool` release asset.

The requirements files do not pin versions, so pip selects the newest compatible packages.
Shared user-site packages can affect other projects using that Python. The build script
refuses to override OS-managed Python installations; use Python from python.org or pyenv if
your distribution blocks pip installs.

`python build_exe.py` remains an alias for the cross-platform application build.

Release builds are unsigned for Windows and macOS. A local Windows build may use the
MediaTools self-signed certificate if it is installed in the current user's certificate
store; that certificate is not trusted by other users. macOS Gatekeeper may warn because
the app is not Apple-notarized.

## Publishing

1. Update `__version__` in `media_tools.py` and `CHANGELOG.md`.
2. Push a version tag, for example `git tag v1.0.1 && git push origin v1.0.1`.
3. The Release workflow builds each platform and publishes the installers, checksums, and
   build-provenance attestations.

## Icon

`icon.ico` is used on Windows. The release workflow derives a macOS `.icns` icon from it.
To regenerate the Windows placeholder icon, run `python create_icon.py` (requires Pillow).
