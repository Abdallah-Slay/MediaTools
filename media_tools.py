import os
import json
import shutil
import subprocess
import threading
import time
import re
import unicodedata
import sys
import uuid
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import tkinter as tk
import customtkinter as ctk
from tkinter import filedialog
from CTkMessagebox import CTkMessagebox

__version__ = "1.0.0"

# ── Appearance ───────────────────────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# ── Arabic-safe filename ──────────────────────────────────────────────────────
def sanitize_filename(name: str) -> str:
    """Remove only characters that are truly illegal on Windows/Linux.
    Arabic letters, digits, spaces, dots, hyphens, underscores are ALL kept."""
    # Only strip the characters that Windows forbids in filenames
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '', name)
    # Collapse multiple spaces
    name = re.sub(r' +', ' ', name).strip()
    # Normalise unicode (NFC keeps Arabic fully intact)
    name = unicodedata.normalize('NFC', name)
    return name if name else "downloaded_file"


# ── Safe bulk-rename helpers (never overwrite anything) ──────────────────────
def _files_in(folder: str):
    """Plain files directly inside *folder* (sub-folders are left alone)."""
    return sorted(f for f in os.listdir(folder) if os.path.isfile(os.path.join(folder, f)))


def add_prefix(folder: str, prefix: str, progress=None):
    """Put *prefix* in front of every file name.  Returns (renamed, skipped).
    A file is skipped (never overwritten) when the new name already exists."""
    files = _files_in(folder)
    renamed = skipped = 0
    for i, name in enumerate(files, 1):
        dst = os.path.join(folder, prefix + name)
        if os.path.lexists(dst):
            skipped += 1
        else:
            os.rename(os.path.join(folder, name), dst)
            renamed += 1
        if progress:
            progress(i, len(files), name)
    return renamed, skipped


def remove_prefix(folder: str, prefix: str, progress=None):
    """Strip *prefix* from the start of file names.  Returns (renamed, skipped).
    Skips (never overwrites) when the stripped name already exists or would be empty."""
    files = [f for f in _files_in(folder) if f.startswith(prefix)]
    renamed = skipped = 0
    for i, name in enumerate(files, 1):
        new_name = name[len(prefix):]
        dst = os.path.join(folder, new_name)
        if not new_name or os.path.lexists(dst):
            skipped += 1
        else:
            os.rename(os.path.join(folder, name), dst)
            renamed += 1
        if progress:
            progress(i, len(files), name)
    return renamed, skipped


def number_files(folder: str, zero_pad: bool = False, progress=None) -> int:
    """Rename every file to 1.ext, 2.ext … in alphabetical order.

    Two passes (every file first moves to a unique temporary name) so a chain such as
    ``2.mp3 -> 1.mp3`` can never overwrite a file that has not been renamed yet.
    If anything fails half-way, the files are put back under their original names."""
    files = _files_in(folder)
    width = len(str(len(files))) if zero_pad else 0
    plan = []
    for i, name in enumerate(files, 1):
        ext = os.path.splitext(name)[1]
        new = f"{str(i).zfill(width) if width else i}{ext}"
        if new != name:
            plan.append((name, new))

    token = uuid.uuid4().hex[:8]
    moved = []                                   # (temp, original, final)
    try:
        for k, (old, new) in enumerate(plan):
            tmp = f".mt_{token}_{k}"
            os.rename(os.path.join(folder, old), os.path.join(folder, tmp))
            moved.append((tmp, old, new))
        for k, (tmp, _old, new) in enumerate(moved, 1):
            dst = os.path.join(folder, new)
            if os.path.lexists(dst):
                raise FileExistsError(f"'{new}' already exists (is it a folder?)")
            os.rename(os.path.join(folder, tmp), dst)
            if progress:
                progress(k, len(moved), new)
    except Exception:
        for tmp, old, new in moved:              # roll back whatever is still under a temp name
            p = os.path.join(folder, tmp)
            if os.path.lexists(p):
                os.rename(p, os.path.join(folder, old))
            elif os.path.lexists(os.path.join(folder, new)) and not os.path.lexists(os.path.join(folder, old)):
                os.rename(os.path.join(folder, new), os.path.join(folder, old))
        raise
    return len(files)


# ── Progress / subprocess helpers ────────────────────────────────────────────
def tool_missing_message(tool: str) -> str:
    hints = {
        "yt-dlp": "yt-dlp was not found.  Install it with:  pip install -U yt-dlp   (or: winget install yt-dlp)",
        "ffmpeg": "ffmpeg was not found.  Install it with:  winget install ffmpeg   (and make sure it is on PATH)",
        "ffprobe": "ffprobe was not found (it ships with ffmpeg).  Install ffmpeg and make sure it is on PATH.",
    }
    return hints.get(tool, f"{tool} was not found on PATH.")


def _tool_path(tool: str):
    """Find a bundled helper first, then fall back to the user's PATH."""
    executable = tool + ".exe" if os.name == "nt" else tool
    bundle_root = getattr(sys, "_MEIPASS", None)
    if bundle_root:
        bundled = Path(bundle_root) / "tools" / executable
        if bundled.is_file():
            return str(bundled)
    else:
        bundled = Path(__file__).resolve().parent / "vendor" / "tools" / executable
        if bundled.is_file():
            return str(bundled)
    return shutil.which(executable)


def _set_window_icon(root):
    if sys.platform != "win32":
        return
    bundle_root = getattr(sys, "_MEIPASS", None)
    icon_root = Path(bundle_root) if bundle_root else Path(__file__).resolve().parent
    root.iconbitmap(str(icon_root / "icon.ico"))


def _tool_command(tool: str) -> str:
    return _tool_path(tool) or tool


def missing_tools():
    """Names of the external programs the app needs that are not bundled or on PATH."""
    return [tool for tool in ("yt-dlp", "ffmpeg", "ffprobe") if _tool_path(tool) is None]


def run_command_with_progress(command, progress_cb=None, status_cb=None):
    """Run a command (an argv LIST — never a shell string) and parse yt-dlp /
    ffmpeg progress lines.  yt-dlp writes progress to stderr; we read both
    streams concurrently."""
    if isinstance(command, str):
        raise TypeError("command must be a list of arguments, not a shell string")
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"

    try:
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            bufsize=0,
            creationflags=_NO_WINDOW,
        )
    except FileNotFoundError:
        raise RuntimeError(tool_missing_message(command[0])) from None

    def _parse_line(line):
        if not line:
            return
        if progress_cb and "[download]" in line.lower():
            m = re.search(r"(\d+\.?\d*)%", line)
            if m:
                progress_cb(float(m.group(1)), None)
        if progress_cb and "time=" in line.lower():
            m = re.search(r"time=(\d+):(\d+):(\d+\.?\d*)", line)
            if m:
                elapsed = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
                progress_cb(None, elapsed)
        if status_cb:
            status_cb(line)

    def _read_stream(stream):
        buf = b""
        while True:
            chunk = stream.read(1)
            if not chunk:
                break
            if chunk in (b"\n", b"\r"):
                if buf:
                    try:
                        line = buf.decode("utf-8", errors="replace").strip()
                    except Exception:
                        line = ""
                    buf = b""
                    _parse_line(line)
            else:
                buf += chunk
        if buf:
            try:
                _parse_line(buf.decode("utf-8", errors="replace").strip())
            except Exception:
                pass

    t_out = threading.Thread(target=_read_stream, args=(process.stdout,), daemon=True)
    t_err = threading.Thread(target=_read_stream, args=(process.stderr,), daemon=True)
    t_out.start()
    t_err.start()
    t_out.join()
    t_err.join()
    process.wait()
    return process.returncode


def get_youtube_title(url: str) -> str:
    """Fetch the video title from yt-dlp and sanitize it for use as a filename."""
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"

    try:
        result = subprocess.run(
            [_tool_command("yt-dlp"), "--no-playlist", "--get-title", "--", url],
            capture_output=True, env=env, creationflags=_NO_WINDOW,
        )
    except FileNotFoundError:
        raise RuntimeError(tool_missing_message("yt-dlp")) from None
    # Decode bytes carefully
    raw = result.stdout
    for enc in ("utf-8", "utf-16", "cp1256", "latin-1"):
        try:
            title = (raw.decode(enc).strip().splitlines() or [""])[0].strip()
            break
        except Exception:
            title = ""
    return sanitize_filename(title) if title else "downloaded_file"


# ── Reliability flags for every yt-dlp call ──────────────────────────────────
# Fixes the "works when I paste the command in cmd, but fails on some
# playlist items from inside the app" problem: the old code opened a brand
# new yt-dlp process (and re-fetched the whole playlist) for every single
# item, which YouTube would sometimes rate-limit. These flags make each call
# retry network hiccups on its own instead of silently giving up.
YDL_RELIABILITY_FLAGS = (
    "--retries 15 --fragment-retries 15 --extractor-retries 5 "
    "--socket-timeout 30 --no-overwrites --continue --ignore-errors --newline"
).split()


def _flags(extra) -> list:
    """Normalise extra yt-dlp flags (string or list) to a list of arguments."""
    if not extra:
        return []
    return extra.split() if isinstance(extra, str) else list(extra)

# Extensions yt-dlp / ffmpeg leave behind for a download that did NOT finish.
# A leftover .part file must never be mistaken for a completed download.
_INCOMPLETE_SUFFIXES = ('.part', '.ytdl', '.tmp', '.temp')


def _list_completed_files(folder: str):
    """Files in folder that are actually finished downloads (no partials)."""
    if not os.path.isdir(folder):
        return []
    return [f for f in os.listdir(folder)
            if os.path.isfile(os.path.join(folder, f))
            and not f.endswith(_INCOMPLETE_SUFFIXES)]


def get_video_duration(path: str):
    try:
        r = subprocess.run(
            [_tool_command("ffprobe"), "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", path],
            capture_output=True, text=True, creationflags=_NO_WINDOW,
        )
    except FileNotFoundError:
        return None
    try:
        return float(r.stdout.strip())
    except Exception:
        return None


# ── Audio conversion engine (multi-file, maximum quality per format) ─────────
# Hide the black console window that would otherwise flash for every ffmpeg
# call when the app is built as a windowed .exe on Windows.
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

