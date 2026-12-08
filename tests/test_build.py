import sys

import build


def test_media_tools_check_runs_version_for_both_tools(monkeypatch, tmp_path):
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)

        class Result:
            returncode = 0
            stdout = "version info\n"
            stderr = ""

        return Result()

    monkeypatch.setattr(build, "ROOT", tmp_path)
    monkeypatch.setattr(build.shutil, "which", lambda name: f"/bin/{name}")
    monkeypatch.setattr(build.subprocess, "run", fake_run)

    assert build._media_tools_available()
    assert calls == [["/bin/ffmpeg", "-version"], ["/bin/ffprobe", "-version"]]


def test_media_tools_check_fails_if_ffprobe_is_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(build, "ROOT", tmp_path)
    monkeypatch.setattr(build.shutil, "which", lambda name: "/bin/ffmpeg" if name == "ffmpeg" else None)

    assert not build._media_tools_available()


def test_ffmpeg_install_command_uses_winget_on_windows(monkeypatch):
    monkeypatch.setattr(build.shutil, "which", lambda name: r"C:\Windows\winget.exe" if name == "winget" else None)

    commands = build._ffmpeg_install_commands("Windows")

    assert commands == [[
        r"C:\Windows\winget.exe", "install", "--id", "Gyan.FFmpeg", "--exact",
        "--accept-package-agreements", "--accept-source-agreements",
    ]]


def test_ffmpeg_install_command_uses_homebrew_on_macos(monkeypatch):
    monkeypatch.setattr(build.shutil, "which", lambda name: "/opt/homebrew/bin/brew" if name == "brew" else None)

    assert build._ffmpeg_install_commands("Darwin") == [["/opt/homebrew/bin/brew", "install", "ffmpeg"]]


def test_linux_root_install_does_not_use_sudo(monkeypatch):
    monkeypatch.setattr(build.shutil, "which", lambda name: "/usr/bin/apt-get" if name == "apt-get" else None)
    monkeypatch.setattr(build.os, "geteuid", lambda: 0, raising=False)

    assert build._ffmpeg_install_commands("Linux") == [
        ["apt-get", "update"],
        ["apt-get", "install", "-y", "ffmpeg"],
    ]


def test_build_runs_pyinstaller_without_lint_or_tests(monkeypatch):
    calls = []
    monkeypatch.setattr(build.platform, "system", lambda: "Linux")
    monkeypatch.setattr(build, "_run", lambda command, **kwargs: calls.append(command) or 0)

    build._build()

    assert calls == [[sys.executable, "-m", "PyInstaller", "MediaTools.spec", "--clean"]]


def test_build_dependencies_exclude_development_tools(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(build.sys, "version_info", (3, 12))
    monkeypatch.setattr(build.sys, "prefix", sys.prefix)
    monkeypatch.setattr(build.sys, "base_prefix", sys.base_prefix)
    monkeypatch.setattr(build.sysconfig, "get_path", lambda _name: str(tmp_path))
    monkeypatch.setattr(build, "_run", lambda command, **kwargs: calls.append(command) or 0)

    build._install_python_dependencies()

    install_command = calls[-1]
    assert install_command[-3:] == ["-r", "requirements.txt", "pyinstaller"]
    assert "pytest" not in install_command
    assert "ruff" not in install_command
