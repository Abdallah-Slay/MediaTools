
import pytest


def test_runner_refuses_shell_strings(mt):
    with pytest.raises(TypeError):
        mt.run_command_with_progress("yt-dlp --version")


def test_runner_reports_missing_tool(mt):
    with pytest.raises(RuntimeError, match="was not found"):
        mt.run_command_with_progress(["definitely-not-a-real-tool-xyz", "--version"])


def test_missing_tools_uses_path(mt, monkeypatch, tmp_path):
    monkeypatch.setattr(mt.sys, "_MEIPASS", str(tmp_path), raising=False)
    monkeypatch.setattr(mt.shutil, "which", lambda name: None)
    assert mt.missing_tools() == ["yt-dlp", "ffmpeg", "ffprobe"]
    monkeypatch.setattr(mt.shutil, "which", lambda name: "/usr/bin/" + name)
    assert mt.missing_tools() == []


def test_bundled_tools_take_precedence_over_path(mt, monkeypatch, tmp_path):
    tool_dir = tmp_path / "tools"
    tool_dir.mkdir()
    executable = "ffmpeg.exe" if mt.os.name == "nt" else "ffmpeg"
    bundled = tool_dir / executable
    bundled.touch()
    monkeypatch.setattr(mt.sys, "_MEIPASS", str(tmp_path), raising=False)
    monkeypatch.setattr(mt.shutil, "which", lambda name: "/usr/bin/" + name)

    assert mt._tool_path("ffmpeg") == str(bundled)
    assert mt._tool_command("ffmpeg") == str(bundled)


def test_window_icon_uses_bundled_ico_on_windows(mt, monkeypatch, tmp_path):
    icon_path = tmp_path / "icon.ico"
    icon_path.touch()
    calls = []

    class Root:
        def iconbitmap(self, path):
            calls.append(path)

    monkeypatch.setattr(mt.sys, "platform", "win32")
    monkeypatch.setattr(mt.sys, "_MEIPASS", str(tmp_path), raising=False)

    mt._set_window_icon(Root())

    assert calls == [str(icon_path)]


def test_tool_missing_message_has_install_hint(mt):
    assert "pip install -U yt-dlp" in mt.tool_missing_message("yt-dlp")
    assert "ffmpeg" in mt.tool_missing_message("ffprobe")


def test_title_lookup_passes_url_after_double_dash(mt, monkeypatch):
    seen = {}

    class R:
        stdout = "Title ؟\n".encode()

    def fake_run(cmd, **kw):
        seen["cmd"], seen["shell"] = cmd, kw.get("shell", False)
        return R()

    monkeypatch.setattr(mt.subprocess, "run", fake_run)
    evil = "https://x.test/watch?v=1&list=2"
    assert mt.get_youtube_title(evil) == "Title ؟"
    assert isinstance(seen["cmd"], list) and seen["shell"] is False
    assert seen["cmd"][-2:] == ["--", evil]
    assert "--no-playlist" in seen["cmd"]


def test_flags_helper(mt):
    assert mt._flags("") == [] and mt._flags(None) == []
    assert mt._flags(" --embed-thumbnail --embed-metadata") == ["--embed-thumbnail", "--embed-metadata"]
    assert mt._flags(["--a"]) == ["--a"]


def test_no_shell_true_anywhere_in_source():
    import pathlib
    src = pathlib.Path(__file__).resolve().parent.parent / "media_tools.py"
    assert "shell=True" not in src.read_text(encoding="utf-8")
