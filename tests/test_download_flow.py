"""End-to-end test of the multi-link download logic with yt-dlp replaced by a fake."""
import os
import re


class Bar:
    def __init__(self): self.values = []
    def set(self, v): self.values.append(v)


class Lbl:
    def __init__(self): self.texts = []
    def configure(self, **kw):
        if "text" in kw: self.texts.append(kw["text"])


def install_fake_ytdlp(mt, monkeypatch, calls):
    """Fake `yt-dlp`: creates the output file for a download; fails for URLs containing BAD."""
    def fake_title(url):
        return "عنوان " + re.search(r"v=(\w+)", url).group(1)

    def fake_run(cmd, progress_cb=None, status_cb=None):
        calls.append(cmd)
        url = cmd[-1]
        if "BAD" in url:
            if status_cb: status_cb("ERROR: Video unavailable")
            return 1
        template = cmd[cmd.index("-o") + 1]
        ext = "mp4" if "--merge-output-format" in cmd else cmd[cmd.index("--audio-format") + 1]
        out = template.replace("%(ext)s", ext)
        with open(out, "w", encoding="utf-8") as f:
            f.write("data")
        if progress_cb:
            progress_cb(50.0, None); progress_cb(100.0, None)
        return 0

    monkeypatch.setattr(mt, "get_youtube_title", fake_title)
    monkeypatch.setattr(mt, "run_command_with_progress", fake_run)


def test_multi_link_download_continues_after_failure(mt, tmp_path, monkeypatch):
    calls = []
    install_fake_ytdlp(mt, monkeypatch, calls)
    links = ["https://youtu.be/x?v=AAA", "https://youtu.be/x?v=BAD1", "https://youtu.be/x?v=CCC"]
    bar, lbl, item = Bar(), Lbl(), Lbl()

    saved, failed = mt.TabHelper()._run_links(links, str(tmp_path), "video", "best", None, bar, lbl, item)

    assert saved == ["عنوان AAA.mp4", "عنوان CCC.mp4"]
    assert [u for u, _ in failed] == [links[1]]
    assert "Video unavailable" in failed[0][1]
    assert sorted(os.listdir(tmp_path)) == ["عنوان AAA.mp4", "عنوان CCC.mp4"]   # no temp leftovers
    assert max(bar.values) <= 1.0 and bar.values[-1] >= 0.66
    assert any(t.startswith("🔗 3/3") for t in lbl.texts)


def test_audio_mode_and_single_video_flag(mt, tmp_path, monkeypatch):
    calls = []
    install_fake_ytdlp(mt, monkeypatch, calls)
    saved, failed = mt.TabHelper()._run_links(
        ["https://www.youtube.com/watch?v=AAA&list=PLx"], str(tmp_path), "audio", None, "mp3",
        Bar(), Lbl(), Lbl(), extra_flags=" --embed-thumbnail --embed-metadata")
    assert saved == ["عنوان AAA.mp3"] and not failed
    cmd = calls[0]
    assert "--no-playlist" in cmd and "--embed-thumbnail" in cmd and "--extract-audio" in cmd
    assert cmd[-2:] == ["--", "https://www.youtube.com/watch?v=AAA&list=PLx"]


def test_playlist_links_are_routed_to_playlist_downloader(mt, tmp_path, monkeypatch):
    seen = {}

    def fake_playlist(url, folder, mode, fmt, afmt, bar, lbl, item_lbl, extra_flags=""):
        seen.update(url=url, mode=mode, afmt=afmt)
        return 2, 0, str(tmp_path / "My List")

    monkeypatch.setattr(mt, "_download_playlist", fake_playlist)
    saved, failed = mt.TabHelper()._run_links(
        ["https://www.youtube.com/playlist?list=PL1"], str(tmp_path), "audio", None, "m4a",
        Bar(), Lbl(), Lbl())
    assert seen["mode"] == "audio" and seen["afmt"] == "m4a"
    assert saved == ["📋 My List  (2 items)"] and not failed
