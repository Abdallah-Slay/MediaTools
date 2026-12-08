# Install and run

MediaTools is distributed as source code. There are no prebuilt installers; build the app on
the operating system where you plan to use it. PyInstaller does not cross-compile.

## Build the app

Install Python 3.10 or later, then download the project from GitHub using **Code → Download ZIP**
or `git clone`.

On Windows, open the project folder and run:

```powershell
.\build.bat
```

On Linux or macOS, run:

```bash
python3 build.py
```

The build script installs or updates the Python build requirements, runs lint and tests, and
builds the app for the current system. It checks for `ffmpeg` and `ffprobe` and attempts to
install them using the system package manager if they are missing. This may require administrator
permission. If automatic installation is unavailable, install FFmpeg manually and make sure
both commands are on `PATH`.

The app is created in the `dist` folder:

- Windows: `dist\MediaTools.exe`
- Linux: `dist/MediaTools`
- macOS: `dist/MediaTools.app`

## Run directly from source

Install Python 3.10 or later and the project requirements:

```bash
python -m pip install -r requirements.txt
python media_tools.py
```

Source runs require `ffmpeg` and `ffprobe` on `PATH`. `yt-dlp` is included in
`requirements.txt`. Linux source runs also need the distribution's Tkinter package, commonly
`python3-tk`.
