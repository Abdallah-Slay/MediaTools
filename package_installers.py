"""Create native Linux and macOS release installers from the PyInstaller build."""
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parent
RELEASE_DIR = ROOT / "release-artifacts"
NOTICES = ROOT / "vendor" / "THIRD_PARTY_NOTICES.txt"


def _run(command, **kwargs):
    subprocess.run(command, check=True, **kwargs)


def _arch_name():
    machine = platform.machine().lower()
    return {
        "amd64": "x86_64",
        "x64": "x86_64",
        "aarch64": "arm64",
    }.get(machine, machine)


def _icon_png(destination):
    from PIL import Image

    with Image.open(ROOT / "icon.ico") as icon:
        icon.convert("RGBA").resize((256, 256), Image.Resampling.LANCZOS).save(destination, "PNG")


def _desktop_entry(command="mediatools"):
    return f"""[Desktop Entry]
Type=Application
Name=MediaTools
Comment=Download and convert audio and video
Exec={command}
Icon=mediatools
Terminal=false
Categories=AudioVideo;Utility;
StartupNotify=true
"""


def _app_version():
    source = (ROOT / "media_tools.py").read_text(encoding="utf-8")
    match = re.search(r'^__version__\s*=\s*["\']([^"\']+)["\']', source, re.MULTILINE)
    if not match:
        raise RuntimeError("Could not read the application version from media_tools.py.")
    return match.group(1)


def _require_notices():
    if not NOTICES.is_file():
        raise RuntimeError("Bundled third-party license notices are missing; run prepare_release_tools.py first.")


def _write_icon_and_desktop(app_dir):
    icon_path = app_dir / "mediatools.png"
    _icon_png(icon_path)
    applications = app_dir / "usr" / "share" / "applications"
    icons = app_dir / "usr" / "share" / "icons" / "hicolor" / "256x256" / "apps"
    applications.mkdir(parents=True, exist_ok=True)
    icons.mkdir(parents=True, exist_ok=True)
    entry = _desktop_entry("AppRun")
    (app_dir / "mediatools.desktop").write_text(entry, encoding="utf-8")
    (applications / "mediatools.desktop").write_text(entry, encoding="utf-8")
    shutil.copy2(icon_path, icons / "mediatools.png")


def _make_deb():
    _require_notices()
    architecture = subprocess.run(
        ["dpkg", "--print-architecture"], check=True, capture_output=True, text=True
    ).stdout.strip()
    with tempfile.TemporaryDirectory(prefix="mediatools-deb-") as temp_dir:
        root = Path(temp_dir) / "package"
        binary_dir = root / "usr" / "bin"
        doc_dir = root / "usr" / "share" / "doc" / "mediatools"
        applications = root / "usr" / "share" / "applications"
        icons = root / "usr" / "share" / "icons" / "hicolor" / "256x256" / "apps"
        for directory in (binary_dir, doc_dir, applications, icons, root / "DEBIAN"):
            directory.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / "dist" / "MediaTools", binary_dir / "mediatools")
        (binary_dir / "mediatools").chmod(0o755)
        shutil.copy2(NOTICES, doc_dir / "THIRD_PARTY_NOTICES.txt")
        shutil.copy2(ROOT / "LICENSE", doc_dir / "copyright")
        _icon_png(icons / "mediatools.png")
        (applications / "mediatools.desktop").write_text(_desktop_entry(), encoding="utf-8")
        control = (
            "Package: mediatools\n"
            "Version: " + _app_version() + "\n"
            "Section: video\n"
            "Priority: optional\n"
            "Architecture: " + architecture + "\n"
            "Depends: libc6 (>= " + ("2.39" if architecture == "arm64" else "2.35") + ")\n"
            "Maintainer: Abdallah Fathy\n"
            "Description: Desktop audio and video downloader and converter\n"
        )
        (root / "DEBIAN" / "control").write_text(control, encoding="utf-8")
        output = RELEASE_DIR / f"MediaTools-linux-{_arch_name()}.deb"
        _run(["dpkg-deb", "--build", "--root-owner-group", str(root), str(output)])
    print(f"Created {output}")


