"""Install build/runtime tools and build MediaTools for the current operating system."""
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import sysconfig

ROOT = Path(__file__).resolve().parent


def _run(command, *, cwd=ROOT):
    print("$ " + " ".join(str(part) for part in command), flush=True)
    try:
        return subprocess.run(command, cwd=cwd, check=False).returncode
    except OSError as exc:
        raise RuntimeError(f"Could not run {command[0]}: {exc}") from exc


def _media_tools_available():
    for tool in ("ffmpeg", "ffprobe"):
        executable = tool + ".exe" if os.name == "nt" else tool
        bundled = ROOT / "vendor" / "tools" / executable
        path = str(bundled) if bundled.is_file() else shutil.which(tool)
        if path is None:
            return False
        print(f"$ {tool} -version", flush=True)
        try:
            result = subprocess.run(
                [path, "-version"],
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
        except (OSError, subprocess.TimeoutExpired):
            return False
        if result.returncode != 0:
            return False
        version_lines = (result.stdout or result.stderr).splitlines()
        if version_lines:
            print(version_lines[0])
    return True


def _linux_package_commands():
    if shutil.which("apt-get"):
        return [["sudo", "apt-get", "update"], ["sudo", "apt-get", "install", "-y", "ffmpeg"]]
    if shutil.which("dnf"):
        return [["sudo", "dnf", "install", "-y", "ffmpeg-free"]]
    if shutil.which("pacman"):
        return [["sudo", "pacman", "-S", "--needed", "--noconfirm", "ffmpeg"]]
    if shutil.which("zypper"):
        return [["sudo", "zypper", "--non-interactive", "install", "ffmpeg"]]
    raise RuntimeError(
        "No supported Linux package manager was found. Install ffmpeg (including ffprobe), "
        "put both commands on PATH, and run the build again."
    )


def _ffmpeg_install_commands(system):
    if system == "Windows":
        winget = shutil.which("winget")
        if winget is None:
            raise RuntimeError(
                "ffmpeg/ffprobe are missing and winget is unavailable. Install FFmpeg from "
                "https://ffmpeg.org/download.html, add its bin folder to PATH, and run the build again."
            )
        return [[
            winget, "install", "--id", "Gyan.FFmpeg", "--exact",
            "--accept-package-agreements", "--accept-source-agreements",
        ]]
    if system == "Darwin":
        brew = shutil.which("brew")
        if brew is not None:
            return [[brew, "install", "ffmpeg"]]
        port = shutil.which("port")
        if port is not None:
            return [[port, "install", "ffmpeg"]]
        raise RuntimeError(
            "ffmpeg/ffprobe are missing and neither Homebrew nor MacPorts is installed. "
            "Install one of them, then rerun the build."
        )
    if system == "Linux":
        commands = _linux_package_commands()
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            return [command[1:] if command[0] == "sudo" else command for command in commands]
        if shutil.which("sudo") is None:
            raise RuntimeError(
                "ffmpeg/ffprobe are missing. Install ffmpeg with your distribution's package "
                "manager using administrator permissions, then rerun the build."
            )
        return commands
    raise RuntimeError(f"Automatic FFmpeg installation is not supported on {system}.")


def _refresh_winget_ffmpeg_path():
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        return
    package_root = Path(local_app_data) / "Microsoft" / "WinGet" / "Packages"
    for binary_dir in package_root.glob("Gyan.FFmpeg_*/ffmpeg-*/bin"):
        if (binary_dir / "ffmpeg.exe").is_file() and (binary_dir / "ffprobe.exe").is_file():
            os.environ["PATH"] = str(binary_dir) + os.pathsep + os.environ.get("PATH", "")
            return


def _ensure_ffmpeg():
    if _media_tools_available():
        print("ffmpeg and ffprobe are available.")
        return

    system = platform.system()
    print(f"ffmpeg or ffprobe was not found. Attempting installation for {system}.")
    for command in _ffmpeg_install_commands(system):
        if _run(command) != 0:
            raise RuntimeError(
                "FFmpeg installation failed. Install ffmpeg and ffprobe manually, make sure "
                "they are on PATH, and rerun the build."
            )

    if system == "Windows":
        _refresh_winget_ffmpeg_path()
    if not _media_tools_available():
        raise RuntimeError(
            "The package manager finished, but ffmpeg/ffprobe are still not available on PATH. "
            "Open a new terminal (Windows may need a sign-out) and rerun the build."
        )


def _install_python_dependencies():
    if sys.version_info < (3, 10):
        raise RuntimeError("Python 3.10 or newer is required.")
    if sys.prefix != sys.base_prefix:
        raise RuntimeError(
            "Run this script with the system Python, not from an activated virtual environment."
        )

    marker = Path(sysconfig.get_path("stdlib")) / "EXTERNALLY-MANAGED"
    if marker.is_file():
        raise RuntimeError(
            "This operating system manages its Python installation and blocks global pip "
            "installs. Use a Python installation from python.org or pyenv for building; "
            "the script will not override your OS package manager."
        )

    pip = [sys.executable, "-m", "pip"]
    if _run(pip + ["--version"]) != 0:
        if _run([sys.executable, "-m", "ensurepip", "--upgrade", "--user"]) != 0:
            raise RuntimeError("pip is missing and could not be bootstrapped with ensurepip.")

    if _run(pip + ["install", "--user", "--upgrade", "pip"]) != 0:
        raise RuntimeError("Could not upgrade pip in the current user's Python packages.")
    if _run(pip + [
        "install", "--user", "--upgrade", "--upgrade-strategy", "eager",
        "-r", "requirements-dev.txt",
    ]) != 0:
        raise RuntimeError("Could not install or update the project dependencies.")


def _build():
    if not Path("icon.ico").is_file() and platform.system() == "Windows":
        if _run([sys.executable, "create_icon.py"]) != 0:
            raise RuntimeError("Could not create the Windows application icon.")

    if _run([sys.executable, "-m", "ruff", "check", "."]) != 0:
        raise RuntimeError("Lint checks failed.")
    if _run([sys.executable, "-m", "pytest"]) != 0:
        raise RuntimeError("Tests failed.")
    if _run([sys.executable, "-m", "PyInstaller", "MediaTools.spec", "--clean"]) != 0:
        raise RuntimeError("PyInstaller failed to build the application.")

    if platform.system() == "Windows":
        output = "dist/MediaTools.exe"
        _sign_with_local_certificate(output)
    elif platform.system() == "Darwin":
        output = "dist/MediaTools.app"
    else:
        output = "dist/MediaTools"
    print(f"\nBuild completed successfully: {output}")


def _sign_with_local_certificate(executable):
    powershell = shutil.which("powershell") or shutil.which("pwsh")
    if powershell is None:
        print("PowerShell is unavailable; leaving the Windows executable unsigned.")
        return

    script = (
        "$cert = Get-ChildItem Cert:\\CurrentUser\\My | "
        "Where-Object { $_.Subject -eq 'CN=Abdallah-Slay MediaTools Code Signing' "
        "-and $_.HasPrivateKey } | Sort-Object NotAfter -Descending | Select-Object -First 1; "
        "if ($null -eq $cert) { exit 3 }; "
        "$sig = Set-AuthenticodeSignature -FilePath $env:MEDIATOOLS_SIGN_PATH "
        "-Certificate $cert -HashAlgorithm SHA256; "
        "if ($null -eq $sig.SignerCertificate) { exit 1 }; "
        "Write-Output ('Signature status: ' + $sig.Status)"
    )
    env = os.environ.copy()
    env["MEDIATOOLS_SIGN_PATH"] = str(Path(executable).resolve())
    result = subprocess.run(
        [powershell, "-NoProfile", "-Command", script],
        env=env,
        cwd=ROOT,
        check=False,
    )
    if result.returncode == 3:
        print("No matching local signing certificate found; leaving the Windows executable unsigned.")
    elif result.returncode != 0:
        raise RuntimeError("Could not sign the Windows executable with the local certificate.")


def main():
    os.chdir(ROOT)
    try:
        _ensure_ffmpeg()
        _install_python_dependencies()
        _build()
    except RuntimeError as exc:
        print(f"\nERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