MEDIA_EXTS = (
    ".mp3", ".m4a", ".m4b", ".aac", ".wav", ".flac", ".ogg", ".oga", ".opus",
    ".wma", ".aiff", ".aif", ".alac", ".ape", ".wv", ".amr", ".ac3", ".mka",
    ".mp4", ".mkv", ".avi", ".mov", ".webm", ".flv", ".wmv", ".m4v", ".ts", ".3gp",
)


def _sr_cap(sr, max_sr):
    """Nearest legal sample rate when the source is above what a codec allows."""
    if not max_sr or sr <= max_sr:
        return None
    return 44100 if sr % 44100 == 0 else 48000


def _pcm_depth(info):
    """Keep a lossless source's own bit depth (16 or 24).
    Lossy sources have no real bit depth, so they get 24-bit headroom."""
    bits = info.get("bits") or 0
    return 16 if 0 < bits <= 16 else 24


def _aac_bitrate(info):
    ch = info.get("ch") or 2
    return "320k" if ch <= 2 else f"{80 * ch}k"


# key -> settings.  Every entry uses the highest quality the format supports.
AUDIO_TARGETS = {
    "mp3": dict(
        label="MP3", ext="mp3", mux="mp3", cover=True,
        codecs=("mp3",), max_sr=48000, max_ch=2,
        note="MP3  •  320 kbps CBR  (the maximum MP3 allows)",
        args=lambda i: ["-c:a", "libmp3lame", "-b:a", "320k", "-id3v2_version", "3"]),
    "m4a": dict(
        label="M4A (AAC)", ext="m4a", mux="ipod", cover=True,
        codecs=("aac",), max_sr=96000, max_ch=None,
        note="M4A  •  AAC 320 kbps  (stereo)",
        args=lambda i: ["-c:a", "aac", "-b:a", _aac_bitrate(i)]),
    "flac": dict(
        label="FLAC", ext="flac", mux="flac", cover=True,
        codecs=("flac",), max_sr=None, max_ch=None,
        note="FLAC  •  lossless, compression level 12  (16/24-bit)",
        args=lambda i: ["-c:a", "flac", "-compression_level", "12"] + (
            ["-sample_fmt", "s16"] if _pcm_depth(i) == 16
            else ["-sample_fmt", "s32", "-bits_per_raw_sample", "24"])),
    "wav": dict(
        label="WAV", ext="wav", mux="wav", cover=False,
        codecs=("pcm_",), max_sr=None, max_ch=None,
        note="WAV  •  uncompressed PCM  (16/24-bit)",
        args=lambda i: ["-c:a", "pcm_s16le" if _pcm_depth(i) == 16 else "pcm_s24le"]),
    "ogg": dict(
        label="OGG", ext="ogg", mux="ogg", cover=False,
        codecs=("vorbis",), max_sr=None, max_ch=None,
        note="OGG Vorbis  •  quality 10  (the maximum, ~500 kbps)",
        args=lambda i: ["-c:a", "libvorbis", "-q:a", "10"]),
    "opus": dict(
        label="OPUS", ext="opus", mux="opus", cover=False,
        codecs=("opus",), max_sr=48000, force_sr=48000, max_ch=2,
        note="OPUS  •  up to 510 kbps VBR  (the maximum Opus allows)",
        args=lambda i: ["-c:a", "libopus",
                        "-b:a", f"{min(510, 256 * min(i.get('ch') or 2, 2))}k",
                        "-vbr", "on", "-compression_level", "10"]),
    "aac": dict(
        label="AAC", ext="aac", mux="adts", cover=False,
        codecs=("aac",), max_sr=96000, max_ch=None,
        note="AAC (.aac)  •  320 kbps  (stereo)",
        args=lambda i: ["-c:a", "aac", "-b:a", _aac_bitrate(i)]),
    "alac": dict(
        label="ALAC", ext="m4a", mux="ipod", cover=True,
        codecs=("alac",), max_sr=None, max_ch=None,
        note="ALAC (.m4a)  •  Apple lossless  (16/24-bit)",
        args=lambda i: ["-c:a", "alac"] + (
            ["-sample_fmt", "s16p"] if _pcm_depth(i) == 16
            else ["-sample_fmt", "s32p", "-bits_per_raw_sample", "24"])),
    "wma": dict(
        label="WMA", ext="wma", mux="asf", cover=False,
        codecs=("wmav",), max_sr=48000, max_ch=2,
        note="WMA  •  320 kbps  (the practical maximum for WMA)",
        args=lambda i: ["-c:a", "wmav2", "-b:a", "320k"]),
    "aiff": dict(
        label="AIFF", ext="aiff", mux="aiff", cover=False,
        codecs=("pcm_",), max_sr=None, max_ch=None,
        note="AIFF  •  uncompressed PCM  (16/24-bit)",
        args=lambda i: ["-c:a", "pcm_s16be" if _pcm_depth(i) == 16 else "pcm_s24be"]),
}
AUDIO_TARGET_ORDER = ["mp3", "m4a", "flac", "wav", "ogg",
                      "opus", "aac", "alac", "wma", "aiff"]


def probe_media(path: str):
    """Return audio info for a file, or None when it has no audio stream."""
    try:
        r = subprocess.run(
            [_tool_command("ffprobe"), "-v", "error", "-print_format", "json",
             "-show_streams", "-show_format", path],
            capture_output=True, creationflags=_NO_WINDOW,
        )
        data = json.loads(r.stdout.decode("utf-8", "replace") or "{}")
    except Exception:
        return None
    streams = data.get("streams", [])
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not audio:
        return None
    videos = [s for s in streams if s.get("codec_type") == "video"]
    has_cover = bool(videos) and videos[0].get("disposition", {}).get("attached_pic") == 1

    def _int(v):
        try:
            return int(v)
        except Exception:
            return 0

    try:
        duration = float(data.get("format", {}).get("duration"))
    except Exception:
        duration = 0.0
    return dict(
        codec=audio.get("codec_name", ""),
        sr=_int(audio.get("sample_rate")),
        ch=_int(audio.get("channels")) or 2,
        bits=_int(audio.get("bits_per_raw_sample")) or _int(audio.get("bits_per_sample")),
        cover=has_cover,
        duration=duration,
    )


def _build_convert_cmd(src, dst_tmp, key, info, with_cover):
    t = AUDIO_TARGETS[key]
    cmd = [_tool_command("ffmpeg"), "-y", "-nostdin", "-hide_banner", "-loglevel", "error",
           "-progress", "pipe:1", "-nostats", "-i", src, "-map", "0:a:0"]
    if with_cover:
        cmd += ["-map", "0:v:0", "-c:v", "copy", "-disposition:v:0", "attached_pic"]
    new_sr = t.get("force_sr") or _sr_cap(info.get("sr") or 0, t["max_sr"])
    if new_sr and new_sr != info.get("sr"):
        cmd += ["-ar", str(new_sr)]
    if t["max_ch"] and (info.get("ch") or 2) > t["max_ch"]:
        cmd += ["-ac", str(t["max_ch"])]
    cmd += t["args"](info)
    cmd += ["-f", t["mux"], dst_tmp]
    return cmd


def _run_ffmpeg(cmd, duration, frac_cb=None):
    """Run ffmpeg; report 0..1 progress. Returns (returncode, last_error_lines)."""
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            creationflags=_NO_WINDOW)
    err_lines = []

    def _read_err():
        for raw in iter(proc.stderr.readline, b""):
            line = raw.decode("utf-8", "replace").strip()
            if line:
                err_lines.append(line)

    t = threading.Thread(target=_read_err, daemon=True)
    t.start()
    for raw in iter(proc.stdout.readline, b""):
        line = raw.decode("utf-8", "replace").strip()
        if frac_cb and duration and line.startswith(("out_time_us=", "out_time_ms=")):
            v = line.split("=", 1)[1]
            if v.isdigit():
                frac_cb(min(int(v) / 1_000_000 / duration, 1.0))
    proc.wait()
    t.join(timeout=2)
    return proc.returncode, err_lines[-3:]


def _unique_path(folder, stem, ext):
    """Never overwrite anything: name.ext, then 'name (1).ext', 'name (2).ext' …"""
    p = os.path.join(folder, f"{stem}.{ext}")
    n = 1
    while os.path.exists(p) or os.path.exists(p + ".part"):
        p = os.path.join(folder, f"{stem} ({n}).{ext}")
        n += 1
    return p


def convert_audio_batch(files, target_key, out_dir, progress_cb):
    """Convert many files (any mix of formats) to one target format.

    out_dir=None  → each result goes next to its original file.
    progress_cb(overall_fraction, text) is called as the work proceeds.
    Returns dict(ok=[...], copied=[...], skipped=[...], failed=[(name, reason)]).
    """
    t = AUDIO_TARGETS[target_key]
    total = len(files)
    res = dict(ok=[], copied=[], skipped=[], failed=[])

    for i, src in enumerate(files):
        name = os.path.basename(src)
        stem, ext = os.path.splitext(name)
        dest_dir = out_dir or os.path.dirname(src)
        tmp = None

        def _say(frac, extra=""):
            progress_cb((i + frac) / total,
                        f"🔄 [{i + 1}/{total}]  {name}  {extra}".rstrip())

        try:
            _say(0.0, "— analysing…")
            if not os.path.isfile(src):
                raise RuntimeError("file not found")
            info = probe_media(src)
            if not info:
                raise RuntimeError("no audio stream found")

            os.makedirs(dest_dir, exist_ok=True)

            # Already in the target format → never re-encode (that would only
            # lose quality). Same folder: nothing to do. Other folder: copy.
            same_format = (ext.lower() == "." + t["ext"]
                           and info["codec"].startswith(t["codecs"]))
            if same_format:
                if os.path.normcase(os.path.abspath(dest_dir)) == \
                        os.path.normcase(os.path.abspath(os.path.dirname(src))):
                    res["skipped"].append(name)
                else:
                    dst = _unique_path(dest_dir, stem, t["ext"])
                    shutil.copy2(src, dst)
                    res["copied"].append(os.path.basename(dst))
                continue

            dst = _unique_path(dest_dir, stem, t["ext"])
            tmp = dst + ".part"
            duration = info["duration"]

            def _fcb(f):
                _say(f, f"— {f * 100:.0f}%")

            use_cover = bool(t["cover"] and info["cover"])
            rc, err = _run_ffmpeg(
                _build_convert_cmd(src, tmp, target_key, info, use_cover), duration, _fcb)
            if rc != 0 and use_cover:          # cover art not supported → retry without
                if os.path.exists(tmp):
                    os.remove(tmp)
                rc, err = _run_ffmpeg(
                    _build_convert_cmd(src, tmp, target_key, info, False), duration, _fcb)
            if rc != 0 or not os.path.exists(tmp) or os.path.getsize(tmp) == 0:
                raise RuntimeError(err[-1] if err else f"ffmpeg exited with code {rc}")

            os.replace(tmp, dst)
            tmp = None
            res["ok"].append(os.path.basename(dst))
        except Exception as exc:
            res["failed"].append((name, str(exc)))
        finally:
            if tmp and os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass
        progress_cb((i + 1) / total, f"🔄 [{i + 1}/{total}]  {name}  ✓")
    return res



