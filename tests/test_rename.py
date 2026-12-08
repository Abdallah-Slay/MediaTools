import os

import pytest


def make(folder, names):
    for n in names:
        (folder / n).write_text(n)


def listing(folder):
    return sorted(p.name for p in folder.iterdir())


def test_add_prefix_skips_existing_targets(mt, tmp_path):
    make(tmp_path, ["a.mp3", "x_a.mp3"])
    renamed, skipped = mt.add_prefix(str(tmp_path), "x_")
    # a.mp3 is handled first: its new name "x_a.mp3" is taken, so it is skipped;
    # then x_a.mp3 itself gets the prefix.  Nothing is overwritten.
    assert (renamed, skipped) == (1, 1)
    assert listing(tmp_path) == ["a.mp3", "x_x_a.mp3"]
    assert (tmp_path / "a.mp3").read_text() == "a.mp3"
    assert (tmp_path / "x_x_a.mp3").read_text() == "x_a.mp3"


def test_add_prefix_arabic(mt, tmp_path):
    make(tmp_path, ["1.mp4"])
    mt.add_prefix(str(tmp_path), "حلقة_")
    assert listing(tmp_path) == ["حلقة_1.mp4"]


def test_remove_prefix(mt, tmp_path):
    make(tmp_path, ["ep_1.mp4", "ep_2.mp4", "other.txt", "ep_"])
    renamed, skipped = mt.remove_prefix(str(tmp_path), "ep_")
    assert (renamed, skipped) == (2, 1)                     # "ep_" alone would become an empty name
    assert listing(tmp_path) == ["1.mp4", "2.mp4", "ep_", "other.txt"]


def test_remove_prefix_never_overwrites(mt, tmp_path):
    make(tmp_path, ["ep_1.mp4", "1.mp4"])
    renamed, skipped = mt.remove_prefix(str(tmp_path), "ep_")
    assert (renamed, skipped) == (0, 1)
    assert (tmp_path / "1.mp4").read_text() == "1.mp4"


def test_number_files_alphabetical_and_keeps_extension(mt, tmp_path):
    make(tmp_path, ["b.mp3", "a.txt", "c.jpg"])
    assert mt.number_files(str(tmp_path)) == 3
    assert listing(tmp_path) == ["1.txt", "2.mp3", "3.jpg"]
    assert (tmp_path / "1.txt").read_text() == "a.txt"      # a.txt sorts first


def test_number_files_zero_pad(mt, tmp_path):
    make(tmp_path, [f"f{i}.txt" for i in range(1, 11)])
    mt.number_files(str(tmp_path), zero_pad=True)
    assert listing(tmp_path)[0] == "01.txt" and "10.txt" in listing(tmp_path)


def test_number_files_chain_never_loses_data(mt, tmp_path):
    # "0001.mp3" -> "1.mp3" while a file called "1.mp3" already exists:
    # the old one-pass loop overwrote it (Linux/macOS) or crashed (Windows).
    make(tmp_path, ["0001.mp3", "1.mp3", "2.mp3"])
    mt.number_files(str(tmp_path))
    assert listing(tmp_path) == ["1.mp3", "2.mp3", "3.mp3"]
    assert sorted(p.read_text() for p in tmp_path.iterdir()) == ["0001.mp3", "1.mp3", "2.mp3"]


def test_number_files_ignores_subfolders(mt, tmp_path):
    make(tmp_path, ["a.txt"])
    (tmp_path / "sub").mkdir()
    mt.number_files(str(tmp_path))
    assert listing(tmp_path) == ["1.txt", "sub"]


def test_number_files_rolls_back_on_failure(mt, tmp_path, monkeypatch):
    make(tmp_path, ["a.txt", "b.txt", "c.txt"])
    real = os.rename
    calls = {"n": 0}

    def flaky(src, dst):
        calls["n"] += 1
        if calls["n"] == 5:                                   # fail during the 2nd pass
            raise OSError("disk error")
        return real(src, dst)

    monkeypatch.setattr(mt.os, "rename", flaky)
    with pytest.raises(OSError):
        mt.number_files(str(tmp_path))
    monkeypatch.setattr(mt.os, "rename", real)
    assert listing(tmp_path) == ["a.txt", "b.txt", "c.txt"]
    assert (tmp_path / "b.txt").read_text() == "b.txt"
