"""Prepare the latest standalone runtime tools for a platform release build."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import tarfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent
VENDOR = ROOT / "vendor"
TOOLS = VENDOR / "tools"
GITHUB_HEADERS = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "MediaTools-release-builder",
}
YTDLP_RELEASE_API = "https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest"
FFMPEG_RELEASE_API = "https://api.github.com/repos/FFmpeg-Builds/FFmpeg-Builds/releases/tags/latest"
FFMPEG_SOURCE_REPOSITORY = "https://git.ffmpeg.org/ffmpeg.git"


def _read_url(url):
    request = urllib.request.Request(url, headers=GITHUB_HEADERS)
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def _release(url):
    return json.loads(_read_url(url).decode("utf-8"))


def _asset(release, name):
    for asset in release.get("assets", []):
        if asset.get("name") == name:
            return asset
    raise RuntimeError(f"Release asset was not found: {name}")


def _download_verified(asset, destination):
    digest = asset.get("digest") or ""
    if not digest.startswith("sha256:"):
        raise RuntimeError(f"The publisher did not provide a SHA-256 digest for {asset['name']}.")
    content = _read_url(asset["browser_download_url"])
    actual = hashlib.sha256(content).hexdigest()
    expected = digest.removeprefix("sha256:")
    if actual.lower() != expected.lower():
        raise RuntimeError(f"SHA-256 verification failed for {asset['name']}.")
    destination.write_bytes(content)
    return actual


def _platform_assets(system):
    if system == "Windows":
        return "yt-dlp.exe", "ffmpeg-master-latest-win64-lgpl.zip", ".exe"
    if system == "Linux":
        if platform.machine().lower() in ("aarch64", "arm64"):
            return "yt-dlp_linux_aarch64", "ffmpeg-master-latest-linuxarm64-lgpl.tar.xz", ""
        return "yt-dlp_linux", "ffmpeg-master-latest-linux64-lgpl.tar.xz", ""
    if system == "Darwin":
        return "yt-dlp_macos", None, ""
    raise RuntimeError(f"Release tools are not configured for {system}.")


def _copy_archive_tools(archive_path, names):
    found = set()
    if zipfile.is_zipfile(archive_path):
        with zipfile.ZipFile(archive_path) as archive:
            members = archive.infolist()
            for member in members:
                path = PurePosixPath(member.filename)
                name = path.name
                if name in names and "bin" in path.parts and not member.is_dir():
                    with archive.open(member) as source, (TOOLS / name).open("wb") as target:
                        shutil.copyfileobj(source, target)
                    found.add(name)
    else:
        with tarfile.open(archive_path, mode="r:*") as archive:
            for member in archive.getmembers():
                path = PurePosixPath(member.name)
                name = path.name
                if name in names and "bin" in path.parts and member.isfile():
                    source = archive.extractfile(member)
                    if source is None:
                        continue
                    with source, (TOOLS / name).open("wb") as target:
                        shutil.copyfileobj(source, target)
                    found.add(name)
    missing = set(names) - found
    if missing:
        raise RuntimeError(f"FFmpeg archive is missing expected tools: {', '.join(sorted(missing))}")


def _build_macos_ffmpeg():
    brew = shutil.which("brew")
    if brew is None:
        raise RuntimeError("Homebrew is required on the macOS release runner to build LGPL FFmpeg.")

    prefixes = []
    for package in ("lame", "opus", "libvorbis"):
        result = subprocess.run(
            [brew, "--prefix", package],
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode:
            raise RuntimeError(f"Homebrew dependency is missing: {package}")
        prefixes.append(Path(result.stdout.strip()))

    with tempfile.TemporaryDirectory(prefix="mediatools-ffmpeg-") as temp_dir:
        source_dir = Path(temp_dir) / "ffmpeg"
        subprocess.run(
            ["git", "clone", "--depth", "1", FFMPEG_SOURCE_REPOSITORY, str(source_dir)],
            check=True,
        )
        commit = subprocess.run(
            ["git", "-C", str(source_dir), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

        pkg_config_dirs = [str(prefix / "lib" / "pkgconfig") for prefix in prefixes]
        env = os.environ.copy()
        env["PKG_CONFIG_PATH"] = os.pathsep.join(pkg_config_dirs + [env.get("PKG_CONFIG_PATH", "")])
        env["MACOSX_DEPLOYMENT_TARGET"] = "11.0"
        configure = [
            "./configure",
            "--disable-gpl",
            "--disable-nonfree",
            "--disable-debug",
            "--disable-doc",
            "--disable-ffplay",
            "--disable-autodetect",
            "--enable-static",
            "--disable-shared",
            "--enable-libmp3lame",
            "--enable-libopus",
            "--enable-libvorbis",
            "--pkg-config-flags=--static",
            "--extra-cflags=" + " ".join(f"-I{prefix / 'include'}" for prefix in prefixes),
            "--extra-ldflags=" + " ".join(f"-L{prefix / 'lib'}" for prefix in prefixes),
        ]
        subprocess.run(configure, cwd=source_dir, env=env, check=True)
        jobs = str(os.cpu_count() or 2)
        subprocess.run(["make", "-j", jobs, "ffmpeg", "ffprobe"], cwd=source_dir, env=env, check=True)

        for tool in ("ffmpeg", "ffprobe"):
            shutil.copy2(source_dir / tool, TOOLS / tool)
        license_path = source_dir / "COPYING.LGPLv2.1"
        if not license_path.is_file():
            raise RuntimeError("The FFmpeg source checkout did not contain COPYING.LGPLv2.1.")
        ffmpeg_license = license_path.read_text(encoding="utf-8")

    return commit, ffmpeg_license


def _create_macos_icon():
    from PIL import Image

    iconset = ROOT / "icon.iconset"
    iconset.mkdir(exist_ok=True)
    with Image.open(ROOT / "icon.ico") as source:
        image = source.convert("RGBA")
        for size in (16, 32, 128, 256, 512):
            image.resize((size, size), Image.Resampling.LANCZOS).save(
                iconset / f"icon_{size}x{size}.png"
            )
            if size <= 256:
                image.resize((size * 2, size * 2), Image.Resampling.LANCZOS).save(
                    iconset / f"icon_{size}x{size}@2x.png"
                )
        image.resize((1024, 1024), Image.Resampling.LANCZOS).save(
            iconset / "icon_512x512@2x.png"
        )
    subprocess.run(
        ["iconutil", "-c", "icns", str(iconset), "-o", str(ROOT / "icon.icns")],
        check=True,
    )
    shutil.rmtree(iconset)


def _check_tool(tool, suffix=""):
    executable = TOOLS / (tool + suffix)
    if not executable.is_file():
        raise RuntimeError(f"Required bundled executable was not created: {executable}")
    if os.name != "nt":
        executable.chmod(executable.stat().st_mode | 0o111)
    version_flag = "--version" if tool == "yt-dlp" else "-version"
    result = subprocess.run(
        [str(executable), version_flag],
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if result.returncode:
        raise RuntimeError(f"{tool} did not pass its version check.")
    return (result.stdout or result.stderr).splitlines()[0]


def _license_text(tag):
    base = f"https://raw.githubusercontent.com/yt-dlp/yt-dlp/{tag}"
    license_text = _read_url(f"{base}/LICENSE").decode("utf-8")
    third_party = _read_url(f"{base}/THIRD_PARTY_LICENSES.txt").decode("utf-8")
    return license_text, third_party


def _write_notices(system, versions, digests, yt_dlp_tag, ffmpeg_source, ffmpeg_license):
    yt_license, yt_third_party = _license_text(yt_dlp_tag)
    ffmpeg_source_link = (
        f"https://github.com/FFmpeg/FFmpeg/archive/{ffmpeg_source}.tar.gz"
        if re.fullmatch(r"[0-9a-f]{7,40}", ffmpeg_source)
        else "https://github.com/FFmpeg/FFmpeg"
    )
    notice = f"""MediaTools bundled third-party tools