# ── Multi-link helpers ───────────────────────────────────────────────────────
VIDEO_QUALITIES = {
    "1": ("144p",      "bestvideo[height<=144]+bestaudio/best[height<=144]"),
    "2": ("240p",      "bestvideo[height<=240]+bestaudio/best[height<=240]"),
    "3": ("360p",      "bestvideo[height<=360]+bestaudio/best[height<=360]"),
    "4": ("480p",      "bestvideo[height<=480]+bestaudio/best[height<=480]"),
    "5": ("720p HD",   "bestvideo[height<=720]+bestaudio/best[height<=720]"),
    "6": ("1080p FHD", "bestvideo[height<=1080]+bestaudio/best[height<=1080]"),
}


def parse_links(text: str):
    """Split pasted text into (valid_links, invalid_tokens).
    Links may be separated by new lines, spaces, commas or semicolons.
    Duplicates are dropped and the original order is kept."""
    links, bad, seen = [], [], set()
    for tok in re.split(r"[\s,;]+", text.strip()):
        if not tok:
            continue
        if not re.match(r"^https?://\S+$", tok, re.I) or '"' in tok:
            bad.append(tok)
        elif tok not in seen:
            seen.add(tok)
            links.append(tok)
    return links, bad


def is_http_url(url: str) -> bool:
    """True for a single http(s) link with no spaces or quotes."""
    return bool(re.match(r"^https?://\S+$", url, re.I)) and '"' not in url


def is_playlist_url(url: str) -> bool:
    """True for playlist / album links, False for a single video or track
    (even when a video link also carries &list=… — that means ONE video)."""
    try:
        u = urlparse(url)
    except ValueError:
        return False
    host = (u.hostname or "").lower()
    path = u.path.lower()
    q = parse_qs(u.query)
    if path.startswith(("/playlist", "/browse")):
        return True
    if "v" in q or host.endswith("youtu.be"):
        return False
    if path.startswith(("/shorts", "/live", "/embed")):
        return False
    return "list" in q


def _short_url(url: str, n: int = 48) -> str:
    s = re.sub(r"^https?://(www\.)?", "", url)
    return s if len(s) <= n else s[: n - 1] + "…"


class _BarSlot:
    """Maps the 0..1 progress of ONE link into its slice of the overall bar."""
    def __init__(self, bar, base, span):
        self.bar, self.base, self.span = bar, base, span

    def set(self, v):
        self.bar.set(min(self.base + min(max(v, 0.0), 1.0) * self.span, 1.0))


class _LblPrefix:
    """Label proxy that prepends '🔗 2/5' to every text it shows."""
    def __init__(self, lbl, prefix):
        self.lbl, self.prefix = lbl, prefix

    def configure(self, **kw):
        if kw.get("text"):
            kw["text"] = self.prefix + kw["text"]
        self.lbl.configure(**kw)


def _download_one(url, folder, kind, fmt_choice, afmt_choice, extra_flags, bar, lbl):
    """Download ONE video / track.  kind = "video" | "audio".
    bar needs .set(frac), lbl needs .configure(text=...).  Returns the final path."""
    lbl.configure(text="🔍 Fetching title…")
    title = get_youtube_title(url)
    icon = "🎬" if kind == "video" else "🎵"
    lbl.configure(text=f"{icon} Downloading: {title}")

    # unique temp name → items never collide, and leftovers can be cleaned safely
    tmp_name = f"mediatools_tmp_{uuid.uuid4().hex[:8]}"
    tmp_out = os.path.join(folder, f"{tmp_name}.%(ext)s")
    if kind == "video":
        sel = ["-f", fmt_choice, "--merge-output-format", "mp4"]
    else:
        sel = ["-f", "bestaudio", "--extract-audio", "--audio-format", afmt_choice]
    cmd = ([_tool_command("yt-dlp"), "--no-playlist"] + sel + YDL_RELIABILITY_FLAGS + _flags(extra_flags)
           + ["--progress", "-o", tmp_out, "--", url])

    errors = []

    def _status(line):
        if line.startswith("ERROR"):
            errors.append(line)

    def _prg(pct, _=None):
        if pct is not None:
            bar.set(pct / 100)
            lbl.configure(text=f"{icon} {pct:.1f}%  —  {title}")

    run_command_with_progress(cmd, _prg, _status)
    try:
        return _rename_tmp(folder, tmp_name, title)
    except RuntimeError:
        for f in os.listdir(folder):               # drop partial leftovers of THIS item
            if f.startswith(tmp_name):
                try:
                    os.remove(os.path.join(folder, f))
                except OSError:
                    pass
        raise RuntimeError(errors[-1] if errors
                           else "لم يكتمل التحميل — تحقق من الرابط أو اتصال الإنترنت")


class SmoothScrollFrame(ctk.CTkFrame):
    """Vertical scroll area that works with touchpads.
    • pixel-accurate (tiny touchpad deltas are NOT rounded to zero)
    • wheel events are coalesced → one repaint per ~12 ms instead of one per event
    The page's widgets go into  .body"""
    def __init__(self, master, bg="#111827", **kw):
        kw.setdefault("fg_color", "transparent")
        kw.setdefault("corner_radius", 0)
        super().__init__(master, **kw)
        self.grid_propagate(False)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self._cv = tk.Canvas(self, highlightthickness=0, bd=0, bg=bg, width=1, height=1)
        self._sb = ctk.CTkScrollbar(self, command=self._cv.yview)
        self._cv.configure(yscrollcommand=self._sb.set)
        self._cv.grid(row=0, column=0, sticky="nsew")
        self._sb.grid(row=0, column=1, sticky="ns", padx=(0, 2))

        self.body = ctk.CTkFrame(self._cv, width=0, height=0,
                                 fg_color="transparent", corner_radius=0)
        self.body._mt_scroller = self
        self._win = self._cv.create_window(0, 0, window=self.body, anchor="nw")
        self._pending, self._after, self._content_h = 0.0, None, 0
        self._cv.bind("<Configure>", self._on_canvas_cfg)
        tk.Misc.bind(self.body, "<Configure>", self._on_body_cfg, "+")

    def _update_region(self):
        self._content_h = self.body.winfo_reqheight()
        self._cv.configure(scrollregion=(0, 0, max(self._cv.winfo_width(), 1), self._content_h))

    def _on_canvas_cfg(self, e):
        self._cv.itemconfigure(self._win, width=e.width)
        self._update_region()

    def _on_body_cfg(self, _e):
        self._update_region()

    def scroll_by(self, px):
        """Queue a scroll of `px` physical pixels (+ = down)."""
        self._pending += px
        if self._after is None:
            self._after = self.after(12, self._apply)

    def _apply(self):
        self._after = None
        px, self._pending = self._pending, 0.0
        view_h = self._cv.winfo_height()
        if self._content_h <= view_h or not px:
            return
        top = self._cv.canvasy(0)
        new = min(max(top + px, 0), self._content_h - view_h)
        self._cv.yview_moveto(new / self._content_h)


