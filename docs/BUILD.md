# Build from source

Build on the operating system and CPU architecture you want to use; PyInstaller does not
cross-compile.

## Build the app

On Windows, run:

```powershell
.\build.bat
```

On Linux or macOS, run:

```bash
python3 build.py
```

The build script checks for `ffmpeg` and `ffprobe`, installs them through the detected system
package manager if needed, installs or updates the runtime and PyInstaller requirements, then
builds the app for the current platform. The local build uses the installed tools from `PATH`.

Build outputs:

- Windows: `dist\MediaTools.exe`
- Linux: `dist/MediaTools`
- macOS: `dist/MediaTools.app`

On Windows, `icon.ico` is used for the application window and executable icon and is bundled
with the app.

The requirements files do not pin versions, so pip selects the newest compatible packages.
Packages installed into a shared Python environment may affect other projects using that
environment. The build script refuses to modify OS-managed Python installations; if your
distribution blocks pip installs, use Python from python.org or pyenv.

`python build_exe.py` is also available as an alias for `python build.py`.