FFmpeg
------
Version: {versions['ffmpeg']}
License: {versions['ffmpeg_license']}. This build explicitly disables GPL and nonfree components.
License output: {versions['ffmpeg_license_output']}
Source: {ffmpeg_source_link}
Build configuration: {versions['ffmpeg_buildconf']}
Upstream SHA-256 or build method: {digests['ffmpeg']}
The FFmpeg executable is launched as a separate process and is not linked into MediaTools.
The configuration above lists enabled external libraries; see
https://ffmpeg.org/legal.html#external-libraries for their source and license information.

FFmpeg LGPL license text
------------------------
{ffmpeg_license}

yt-dlp
------
Release: {yt_dlp_tag}
License: Unlicense
Source: https://github.com/yt-dlp/yt-dlp/tree/{yt_dlp_tag}
SHA-256 of upstream executable: {digests['yt-dlp']}

yt-dlp license
--------------
{yt_license}

yt-dlp bundled third-party licenses
-----------------------------------
{yt_third_party}
"""
    (VENDOR / "THIRD_PARTY_NOTICES.txt").write_text(notice, encoding="utf-8")


def prepare(system=None):
    system = system or platform.system()
    ytdlp_name, ffmpeg_archive_name, suffix = _platform_assets(system)
    TOOLS.mkdir(parents=True, exist_ok=True)
    VENDOR.mkdir(parents=True, exist_ok=True)
    digests = {}
    versions = {}

    ytdlp_release = _release(YTDLP_RELEASE_API)
    ytdlp_asset = _asset(ytdlp_release, ytdlp_name)
    ytdlp_target = TOOLS / ("yt-dlp" + suffix)
    digests["yt-dlp"] = _download_verified(ytdlp_asset, ytdlp_target)
    if os.name != "nt":
        ytdlp_target.chmod(ytdlp_target.stat().st_mode | 0o111)

    if system == "Darwin":
        ffmpeg_source, ffmpeg_license = _build_macos_ffmpeg()
        digests["ffmpeg"] = "built from source"
        _create_macos_icon()
    else:
        ffmpeg_release = _release(FFMPEG_RELEASE_API)
        ffmpeg_asset = _asset(ffmpeg_release, ffmpeg_archive_name)
        with tempfile.TemporaryDirectory(prefix="mediatools-tools-") as temp_dir:
            archive_path = Path(temp_dir) / ffmpeg_archive_name
            digests["ffmpeg"] = _download_verified(ffmpeg_asset, archive_path)
            _copy_archive_tools(archive_path, ("ffmpeg" + suffix, "ffprobe" + suffix))
        ffmpeg_license = ""

    yt_dlp_tag = ytdlp_release["tag_name"]
    versions["ffmpeg"] = _check_tool("ffmpeg", suffix)
    versions["ffprobe"] = _check_tool("ffprobe", suffix)
    versions["yt-dlp"] = _check_tool("yt-dlp", suffix)
    license_result = subprocess.run(
        [str(TOOLS / ("ffmpeg" + suffix)), "-L"],
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if license_result.returncode or "lesser general public license" not in (
        license_result.stdout + license_result.stderr
    ).lower():
        raise RuntimeError("The bundled FFmpeg binary did not identify itself as LGPL-licensed.")
    versions["ffmpeg_license_output"] = (license_result.stdout + license_result.stderr).strip()
    if system != "Darwin":
        source_match = re.search(r"\bg([0-9a-f]{7,40})\b", versions["ffmpeg"])
        ffmpeg_source = source_match.group(1) if source_match else "latest"
    buildconf = subprocess.run(
        [str(TOOLS / ("ffmpeg" + suffix)), "-buildconf"],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    ).stdout.strip()
    if "--enable-gpl" in buildconf or "--enable-nonfree" in buildconf:
        raise RuntimeError("The selected FFmpeg build has GPL or nonfree components enabled.")
    if "--enable-version3" in buildconf:
        versions["ffmpeg_license"] = "LGPL 3 or later"
        license_file = "COPYING.LGPLv3"
    else:
        versions["ffmpeg_license"] = "LGPL 2.1 or later"
        license_file = "COPYING.LGPLv2.1"
    if system != "Darwin":
        license_url = f"https://raw.githubusercontent.com/FFmpeg/FFmpeg/master/{license_file}"
        ffmpeg_license = _read_url(license_url).decode("utf-8")
    elif not ffmpeg_license:
        raise RuntimeError("The macOS FFmpeg build did not return its LGPL license text.")
    versions["ffmpeg_buildconf"] = buildconf
    _write_notices(system, versions, digests, yt_dlp_tag, ffmpeg_source, ffmpeg_license)
    print(f"Prepared bundled tools for {system}: {versions['yt-dlp']}, {versions['ffmpeg']}")


if __name__ == "__main__":
    try:
        prepare()
    except (OSError, RuntimeError, subprocess.CalledProcessError, urllib.error.URLError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