class FlowFrame(ctk.CTkFrame):
    """Row of widgets that WRAPS onto extra lines when the window is narrow
    (radio buttons, small buttons…) instead of running off-screen."""
    def __init__(self, master, padx=14, pady=3, **kw):
        super().__init__(master, fg_color="transparent", **kw)
        self._items, self._padx, self._pady, self._last_w = [], padx, pady, 0
        tk.Misc.bind(self, "<Configure>", self._on_cfg, "+")

    def add(self, widget):
        self._items.append(widget)
        self.after_idle(self._layout)
        return widget

    def _on_cfg(self, e):
        if abs(e.width - self._last_w) > 2:
            self._last_w = e.width
            self._layout()

    def _layout(self):
        if not self._items:
            return
        width = self.winfo_width()
        if width <= 1:
            return
        try:
            sc = float(self._get_widget_scaling())
        except Exception:
            sc = 1.0
        item_w = max(w.winfo_reqwidth() for w in self._items) + int(self._padx * sc)
        cols = max(1, width // max(item_w, 1))
        for n, w in enumerate(self._items):
            w.grid(row=n // cols, column=n % cols, padx=(0, self._padx),
                   pady=self._pady, sticky="w")


# ── Shared UI helpers ─────────────────────────────────────────────────────────
class TabHelper:
    ACCENT       = "#2B7FFF"
    ACCENT_HOVER = "#1A6AEE"
    TEXT_DIM     = "#9CA3AF"
    BROWSE_BG    = "#374151"
    BROWSE_HOVER = "#4B5563"

    # Every tab = scrollable body + a footer that is ALWAYS visible
    # (progress bar + action button), so nothing is ever pushed off-screen.
    @staticmethod
    def _footer_of(parent):
        return getattr(parent, "_mt_footer", parent)

    def _section_label(self, parent, text):
        ctk.CTkLabel(
            parent, text=text, anchor="w", justify="left",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color=self.TEXT_DIM,
        ).pack(fill="x", padx=30, pady=(9, 2))

    def _url_entry(self, parent):
        e = ctk.CTkEntry(
            parent, height=38,
            font=ctk.CTkFont(family="Segoe UI", size=12),
            placeholder_text="https://www.youtube.com/watch?v=...",
            corner_radius=8,
        )
        e.pack(fill="x", padx=30, pady=(0, 5))
        return e

    def _links_box(self, parent, height=90):
        """Multi-line box: one link per line.  Returns the textbox."""
        tb = ctk.CTkTextbox(parent, height=height, corner_radius=8, wrap="char",
                            font=ctk.CTkFont(family="Segoe UI", size=12),
                            border_width=1, border_color="#374151")
        tb.pack(fill="x", padx=30, pady=(0, 4))

        row = FlowFrame(parent, padx=8)
        row.pack(fill="x", padx=30, pady=(0, 5))
        cnt = ctk.CTkLabel(row, text="0 links",
                           font=ctk.CTkFont(family="Segoe UI", size=11),
                           text_color=self.TEXT_DIM)

        def _upd(_e=None):
            links, bad = parse_links(tb.get("1.0", "end"))
            n = len(links)
            cnt.configure(text=f"{n} link{'s' if n != 1 else ''}"
                               + (f"   ⚠ {len(bad)} invalid" if bad else ""),
                          text_color="#FBBF24" if bad else self.TEXT_DIM)

        def _paste():
            try:
                txt = parent.clipboard_get().strip()
            except tk.TclError:
                return
            if not txt:
                return
            cur = tb.get("1.0", "end-1c")
            if cur and not cur.endswith("\n"):
                tb.insert("end", "\n")
            tb.insert("end", txt)
            _upd()

        def _clear():
            tb.delete("1.0", "end")
            _upd()

        for text, cmd, w in (("📋  Paste", _paste, 100), ("🧹  Clear", _clear, 95)):
            row.add(ctk.CTkButton(row, text=text, width=w, height=30,
                                  fg_color=self.BROWSE_BG, hover_color=self.BROWSE_HOVER,
                                  font=ctk.CTkFont(family="Segoe UI", size=12),
                                  corner_radius=8, command=cmd))
        row.add(cnt)
        tb.bind("<KeyRelease>", _upd)
        return tb

    def _folder_row(self, parent, var):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=30, pady=(0, 5))
        ctk.CTkButton(row, text="📁  Browse", width=120, height=36,
                      fg_color=self.BROWSE_BG, hover_color=self.BROWSE_HOVER,
                      font=ctk.CTkFont(family="Segoe UI", size=12), corner_radius=8,
                      command=lambda: var.set(filedialog.askdirectory() or var.get())
                      ).pack(side="right")
        ctk.CTkEntry(row, textvariable=var, height=36,
                     state="readonly", font=ctk.CTkFont(family="Segoe UI", size=11),
                     corner_radius=8).pack(side="left", fill="x", expand=True, padx=(0, 8))

    def _file_row(self, parent, var, filetypes=None):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=30, pady=(0, 5))
        ctk.CTkButton(row, text="📂  Choose File", width=140, height=36,
                      fg_color=self.BROWSE_BG, hover_color=self.BROWSE_HOVER,
                      font=ctk.CTkFont(family="Segoe UI", size=12), corner_radius=8,
                      command=lambda: var.set(filedialog.askopenfilename(
                          filetypes=filetypes or [("All files", "*.*")]) or var.get())
                      ).pack(side="right")
        ctk.CTkEntry(row, textvariable=var, height=36,
                     state="readonly", font=ctk.CTkFont(family="Segoe UI", size=11),
                     corner_radius=8).pack(side="left", fill="x", expand=True, padx=(0, 8))

    def _progress_row(self, parent):
        host = self._footer_of(parent)
        bar = ctk.CTkProgressBar(host, height=13, corner_radius=6)
        bar.pack(fill="x", padx=30, pady=(10, 3))
        bar.set(0)
        lbl = ctk.CTkLabel(host, text="⏳  Ready", anchor="w", justify="left",
                           font=ctk.CTkFont(family="Segoe UI", size=11),
                           text_color=self.TEXT_DIM)
        lbl.pack(fill="x", padx=30)
        return bar, lbl

    def _item_label(self, parent):
        lbl = ctk.CTkLabel(self._footer_of(parent), text="", anchor="w", justify="left",
                           font=ctk.CTkFont(family="Segoe UI", size=11),
                           text_color="#6B7280")
        lbl.pack(fill="x", padx=30)
        return lbl

    def _action_button(self, parent, text, command=None):
        btn = ctk.CTkButton(
            self._footer_of(parent), text=text, width=240, height=40,
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            fg_color=self.ACCENT, hover_color=self.ACCENT_HOVER,
            corner_radius=10, command=command,
        )
        btn.pack(pady=(4, 10))
        return btn

    @staticmethod
    def _err(msg): CTkMessagebox(title="خطأ", message=msg, icon="cancel")
    @staticmethod
    def _ok(msg):  CTkMessagebox(title="تم بنجاح ✅", message=msg, icon="check")
    @staticmethod
    def _warn(msg): CTkMessagebox(title="تم مع تحذيرات ⚠", message=msg, icon="warning")

    def _run_in_thread(self, fn, btn, bar, lbl):
        btn.configure(state="disabled")
        bar.set(0)
        def _w():
            try:
                fn(bar, lbl)
            except Exception as exc:
                lbl.configure(text=f"❌ {exc}")
                self._err(str(exc))
            finally:
                btn.configure(state="normal")
        threading.Thread(target=_w, daemon=True).start()

    # ── shared "Video / Audio" option block (YouTube + Playlist tabs) ────────
    def _media_options(self, tab):
        """Video-or-Audio switch + quality / format choices.
        Returns (kind_var, quality_var, afmt_var)."""
        kind_var    = ctk.StringVar(value="video")
        quality_var = ctk.StringVar(value="6")
        afmt_var    = ctk.StringVar(value="m4a")
        bold = ctk.CTkFont(family="Segoe UI", size=13, weight="bold")
        small = ctk.CTkFont(family="Segoe UI", size=12)

        row = FlowFrame(tab, padx=30)
        row.pack(fill="x", padx=30, pady=(0, 4))
        holder = ctk.CTkFrame(tab, fg_color="transparent")
        holder.pack(fill="x", padx=30, pady=(0, 4))

        vq = FlowFrame(holder, padx=10)
        vq.add(ctk.CTkLabel(vq, text="Quality:", font=small, text_color=self.TEXT_DIM))
        for key, (label, _) in VIDEO_QUALITIES.items():
            vq.add(ctk.CTkRadioButton(vq, text=label, variable=quality_var,
                                      value=key, font=small, width=84))
        af = FlowFrame(holder, padx=10)
        af.add(ctk.CTkLabel(af, text="Format:", font=small, text_color=self.TEXT_DIM))
        for label, val in [("M4A (Best quality)", "m4a"), ("MP3", "mp3")]:
            af.add(ctk.CTkRadioButton(af, text=label, variable=afmt_var,
                                      value=val, font=small))

        def _toggle():
            if kind_var.get() == "video":
                af.pack_forget()
                vq.pack(fill="x")
            else:
                vq.pack_forget()
                af.pack(fill="x")

        row.add(ctk.CTkRadioButton(row, text="🎬  Video (MP4)", variable=kind_var,
                                   value="video", font=bold, command=_toggle))
        row.add(ctk.CTkRadioButton(row, text="🎵  Audio only", variable=kind_var,
                                   value="audio", font=bold, command=_toggle))
        _toggle()
        return kind_var, quality_var, afmt_var

    # ── run a list of links one after another ────────────────────────────────
    def _run_links(self, links, folder, kind, fmt_choice, afmt_choice,
                   bar, lbl, item_lbl, extra_flags=""):
        """Download every link in order.  A failing link never stops the rest.
        Returns (saved_names, failed[(url, reason)])."""
        n = len(links)
        saved, failed = [], []
        for i, url in enumerate(links, 1):
            slot = _BarSlot(bar, (i - 1) / n, 1 / n)
            pre  = f"🔗 {i}/{n}  " if n > 1 else ""
            plbl = _LblPrefix(lbl, pre)
            try:
                if is_playlist_url(url):
                    done, bad, dest = _download_playlist(
                        url, folder, kind, fmt_choice, afmt_choice,
                        slot, plbl, _LblPrefix(item_lbl, pre), extra_flags=extra_flags)
                    saved.append(f"📋 {os.path.basename(dest)}  ({done} items)")
                    if bad:
                        failed.append((url, f"{bad} playlist item(s) did not download"))
                else:
                    path = _download_one(url, folder, kind, fmt_choice, afmt_choice,
                                         extra_flags, slot, plbl)
                    saved.append(os.path.basename(path))
            except Exception as exc:
                failed.append((url, str(exc)))
                lbl.configure(text=f"{pre}❌ {str(exc)[:90]}")
        return saved, failed

    def _finish_links(self, n, saved, failed, folder, bar, lbl, item_lbl):
        bar.set(1.0)
        ok = n - len(failed)
        lbl.configure(text=f"✅  Done — {ok}/{n} link{'s' if n != 1 else ''}"
                           + (f",  ⚠ {len(failed)} with problems" if failed else ""))
        item_lbl.configure(text=f"📁  Saved to: {folder}")
        if n == 1 and not failed:
            self._ok(f"Download complete!\n📄 {saved[0]}")
            return
        lines = [f"✅ {ok} of {n} link(s) downloaded", f"📁 {folder}"]
        if failed:
            lines.append(f"\n⚠ {len(failed)} had problems:")
            lines += [f"• {_short_url(u)}\n   {why[:100]}" for u, why in failed[:6]]
            if len(failed) > 6:
                lines.append(f"… and {len(failed) - 6} more")
            self._warn("\n".join(lines))
        else:
            self._ok("\n".join(lines))


