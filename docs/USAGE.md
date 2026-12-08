# User guide

Pick a tab in the side menu. Every tab has a **save/output location** where needed, and a
**progress bar + action button that are always visible** at the bottom — if the options don't
fit in a small window, scroll the area above them (mouse wheel or touchpad).

## 🎬 YouTube
1. Paste one or more links — **one per line**. Spaces and commas also work; duplicates are ignored.
   The counter under the box shows how many valid links were found.
2. Choose **Video (MP4)** and a quality (144p → 1080p), or **Audio only** and a format (M4A / MP3).
3. Choose where to save, press **Download**.

Good to know:
- Links are processed in order. The status line shows `🔗 2/5` and the bar shows overall progress.
- If one link fails, the rest continue. At the end a summary lists failures and the reason.
- A link to a **playlist** (`…/playlist?list=…`) is downloaded into its own sub-folder.
  A video link that also contains `&list=…` is treated as **one video**.
- For video, the best available video+audio up to the chosen height are merged into an `.mp4`.

## 📋 Playlist
Same options for a single playlist URL. Downloads into a folder named after the playlist and
automatically retries missing items (up to three passes). Items already downloaded are not repeated.

## 🎧 YT Music
Paste links (tracks, playlists or albums). Each link is detected automatically.
Choose MP3, M4A, FLAC or Opus; optionally embed cover art and title/artist metadata.

## 🖼 Thumbnail
Paste a video link and choose a folder; the thumbnail is saved as a JPG named after the video title.

## ✏ Add Prefix / ✂ Remove Prefix
Choose a folder and the text to add / remove at the start of file names. Arabic text is supported.
Only files directly in the folder are touched (not sub-folders).
**Existing files are never overwritten** — a file whose new name already exists is skipped and
reported. There is no undo.

## 🔢 Rename Files
Renames **every file** in the folder to `1.ext, 2.ext, …` in alphabetical order
(optionally zero-padded: `01, 02, …`). Hidden files are included too, so use a dedicated folder.
No file is overwritten; if something goes wrong half-way, files are restored to their old names.
There is no undo after a successful run.

## 🔄 Audio Conv.
1. **Add Files** / **Add Folder** — mix any audio or video types.
2. Choose the target format: MP3, M4A (AAC), FLAC, WAV, OGG, OPUS, AAC, ALAC, WMA or AIFF.
   MediaTools picks the highest quality the format allows (for example MP3 at 320 kbps) and keeps
   the source's sample rate unless the format cannot support it. Cover art is carried over for
   MP3, M4A, FLAC and ALAC.
3. Save next to each original file, or into another folder. Existing files are never overwritten —
   a name such as `song (1).mp3` is used instead.

## 🎞→🎵 Extract
Choose a video file and MP3, WAV or M4A; the audio file is created next to the video.

## 📳 M4R Ringtone
Choose an audio file of **40 seconds or less**; an iPhone ringtone `.m4r` is created next to it.

## Keyboard & mouse
- Mouse wheel / touchpad: scroll the page under the pointer.
- The window is resizable; the layout adapts down to about 700 × 460 (logical pixels).
