import zipfile

import pytest

import package_installers
import prepare_release_tools as release_tools


@pytest.mark.parametrize(
    ("system", "machine", "expected"),
    [
        ("Windows", "AMD64", ("yt-dlp.exe", "ffmpeg-master-latest-win64-lgpl.zip", ".exe")),
        ("Linux", "x86_64", ("yt-dlp_linux", "ffmpeg-master-latest-linux64-lgpl.tar.xz", "")),
        ("Linux", "aarch64", ("yt-dlp_linux_aarch64", "ffmpeg-master-latest-linuxarm64-lgpl.tar.xz", "")),
        ("Darwin", "arm64", ("yt-dlp_macos", None, "")),
    ],
)
def test_release_assets_match_platform_and_architecture(monkeypatch, system, machine, expected):
    monkeypatch.setattr(release_tools.platform, "machine", lambda: machine)

    assert release_tools._platform_assets(system) == expected


def test_verified_download_rejects_digest_mismatch(monkeypatch, tmp_path):
    content = b"trusted asset"
    monkeypatch.setattr(release_tools, "_read_url", lambda url: content)
    target = tmp_path / "asset"
    asset = {
        "name": "asset",
        "browser_download_url": "https://example.invalid/asset",
        "digest": "sha256:" + ("0" * 64),
    }

    with pytest.raises(RuntimeError, match="SHA-256 verification failed"):
        release_tools._download_verified(asset, target)


@pytest.mark.parametrize(("tool", "flag"), [("yt-dlp", "--version"), ("ffmpeg", "-version")])
def test_version_check_uses_each_tools_version_flag(monkeypatch, tmp_path, tool, flag):
    executable = tmp_path / tool
    executable.touch()
    monkeypatch.setattr(release_tools, "TOOLS", tmp_path)
    calls = []

    class Result:
        returncode = 0
        stdout = "version\n"
        stderr = ""

    monkeypatch.setattr(
        release_tools.subprocess,
        "run",
        lambda command, **kwargs: calls.append(command) or Result(),
    )

    assert release_tools._check_tool(tool) == "version"
    assert calls == [[str(executable), flag]]


def test_extracts_only_expected_bin_tools_from_archive(monkeypatch, tmp_path):
    tool_dir = tmp_path / "tools"
    tool_dir.mkdir()
    monkeypatch.setattr(release_tools, "TOOLS", tool_dir)
    archive_path = tmp_path / "ffmpeg.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("release/bin/ffmpeg", b"ffmpeg")
        archive.writestr("release/bin/ffprobe", b"ffprobe")
        archive.writestr("release/docs/ffmpeg", b"not an executable")

    release_tools._copy_archive_tools(archive_path, ("ffmpeg", "ffprobe"))

    assert (tool_dir / "ffmpeg").read_bytes() == b"ffmpeg"
    assert (tool_dir / "ffprobe").read_bytes() == b"ffprobe"


def test_appimage_desktop_entry_launches_its_app_run():
    assert "Exec=AppRun" in package_installers._desktop_entry("AppRun")