# ═══════════════════════════════════════════════════════════════════════════════
class MediaToolApp(TabHelper):

    WINDOW_W = 1060          # preferred size (logical px) — shrunk to fit the screen
    WINDOW_H = 800
    MIN_W    = 700
    MIN_H    = 460
    NAV_W    = 175

    def __init__(self, root: ctk.CTk):
        self.root = root
        self.root.title(f"🎬  Media Tools  v{__version__}")
        _set_window_icon(self.root)
        self.root.resizable(True, True)
        self._fit_window()

        # ── Header ────────────────────────────────────────────────────────────
        hdr = ctk.CTkFrame(root, height=52, fg_color="#0F172A", corner_radius=0)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        ctk.CTkLabel(hdr, text="  🎬  Media Tools",
                     font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
                     text_color="#F9FAFB").pack(side="left", padx=16, pady=8)
        ctk.CTkLabel(hdr, text=f"v{__version__}  —  يدعم الأسماء العربية",
                     font=ctk.CTkFont(family="Segoe UI", size=11),
                     text_color="#6B7280").pack(side="left", pady=8)

        # ── Body: side menu (left) + pages (right) ───────────────────────────
        body = ctk.CTkFrame(root, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=10, pady=(8, 10))

        self.nav = SmoothScrollFrame(body, bg="#1F2937", width=self.NAV_W,
                                     fg_color="#1F2937", corner_radius=10)
        self.nav.pack(side="left", fill="y", padx=(0, 8))

        self.content = ctk.CTkFrame(body, fg_color="#111827", corner_radius=10)
        self.content.pack(side="left", fill="both", expand=True)
        self.content.grid_rowconfigure(0, weight=1)
        self.content.grid_columnconfigure(0, weight=1)

        self._pages, self._nav_btns, self._current = {}, {}, None

        self._tab_youtube()
        self._tab_download_playlist()
        self._tab_download_music()
        self._tab_download_thumbnail()
        self._tab_add_prefix()
        self._tab_remove_prefix()
        self._tab_convert_audio()
        self._tab_video_to_audio()
        self._tab_to_m4r()
        self._tab_rename_files()

        self._show_tab(next(iter(self._pages)))
        self.root.after(800, self._check_tools)

        # one global wheel handler (mouse wheel AND touchpad)
        if "linux" in sys.platform:
            root.bind_all("<Button-4>", self._on_wheel, add="+")
            root.bind_all("<Button-5>", self._on_wheel, add="+")
        else:
            root.bind_all("<MouseWheel>", self._on_wheel, add="+")

    def _on_wheel(self, event):
        try:
            w = self.root.winfo_containing(event.x_root, event.y_root)
        except (KeyError, tk.TclError):
            w = None
        if w is None:
            page = self._pages.get(self._current)
            sc = getattr(page, "_mt_scroller", None)
            if sc is None:
                return
            canvas = sc._cv
            x, y = canvas.winfo_rootx(), canvas.winfo_rooty()
            if not (x <= event.x_root < x + canvas.winfo_width()
                    and y <= event.y_root < y + canvas.winfo_height()):
                return
            w = sc.body
        # a text box / list that can still scroll by itself keeps the wheel
        if isinstance(w, (tk.Text, tk.Listbox)):
            try:
                if w.yview() != (0.0, 1.0):
                    return
            except tk.TclError:
                pass
        sc, node = None, w
        while node is not None:
            sc = getattr(node, "_mt_scroller", None)
            if sc is not None:
                break
            node = getattr(node, "master", None)
        if sc is None:
            return
        try:
            scale = float(self.root._get_window_scaling())
        except Exception:
            scale = 1.0
        if "linux" in sys.platform:
            px = (-30 if event.num == 4 else 30) * scale
        elif sys.platform == "darwin":
            px = -event.delta * 4 * scale
        else:
            px = -event.delta / 120.0 * 60 * scale      # 120 = one wheel notch; touchpad sends less
        sc.scroll_by(px)

    def _check_tools(self):
        """Friendly one-time warning when yt-dlp / ffmpeg are not installed."""
        missing = missing_tools()
        if missing:
            CTkMessagebox(
                title="Missing tools ⚠", icon="warning",
                message="Some required programs were not found on PATH:\n\n"
                        + "\n".join("• " + tool_missing_message(t) for t in missing)
                        + "\n\nThe tabs that need them will not work until they are installed.")

    # ── Window sizing: always fits the usable screen (any DPI scale) ─────────
    def _work_area(self):
        """(x, y, w, h) of the screen area NOT covered by the taskbar, in physical px."""
        if os.name == "nt":
            try:
                import ctypes
                from ctypes import wintypes
                r = wintypes.RECT()
                if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(r), 0):
                    return r.left, r.top, r.right - r.left, r.bottom - r.top
            except Exception:
                pass
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        return 0, 0, sw, int(sh * 0.94)          # leave room for a panel / dock

    def _fit_window(self):
        r = self.root
        try:
            sc = float(r._get_window_scaling())   # 1.0 / 1.25 / 1.5 …
        except Exception:
            sc = 1.0
        ax, ay, aw, ah = self._work_area()
        chrome_h = int(40 * sc) + 8               # title bar + borders (physical px)
        chrome_w = int(16 * sc)
        w = int(max(300, min(self.WINDOW_W, (aw - chrome_w) / sc)))
        h = int(max(300, min(self.WINDOW_H, (ah - chrome_h) / sc)))
        x = ax + max((aw - int(w * sc)) // 2, 0)
        y = ay + max((ah - int(h * sc) - chrome_h) // 2, 0)
        r.minsize(min(self.MIN_W, w), min(self.MIN_H, h))
        r.geometry(f"{w}x{h}+{x}+{y}")

    # ── Pages ────────────────────────────────────────────────────────────────
    def _new_tab(self, name):
        """Create a page + side-menu button.  Returns the scrollable body; the
        always-visible footer is stored on it for _progress_row/_action_button."""
        page = ctk.CTkFrame(self.content, fg_color="transparent")
        page.grid(row=0, column=0, sticky="nsew")

        footer = ctk.CTkFrame(page, fg_color="transparent")
        footer.pack(side="bottom", fill="x")
        ctk.CTkFrame(footer, height=1, fg_color="#1F2937").pack(fill="x")

        scroll = SmoothScrollFrame(page, bg="#111827")
        scroll.pack(side="top", fill="both", expand=True)
        scroll.body._mt_footer = footer
        page._mt_scroller = scroll

        btn = ctk.CTkButton(self.nav.body, text=name, anchor="w", height=38,
                            fg_color="transparent", hover_color="#374151",
                            corner_radius=8,
                            font=ctk.CTkFont(family="Segoe UI", size=13),
                            command=lambda n=name: self._show_tab(n))
        btn.pack(fill="x", pady=2)

        self._pages[name] = page
        self._nav_btns[name] = btn
        page.grid_remove()
        return scroll.body

    def _show_tab(self, name):
        if self._current:
            self._pages[self._current].grid_remove()
            self._nav_btns[self._current].configure(fg_color="transparent")
        self._pages[name].grid()
        self._nav_btns[name].configure(fg_color=self.ACCENT)
        self._current = name


    # ═════════════════════════════════════════════════════════════════════════
    #  TAB: YouTube  (video + audio, one or many links)
    # ═════════════════════════════════════════════════════════════════════════
    def _tab_youtube(self):
        tab = self._new_tab("🎬 YouTube")

        self._section_label(tab, "YouTube Links  —  one per line  (videos or playlists)")
        links_box = self._links_box(tab)

        self._section_label(tab, "Download")
        kind_var, quality_var, afmt_var = self._media_options(tab)

        self._section_label(tab, "Save Location")
        folder_var = ctk.StringVar()
        self._folder_row(tab, folder_var)

        bar, lbl = self._progress_row(tab)
        item_lbl = self._item_label(tab)
        btn = self._action_button(tab, "⬇  Download")

        def _do(bar, lbl):
            links, bad = parse_links(links_box.get("1.0", "end"))
            folder = folder_var.get()
            if bad:
                raise ValueError("These are not valid links:\n" + "\n".join(bad[:5]))
            if not links:  raise ValueError("Please paste at least one YouTube link")
            if not folder: raise ValueError("Please select a save location")

            kind  = kind_var.get()
            fmt   = VIDEO_QUALITIES[quality_var.get()][1] if kind == "video" else None
            afmt  = afmt_var.get() if kind == "audio" else None
            item_lbl.configure(text="")
            saved, failed = self._run_links(links, folder, kind, fmt, afmt,
                                            bar, lbl, item_lbl)
            self._finish_links(len(links), saved, failed, folder, bar, lbl, item_lbl)

        btn.configure(command=lambda: self._run_in_thread(_do, btn, bar, lbl))


    # ═════════════════════════════════════════════════════════════════════════
    #  TAB: Download Playlist  (video or audio, Arabic-safe)
    # ═════════════════════════════════════════════════════════════════════════
    def _tab_download_playlist(self):
        tab = self._new_tab("📋 Playlist")

        self._section_label(tab, "YouTube Playlist URL")
        url_e = ctk.CTkEntry(
            tab, height=38,
            font=ctk.CTkFont(family="Segoe UI", size=12),
            placeholder_text="https://www.youtube.com/playlist?list=...",
            corner_radius=8,
        )
        url_e.pack(fill="x", padx=30, pady=(0, 5))

        self._section_label(tab, "Download Mode")
        mode_var, quality_var, afmt_var = self._media_options(tab)

        self._section_label(tab, "Save Location  (a sub-folder will be created automatically)")
        folder_var = ctk.StringVar()
        self._folder_row(tab, folder_var)

        bar, lbl = self._progress_row(tab)
        item_lbl = self._item_label(tab)
        btn = self._action_button(tab, "📋  Download Playlist")

        def _do(bar, lbl):
            url    = url_e.get().strip()
            folder = folder_var.get()
            mode   = mode_var.get()
            if not url:    raise ValueError("Please enter a playlist URL")
            if not is_http_url(url): raise ValueError("The link must start with http:// or https://")
            if not folder: raise ValueError("Please select a save location")

            fmt_choice  = VIDEO_QUALITIES[quality_var.get()][1] if mode == "video" else None
            afmt_choice = afmt_var.get() if mode == "audio" else None

            done, failed, dest = _download_playlist(
                url, folder, mode, fmt_choice, afmt_choice, bar, lbl, item_lbl,
            )
            msg = f"Playlist downloaded!\n✅ {done} items saved\n📁 {os.path.basename(dest)}"
            if failed:
                msg += f"\n⚠ {failed} items failed"
            self._ok(msg)

        btn.configure(command=lambda: self._run_in_thread(_do, btn, bar, lbl))


    # ═════════════════════════════════════════════════════════════════════════
    #  TAB: Download YouTube Music  (many links · tracks / playlists / albums)
    # ═════════════════════════════════════════════════════════════════════════
    def _tab_download_music(self):
        tab = self._new_tab("🎧 YT Music")

        self._section_label(tab, "YouTube Music Links  —  one per line")
        links_box = self._links_box(tab)
        ctk.CTkLabel(tab, text="ℹ️  Each link is detected automatically: a single track, "
                               "or a playlist / album (gets its own sub-folder).",
                     anchor="w", justify="left", wraplength=620,
                     font=ctk.CTkFont(family="Segoe UI", size=11),
                     text_color=self.TEXT_DIM).pack(fill="x", padx=30, pady=(0, 2))

        self._section_label(tab, "Audio Format")
        fmt_var = ctk.StringVar(value="mp3")
        fmt_row = FlowFrame(tab, padx=16)
        fmt_row.pack(fill="x", padx=30, pady=(0, 5))
        for label, val in [("MP3", "mp3"), ("M4A", "m4a"), ("FLAC", "flac"), ("Opus", "opus")]:
            fmt_row.add(ctk.CTkRadioButton(fmt_row, text=label, variable=fmt_var, value=val,
                                           font=ctk.CTkFont(family="Segoe UI", size=12)))

        thumb_var = ctk.BooleanVar(value=True)
        meta_var  = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(tab, text="🖼  Embed cover art", variable=thumb_var,
                        font=ctk.CTkFont(family="Segoe UI", size=12)).pack(anchor="w", padx=30, pady=(4, 2))
        ctk.CTkCheckBox(tab, text="🏷  Embed title / artist metadata", variable=meta_var,
                        font=ctk.CTkFont(family="Segoe UI", size=12)).pack(anchor="w", padx=30, pady=(0, 5))

        self._section_label(tab, "Save Location  (a sub-folder is created automatically for playlists)")
        folder_var = ctk.StringVar()
        self._folder_row(tab, folder_var)

        bar, lbl = self._progress_row(tab)
        item_lbl = self._item_label(tab)
        btn = self._action_button(tab, "🎧  Download from YouTube Music")

        def _do(bar, lbl):
            links, bad = parse_links(links_box.get("1.0", "end"))
            folder = folder_var.get()
            afmt   = fmt_var.get()
            if bad:
                raise ValueError("These are not valid links:\n" + "\n".join(bad[:5]))
            if not links:  raise ValueError("Please paste at least one YouTube Music link")
            if not folder: raise ValueError("Please select a save location")

            extra_flags = ""
            if thumb_var.get(): extra_flags += " --embed-thumbnail"
            if meta_var.get():  extra_flags += " --embed-metadata"

            item_lbl.configure(text="")
            saved, failed = self._run_links(links, folder, "audio", None, afmt,
                                            bar, lbl, item_lbl, extra_flags=extra_flags)
            self._finish_links(len(links), saved, failed, folder, bar, lbl, item_lbl)

        btn.configure(command=lambda: self._run_in_thread(_do, btn, bar, lbl))

    # ═════════════════════════════════════════════════════════════════════════
    #  TAB: Download Thumbnail
    # ═════════════════════════════════════════════════════════════════════════
    def _tab_download_thumbnail(self):
        tab = self._new_tab("🖼 Thumbnail")

        self._section_label(tab, "YouTube / Video URL")
        url_e = self._url_entry(tab)

        self._section_label(tab, "Save Location")
        folder_var = ctk.StringVar()
        self._folder_row(tab, folder_var)

        bar, lbl = self._progress_row(tab)
        btn = self._action_button(tab, "🖼  Download Thumbnail")

        def _do(bar, lbl):
            url    = url_e.get().strip()
            folder = folder_var.get()
            if not url:    raise ValueError("Please enter a YouTube URL")
            if not is_http_url(url): raise ValueError("The link must start with http:// or https://")
            if not folder: raise ValueError("Please select a save location")

            lbl.configure(text="🔍 Fetching title…")
            title = get_youtube_title(url)
            bar.set(0.3)
            lbl.configure(text="🖼 Downloading thumbnail…")

            tmp_name = "mediatools_tmp_thumb"
            tmp_out  = os.path.join(folder, f"{tmp_name}.%(ext)s")
            cmd = ([_tool_command("yt-dlp"), "--no-playlist", "--skip-download", "--write-thumbnail"]
                   + YDL_RELIABILITY_FLAGS
                   + ["--convert-thumbnails", "jpg", "-o", tmp_out, "--", url])
            bar.set(0.1)
            def _prg_th(pct, _=None):
                if pct is not None:
                    bar.set(max(0.1, pct / 100))
            run_command_with_progress(cmd, _prg_th, None)

            final_path = _rename_tmp(folder, tmp_name, title)

            bar.set(1.0)
            lbl.configure(text=f"✅ Saved: {os.path.basename(final_path)}")
            self._ok(f"Thumbnail downloaded!\n📄 {os.path.basename(final_path)}")

        btn.configure(command=lambda: self._run_in_thread(_do, btn, bar, lbl))

    # ═════════════════════════════════════════════════════════════════════════
    #  TAB: Add Prefix
    # ═════════════════════════════════════════════════════════════════════════
    def _tab_add_prefix(self):
        tab = self._new_tab("✏ Add Prefix")

        self._section_label(tab, "Select Folder")
        folder_var = ctk.StringVar()
        self._folder_row(tab, folder_var)

        self._section_label(tab, "Prefix Text  (يدعم العربية)")
        prefix_e = ctk.CTkEntry(tab, height=36,
                                font=ctk.CTkFont(family="Segoe UI", size=12),
                                placeholder_text="مثال:  حلقة_  أو  episode_",
                                corner_radius=8)
        prefix_e.pack(fill="x", padx=30, pady=(0, 5))

        bar, lbl = self._progress_row(tab)
        btn = self._action_button(tab, "✏  Add Prefix to All Files")

        def _do(bar, lbl):
            folder = folder_var.get()
            prefix = prefix_e.get()
            if not folder: raise ValueError("Please select a folder")
            if not prefix: raise ValueError("Please enter a prefix")
            if not _files_in(folder):
                lbl.configure(text="⚠ No files found"); return

            def _p(i, total, name):
                bar.set(i / total)
                lbl.configure(text=f"✏ {i}/{total} — {name}")
            done, skipped = add_prefix(folder, prefix, _p)
            bar.set(1.0)
            lbl.configure(text=f"✅ Done — {done} files renamed")
            msg = f"Added prefix to {done} files!"
            if skipped: msg += f"\n⚠ Skipped {skipped} (target already exists)."
            self._ok(msg)

        btn.configure(command=lambda: self._run_in_thread(_do, btn, bar, lbl))

    # ═════════════════════════════════════════════════════════════════════════
    #  TAB: Remove Prefix
    # ═════════════════════════════════════════════════════════════════════════
    def _tab_remove_prefix(self):
        tab = self._new_tab("✂ Remove Prefix")

        self._section_label(tab, "Select Folder")
        folder_var = ctk.StringVar()
        self._folder_row(tab, folder_var)

        self._section_label(tab, "Prefix to Remove  (يدعم العربية)")
        prefix_e = ctk.CTkEntry(tab, height=36,
                                font=ctk.CTkFont(family="Segoe UI", size=12),
                                placeholder_text="Exact prefix to strip",
                                corner_radius=8)
        prefix_e.pack(fill="x", padx=30, pady=(0, 5))

        bar, lbl = self._progress_row(tab)
        btn = self._action_button(tab, "✂  Remove Prefix from Files")

        def _do(bar, lbl):
            folder = folder_var.get()
            prefix = prefix_e.get()
            if not folder: raise ValueError("Please select a folder")
            if not prefix: raise ValueError("Please enter a prefix")
            if not any(f.startswith(prefix) for f in _files_in(folder)):
                lbl.configure(text="⚠ No matching files found"); return

            def _p(i, total, name):
                bar.set(i / total)
                lbl.configure(text=f"✂ {i}/{total}")
            count, skipped = remove_prefix(folder, prefix, _p)
            bar.set(1.0)
            msg = f"Removed prefix from {count} files!"
            if skipped: msg += f"\n⚠ Skipped {skipped} (target already exists)."
            lbl.configure(text=f"✅ Done — {count} renamed")
            self._ok(msg)

        btn.configure(command=lambda: self._run_in_thread(_do, btn, bar, lbl))

    # ═════════════════════════════════════════════════════════════════════════
    #  TAB: Convert Audio  (multi-file · mixed formats · max quality)
    # ═════════════════════════════════════════════════════════════════════════
    def _tab_convert_audio(self):
        tab = self._new_tab("🔄 Audio Conv.")
        files: list = []          # absolute paths, in the order they were added

        # ── File list ─────────────────────────────────────────────────────
        self._section_label(tab, "Files to Convert  (mix any audio / video types)")
        list_box = ctk.CTkFrame(tab, height=120,
                                fg_color="#1F2937", corner_radius=8)
        list_box.pack(fill="x", padx=30, pady=(0, 5))
        list_box.pack_propagate(False)
        lb = tk.Listbox(
            list_box, selectmode="extended", activestyle="none",
            bg="#1F2937", fg="#E5E7EB", selectbackground=self.ACCENT,
            selectforeground="#FFFFFF", highlightthickness=0, borderwidth=0,
            font=("Segoe UI", 11),
        )
        sb = ctk.CTkScrollbar(list_box, command=lb.yview)
        lb.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y", padx=(0, 4), pady=4)
        lb.pack(side="left", fill="both", expand=True, padx=(10, 0), pady=6)

        btn_row = FlowFrame(tab, padx=8)
        btn_row.pack(fill="x", padx=30, pady=(0, 2))
        count_lbl = ctk.CTkLabel(btn_row, text="No files selected",
                                 font=ctk.CTkFont(family="Segoe UI", size=11),
                                 text_color=self.TEXT_DIM)

        def _refresh():
            lb.delete(0, "end")
            for p in files:
                lb.insert("end", os.path.basename(p))
            count_lbl.configure(
                text=f"{len(files)} file{'s' if len(files) != 1 else ''} selected"
                if files else "No files selected")

        def _add(paths):
            known = {os.path.normcase(p) for p in files}
            for p in paths:
                p = os.path.normpath(p)
                if os.path.normcase(p) not in known:
                    files.append(p)
                    known.add(os.path.normcase(p))
            _refresh()

        def _add_files():
            exts = " ".join(f"*{e}" for e in MEDIA_EXTS)
            _add(filedialog.askopenfilenames(
                filetypes=[("Audio & video files", exts), ("All files", "*.*")]))

        def _add_folder():
            d = filedialog.askdirectory()
            if d:
                _add(os.path.join(d, f) for f in sorted(os.listdir(d))
                     if f.lower().endswith(MEDIA_EXTS)
                     and os.path.isfile(os.path.join(d, f)))

        def _remove_selected():
            for idx in sorted(lb.curselection(), reverse=True):
                del files[idx]
            _refresh()

        def _clear():
            files.clear()
            _refresh()

        def _small_btn(text, cmd, width):
            btn_row.add(ctk.CTkButton(btn_row, text=text, width=width, height=32,
                          fg_color=self.BROWSE_BG, hover_color=self.BROWSE_HOVER,
                          font=ctk.CTkFont(family="Segoe UI", size=12),
                          corner_radius=8, command=cmd))

        _small_btn("➕  Add Files", _add_files, 120)
        _small_btn("📁  Add Folder", _add_folder, 125)
        _small_btn("✖  Remove Selected", _remove_selected, 150)
        _small_btn("🧹  Clear All", _clear, 110)
        btn_row.add(count_lbl)

        # ── Target format ─────────────────────────────────────────────────
        self._section_label(tab, "Convert To")
        fmt_var = ctk.StringVar(value="mp3")
        fmt_grid = FlowFrame(tab, padx=14)
        fmt_grid.pack(fill="x", padx=30, pady=(0, 2))
        quality_lbl = ctk.CTkLabel(tab, text="",
                                   font=ctk.CTkFont(family="Segoe UI", size=11),
                                   text_color="#34D399")

        def _on_fmt():
            quality_lbl.configure(text="✨  Best quality:  " + AUDIO_TARGETS[fmt_var.get()]["note"])

        for key in AUDIO_TARGET_ORDER:
            fmt_grid.add(ctk.CTkRadioButton(
                fmt_grid, text=AUDIO_TARGETS[key]["label"], variable=fmt_var, value=key,
                command=_on_fmt, width=100,
                font=ctk.CTkFont(family="Segoe UI", size=12),
            ))
        quality_lbl.pack(anchor="w", padx=30, pady=(0, 2))
        _on_fmt()

        # ── Output location ───────────────────────────────────────────────
        self._section_label(tab, "Save Converted Files")
        mode_var = ctk.StringVar(value="same")
        out_var = ctk.StringVar()
        mode_row = FlowFrame(tab, padx=30)
        mode_row.pack(fill="x", padx=30, pady=(0, 4))

        folder_row = ctk.CTkFrame(tab, fg_color="transparent")
        folder_row.pack(fill="x", padx=30, pady=(0, 5))
        out_entry = ctk.CTkEntry(folder_row, textvariable=out_var,
                                 height=36, state="disabled", corner_radius=8,
                                 placeholder_text="Choose where the converted files go…",
                                 font=ctk.CTkFont(family="Segoe UI", size=11))
        out_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        def _toggle_out():
            other = mode_var.get() == "other"
            out_entry.configure(state="readonly" if other else "disabled")

        def _browse_out():
            d = filedialog.askdirectory()
            if d:
                out_var.set(d)
                mode_var.set("other")
                _toggle_out()

        out_browse = ctk.CTkButton(folder_row, text="📁  Browse", width=120, height=36,
                                   fg_color=self.BROWSE_BG, hover_color=self.BROWSE_HOVER,
                                   font=ctk.CTkFont(family="Segoe UI", size=12),
                                   corner_radius=8, command=_browse_out)
        out_browse.pack(side="left")

        mode_row.add(ctk.CTkRadioButton(mode_row, text="Same folder as each original file",
                           variable=mode_var, value="same", command=_toggle_out,
                           font=ctk.CTkFont(family="Segoe UI", size=12)))
        mode_row.add(ctk.CTkRadioButton(mode_row, text="Choose another folder",
                           variable=mode_var, value="other", command=_toggle_out,
                           font=ctk.CTkFont(family="Segoe UI", size=12)))
        _toggle_out()

        # ── Progress + action ─────────────────────────────────────────────
        bar, lbl = self._progress_row(tab)
        btn = self._action_button(tab, "🔄  Convert Files")

        def _start():
            if not files:
                self._err("Please add at least one file"); return
            target  = fmt_var.get()
            out_dir = out_var.get() if mode_var.get() == "other" else None
            if mode_var.get() == "other" and not out_dir:
                self._err("Please choose an output folder"); return
            batch = list(files)                 # snapshot – list may change while running
            t = AUDIO_TARGETS[target]

            def _do(bar, lbl):
                def _prog(frac, text):
                    bar.set(min(max(frac, 0.0), 1.0))
                    lbl.configure(text=text)

                r = convert_audio_batch(batch, target, out_dir, _prog)
                bar.set(1.0)
                n_ok, n_bad = len(r["ok"]), len(r["failed"])
                lbl.configure(text=f"✅  Done — {n_ok} converted"
                                   + (f",  ⚠ {n_bad} failed" if n_bad else ""))

                lines = [f"✅ {n_ok} file(s) converted to {t['label']}"]
                if r["copied"]:
                    lines.append(f"📋 {len(r['copied'])} already {t['label']} → copied as-is (no quality loss)")
                if r["skipped"]:
                    lines.append(f"↪ {len(r['skipped'])} already {t['label']} → left untouched")
                lines.append(f"📁 {out_dir}" if out_dir else "📁 Saved next to the original files")
                if n_bad:
                    lines.append(f"\n⚠ {n_bad} failed:")
                    lines += [f"• {n}: {why[:90]}" for n, why in r["failed"][:6]]
                    if n_bad > 6:
                        lines.append(f"… and {n_bad - 6} more")
                    self._warn("\n".join(lines))
                else:
                    self._ok("\n".join(lines))

            self._run_in_thread(_do, btn, bar, lbl)

        btn.configure(command=_start)

    # ═════════════════════════════════════════════════════════════════════════
    #  TAB: Video → Audio
    # ═════════════════════════════════════════════════════════════════════════
    def _tab_video_to_audio(self):
        tab = self._new_tab("🎞→🎵 Extract")

        self._section_label(tab, "Select Video File")
        file_var = ctk.StringVar()
        self._file_row(tab, file_var, [("Video files", "*.mp4 *.mkv *.avi *.mov *.webm *.flv"),
                                       ("All files", "*.*")])

        self._section_label(tab, "Output Audio Format")
        fmt_var = ctk.StringVar(value="mp3")
        fmt_row = ctk.CTkFrame(tab, fg_color="transparent")
        fmt_row.pack(anchor="w", padx=30, pady=(0, 5))
        for f in ["MP3", "WAV", "M4A"]:
            ctk.CTkRadioButton(fmt_row, text=f, variable=fmt_var, value=f.lower(),
                               font=ctk.CTkFont(family="Segoe UI", size=12)).pack(side="left", padx=12)

        bar, lbl = self._progress_row(tab)
        btn = self._action_button(tab, "🎞→🎵  Extract Audio")

        def _do(bar, lbl):
            src = file_var.get()
            dst = fmt_var.get()
            if not src: raise ValueError("Please select a video file")
            folder = os.path.dirname(src)
            stem   = os.path.splitext(os.path.basename(src))[0]
            out    = os.path.join(folder, f"{stem}.{dst}")
            dur    = get_video_duration(src) or 0
            cmds   = {
                "mp3": [_tool_command("ffmpeg"), "-y", "-i", src, "-vn", "-acodec", "libmp3lame", "-q:a", "2", out],
                "wav": [_tool_command("ffmpeg"), "-y", "-i", src, "-vn", "-acodec", "pcm_s16le", out],
                "m4a": [_tool_command("ffmpeg"), "-y", "-i", src, "-vn", "-acodec", "aac", "-b:a", "192k", out],
            }
            def _prg(pct, elapsed=None):
                if pct is not None:
                    bar.set(min(pct / 100, 1.0))
                    lbl.configure(text=f"🎞→🎵 {pct:.1f}%")
                elif elapsed is not None and dur > 0:
                    bar.set(min(elapsed / dur, 1.0))
                    lbl.configure(text=f"🎞→🎵 {elapsed:.1f}s / {dur:.1f}s")
            run_command_with_progress(cmds[dst], _prg, None)
            bar.set(1.0)
            lbl.configure(text=f"✅ {stem}.{dst}")
            self._ok(f"Audio extracted!\n📄 {stem}.{dst}")

        btn.configure(command=lambda: self._run_in_thread(_do, btn, bar, lbl))

    # ═════════════════════════════════════════════════════════════════════════
    #  TAB: M4R Ringtone
    # ═════════════════════════════════════════════════════════════════════════
    def _tab_to_m4r(self):
        tab = self._new_tab("📳 M4R Ringtone")

        self._section_label(tab, "Select Audio File (max 40 seconds)")
        file_var = ctk.StringVar()
        self._file_row(tab, file_var, [("Audio files", "*.mp3 *.m4a *.wav *.aac"),
                                       ("All files", "*.*")])
        ctk.CTkLabel(
            tab,
            text="ℹ️  M4R is the iPhone ringtone format.  Maximum duration: 40 seconds.",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=self.TEXT_DIM,
        ).pack(anchor="w", padx=30, pady=(2, 8))

        bar, lbl = self._progress_row(tab)
        btn = self._action_button(tab, "📳  Convert to M4R")

        def _do(bar, lbl):
            src = file_var.get()
            if not src: raise ValueError("Please select a file")
            lbl.configure(text="⏱ Checking duration…")
            dur = get_video_duration(src)
            if dur and dur > 40:
                raise ValueError(f"File is {dur:.1f}s — must be ≤ 40s for iPhone ringtone.")
            folder = os.path.dirname(src)
            stem   = os.path.splitext(os.path.basename(src))[0]
            out    = os.path.join(folder, f"{stem}.m4r")
            lbl.configure(text="📳 Converting…")
            dur2 = get_video_duration(src) or 0
            def _prg_m4r(pct, elapsed=None):
                if pct is not None:
                    bar.set(min(pct / 100, 1.0))
                    lbl.configure(text=f"📳 {pct:.1f}%")
                elif elapsed is not None and dur2 > 0:
                    bar.set(min(elapsed / dur2, 1.0))
                    lbl.configure(text=f"📳 {elapsed:.1f}s / {dur2:.1f}s")
            run_command_with_progress(
                [_tool_command("ffmpeg"), "-y", "-i", src, "-acodec", "aac", "-b:a", "192k",
                 "-vn", "-f", "ipod", out],
                _prg_m4r, None)
            bar.set(1.0)
            lbl.configure(text=f"✅ {stem}.m4r")
            self._ok(f"Ringtone created!\n📄 {stem}.m4r")

        btn.configure(command=lambda: self._run_in_thread(_do, btn, bar, lbl))

    # ═════════════════════════════════════════════════════════════════════════
    #  TAB: Rename Files
    # ═════════════════════════════════════════════════════════════════════════
    def _tab_rename_files(self):
        tab = self._new_tab("🔢 Rename Files")

        self._section_label(tab, "Select Folder")
        folder_var = ctk.StringVar()
        self._folder_row(tab, folder_var)

        ctk.CTkLabel(
            tab,
            text="ℹ️  All files renamed to  1.ext, 2.ext …  in alphabetical order.",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=self.TEXT_DIM,
        ).pack(anchor="w", padx=30, pady=(2, 6))

        pad_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(tab, text="Zero-pad numbers  (01, 02 … instead of 1, 2 …)",
                        variable=pad_var,
                        font=ctk.CTkFont(family="Segoe UI", size=12)).pack(anchor="w", padx=30, pady=(0, 8))

        bar, lbl = self._progress_row(tab)
        btn = self._action_button(tab, "🔢  Rename All Files")

        def _do(bar, lbl):
            folder = folder_var.get()
            if not folder: raise ValueError("Please select a folder")
            if not _files_in(folder):
                lbl.configure(text="⚠ No files found"); return

            def _p(i, total, name):
                bar.set(i / total)
                lbl.configure(text=f"🔢 {i}/{total}")
            total = number_files(folder, pad_var.get(), _p)
            bar.set(1.0)
            lbl.configure(text=f"✅ Renamed {total} files")
            self._ok(f"Renamed {total} files successfully!")

        btn.configure(command=lambda: self._run_in_thread(_do, btn, bar, lbl))




# ═══════════════════════════════════════════════════════════════════════════════
#  RENAME HELPER  — find the tmp file yt-dlp produced and rename it
# ═══════════════════════════════════════════════════════════════════════════════
def _rename_tmp(folder: str, tmp_stem: str, arabic_title: str) -> str:
    """
    yt-dlp saves to  <tmp_stem>.<ext>.  Find that file and rename it to
    <arabic_title>.<ext>.  Returns the final path.
    """
    # Find the file that starts with tmp_stem — but never a leftover
    # .part/.ytdl file from an interrupted download, or we'd "successfully"
    # rename an unfinished download and the user would get a broken file.
    candidates = [f for f in os.listdir(folder)
                  if f.startswith(tmp_stem) and not f.endswith(_INCOMPLETE_SUFFIXES)]
    if not candidates:
        raise RuntimeError("لم يكتمل التحميل — تحقق من الرابط أو اتصال الإنترنت وحاول مرة أخرى")

    tmp_file = candidates[0]
    ext      = os.path.splitext(tmp_file)[1]          # e.g. ".mp4"
    src_path = os.path.join(folder, tmp_file)

    # Build final name — avoid duplicate if file already exists
    final_name = f"{arabic_title}{ext}"
    dst_path   = os.path.join(folder, final_name)
    counter    = 1
    while os.path.exists(dst_path) and dst_path != src_path:
        final_name = f"{arabic_title} ({counter}){ext}"
        dst_path   = os.path.join(folder, final_name)
        counter   += 1

    os.rename(src_path, dst_path)
    return dst_path


# ═══════════════════════════════════════════════════════════════════════════════
#  PLAYLIST DOWNLOAD HELPER  — shared by the "Playlist" tab and the
#  "YouTube Music" tab. Downloads the WHOLE playlist with a single continuous
#  yt-dlp process instead of spawning one process per item.
# ═══════════════════════════════════════════════════════════════════════════════
def _download_playlist(url, folder, mode, fmt_choice, afmt_choice,
                        bar, lbl, item_lbl, extra_flags=""):
    """
    mode: "video" or "audio".
    fmt_choice: yt-dlp -f format string, used when mode == "video".
    afmt_choice: audio extension (mp3/m4a/...), used when mode == "audio".
    extra_flags: extra yt-dlp flags to append (e.g. thumbnail/metadata embedding).

    Returns (done, failed, dest_folder).

    Filenames are written straight from %(title)s with no numeric prefix —
    yt-dlp already preserves Arabic text fine, so no rename step is needed.
    """
    lbl.configure(text="🔍  Fetching playlist info…")
    item_lbl.configure(text="")
    bar.set(0)

    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"

    # ONE lightweight call gets both the playlist title and the item count
    # (title + id printed per entry) — replacing the old code's separate
    # "get title", "get ids", and "get each item's title" calls.
    try:
        r = subprocess.run(
            [_tool_command("yt-dlp"), "--flat-playlist", "--print", "%(playlist_title)s",
             "--print", "%(id)s", "--", url],
            capture_output=True, env=env, creationflags=_NO_WINDOW,
        )
    except FileNotFoundError:
        raise RuntimeError(tool_missing_message("yt-dlp")) from None
    raw = r.stdout
    decoded = ""
    for enc in ("utf-8", "utf-16", "cp1256", "latin-1"):
        try:
            decoded = raw.decode(enc).strip()
            break
        except Exception:
            decoded = ""

    lines = [l.strip() for l in decoded.splitlines() if l.strip()]
    playlist_title = sanitize_filename(lines[0]) if lines else "playlist"
    total_items = max(len(lines) // 2, 0)
    if total_items == 0:
        raise ValueError("Could not read playlist items. Check the URL.")

    dest = os.path.join(folder, playlist_title)
    os.makedirs(dest, exist_ok=True)
    lbl.configure(text=f"📁  Folder: {playlist_title}  ({total_items} items)")

    out_tmpl = os.path.join(dest, "%(title)s.%(ext)s")
    if mode == "video":
        sel = ["-f", fmt_choice, "--merge-output-format", "mp4"]
    else:
        sel = ["-f", "bestaudio", "--extract-audio", "--audio-format", afmt_choice]
    cmd = ([_tool_command("yt-dlp")] + sel + YDL_RELIABILITY_FLAGS + _flags(extra_flags)
           + ["--progress", "-o", out_tmpl, "--", url])

    current = {"idx": 0, "title": ""}

    def _status(line):
        m = re.search(r'[Dd]ownloading item (\d+) of (\d+)', line)
        if m:
            current["idx"] = int(m.group(1))
        m2 = re.search(r'\[download\]\s+Destination:\s*(.+)', line)
        if m2:
            current["title"] = os.path.splitext(os.path.basename(m2.group(1)))[0]

    def _prg(pct, _elapsed=None):
        if pct is not None:
            idx = max(current["idx"], 1)
            overall = ((idx - 1) + pct / 100) / total_items
            bar.set(min(overall, 1.0))
            item_lbl.configure(
                text=f"⬇  [{idx}/{total_items}]  {pct:.1f}%  —  {current['title'] or '…'}"
            )

    # Run, then re-run (up to 2 extra times) if some items are missing —
    # already-downloaded files are left alone, so a re-run only retries the
    # items that actually failed. This is what fixes "some items don't
    # download" without the user having to notice and retry manually.
    max_passes = 3
    done = 0
    for attempt in range(1, max_passes + 1):
        run_command_with_progress(cmd, _prg, _status)
        done = len(_list_completed_files(dest))
        if done >= total_items:
            break
        if attempt < max_passes:
            item_lbl.configure(text=f"⚠  إعادة محاولة العناصر الناقصة… (محاولة {attempt + 1})")
            time.sleep(2)

    failed = max(total_items - done, 0)
    bar.set(1.0)
    lbl.configure(text=(f"✅  Done!  {done} downloaded,  {failed} failed" if failed
                         else f"✅  Done!  {done} items downloaded"))
    item_lbl.configure(text=f"📁  Saved to: {dest}")
    return done, failed, dest


def show_startup_warning() -> bool:
    """Show the bilingual usage warning and return True only after confirmation."""
    dialog = ctk.CTk()
    dialog.title("تنبيه / Warning")
    _set_window_icon(dialog)
    dialog.resizable(False, False)

    width, height = 620, 330
    x = (dialog.winfo_screenwidth() - width) // 2
    y = (dialog.winfo_screenheight() - height) // 2
    dialog.geometry(f"{width}x{height}+{x}+{y}")

    accepted = False

    def accept():
        nonlocal accepted
        accepted = True
        dialog.destroy()

    heading_font = ctk.CTkFont(family="Segoe UI", size=17, weight="bold")
    body_font = ctk.CTkFont(family="Segoe UI", size=14)
    padding_x = 28

    ctk.CTkLabel(
        dialog,
        text="\u200f⚠️ تنبيه\u200f",
        font=heading_font,
        justify="center",
        anchor="center",
    ).pack(fill="x", padx=padding_x, pady=(10, 3))
    ctk.CTkLabel(
        dialog,
        text=(
            "\u200fهذا البرنامج أداة للتحميل، وأنا أتبرأ من أي إساءة لاستخدامه. "
            "استخدمه فيما يرضي الله، ولا تستخدمه في تنزيل أغانٍ أو أفلام تحتوي "
            "على ما لا يرضي الله. والمسؤولية على المستخدم وحده.\u200f"
        ),
        font=body_font,
        justify="center",
        anchor="center",
        wraplength=560,
    ).pack(fill="x", padx=padding_x, pady=(0, 7))

    ctk.CTkFrame(
        dialog,
        height=1,
        corner_radius=0,
        fg_color=("gray70", "gray30"),
    ).pack(fill="x", padx=padding_x, pady=(2, 7))

    ctk.CTkLabel(
        dialog,
        text="\u200e⚠️ Warning\u200e",
        font=heading_font,
        justify="center",
        anchor="center",
    ).pack(fill="x", padx=padding_x, pady=(0, 3))
    ctk.CTkLabel(
        dialog,
        text=(
            "\u200eThis is a downloading tool, and I disclaim any responsibility for its misuse. "
            "Use it only in ways that please God, and do not use it to download songs or films "
            "containing anything that displeases Him. You alone are responsible.\u200e"
        ),
        font=body_font,
        justify="center",
        anchor="center",
        wraplength=560,
    ).pack(fill="x", padx=padding_x, pady=(0, 2))

    ctk.CTkButton(
        dialog,
        text="حسنًا",
        width=100,
        height=34,
        font=body_font,
        command=accept,
    ).pack(pady=(8, 12))

    dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
    dialog.grab_set()
    dialog.lift()
    dialog.focus_force()
    dialog.mainloop()
    return accepted


def main():
    if not show_startup_warning():
        return
    root = ctk.CTk()
    MediaToolApp(root)
    root.mainloop()


# ═══════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    main()