def _github_asset(api_url, asset_name, destination):
    request = urllib.request.Request(
        api_url,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "MediaTools-release-builder"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        release = json.loads(response.read().decode("utf-8"))
    asset = next((item for item in release.get("assets", []) if item.get("name") == asset_name), None)
    if asset is None:
        raise RuntimeError(f"AppImage builder release does not provide {asset_name}.")
    digest = asset.get("digest") or ""
    if not digest.startswith("sha256:"):
        raise RuntimeError(f"The AppImage builder has no published SHA-256 digest: {asset_name}")
    request = urllib.request.Request(
        asset["browser_download_url"],
        headers={"User-Agent": "MediaTools-release-builder"},
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        content = response.read()
    if hashlib.sha256(content).hexdigest().lower() != digest.removeprefix("sha256:").lower():
        raise RuntimeError("AppImage builder SHA-256 verification failed.")
    destination.write_bytes(content)
    destination.chmod(destination.stat().st_mode | 0o111)


def _make_appimage():
    _require_notices()
    appimagetool_asset = {
        "x86_64": "appimagetool-x86_64.AppImage",
        "arm64": "appimagetool-aarch64.AppImage",
    }.get(_arch_name())
    if appimagetool_asset is None:
        raise RuntimeError(f"AppImage packaging is not configured for {_arch_name()}.")
    with tempfile.TemporaryDirectory(prefix="mediatools-appimage-") as temp_dir:
        app_dir = Path(temp_dir) / "MediaTools.AppDir"
        binary_dir = app_dir / "usr" / "bin"
        doc_dir = app_dir / "usr" / "share" / "doc" / "mediatools"
        binary_dir.mkdir(parents=True)
        doc_dir.mkdir(parents=True)
        shutil.copy2(ROOT / "dist" / "MediaTools", binary_dir / "mediatools")
        (binary_dir / "mediatools").chmod(0o755)
        shutil.copy2(NOTICES, doc_dir / "THIRD_PARTY_NOTICES.txt")
        _write_icon_and_desktop(app_dir)
        app_run = app_dir / "AppRun"
        app_run.write_text(
            '#!/bin/sh\n'
            'HERE="$(dirname "$(readlink -f "$0")")"\n'
            'exec "$HERE/usr/bin/mediatools" "$@"\n',
            encoding="utf-8",
        )
        app_run.chmod(0o755)
        builder = Path(temp_dir) / "appimagetool"
        _github_asset(
            "https://api.github.com/repos/AppImage/appimagetool/releases/tags/continuous",
            appimagetool_asset,
            builder,
        )
        output = RELEASE_DIR / f"MediaTools-linux-{_arch_name()}.AppImage"
        env = os.environ.copy()
        env["APPIMAGE_EXTRACT_AND_RUN"] = "1"
        _run([str(builder), "--no-appstream", str(app_dir), str(output)], env=env)
    print(f"Created {output}")


def _make_dmg():
    _require_notices()
    with tempfile.TemporaryDirectory(prefix="mediatools-dmg-") as temp_dir:
        image_root = Path(temp_dir) / "MediaTools"
        image_root.mkdir()
        shutil.copytree(ROOT / "dist" / "MediaTools.app", image_root / "MediaTools.app")
        shutil.copy2(NOTICES, image_root / "THIRD_PARTY_NOTICES.txt")
        os.symlink("/Applications", image_root / "Applications")
        output = RELEASE_DIR / f"MediaTools-macos-{_arch_name()}.dmg"
        _run([
            "hdiutil", "create", "-volname", "MediaTools",
            "-srcfolder", str(image_root), "-ov", "-format", "UDZO", str(output),
        ])
    print(f"Created {output}")


def main():
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)
    system = platform.system()
    if system == "Linux":
        _make_deb()
        _make_appimage()
    elif system == "Darwin":
        _make_dmg()
    else:
        raise RuntimeError(f"Native installer packaging is not configured for {system}.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError, urllib.error.URLError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
