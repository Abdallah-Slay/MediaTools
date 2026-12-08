# Contributing to MediaTools

Thanks for wanting to help! Bug reports, ideas, translations and pull requests are all welcome.

## Reporting a bug
Open an issue and include:
- your OS and display scale (e.g. Windows 11, 150 %), Python version and MediaTools version
- the output of `yt-dlp --version` and `ffmpeg -version` (first line)
- what you did, what you expected, and what happened (a screenshot helps)

> Download problems are very often fixed by updating yt-dlp: `pip install -U yt-dlp`.

## Development setup
```bash
git clone https://github.com/Abdallah-Slay/MediaTools.git
cd MediaTools
python -m venv .venv
.venv\Scripts\activate          # Windows   (Linux/macOS: source .venv/bin/activate)
pip install -r requirements-dev.txt
python media_tools.py
```
You also need `yt-dlp` and `ffmpeg` on your PATH (see [docs/INSTALL.md](docs/INSTALL.md)).

## Before you open a pull request
```bash
ruff check .
pytest
```
- Keep changes focused; one feature or fix per pull request.
- Add or update tests for new logic (see `tests/`). The tests never touch the network —
  `yt-dlp` and `ffmpeg` are replaced by fakes.
- Never build shell command strings. Always pass an **argument list** to `subprocess`
  and put user-provided links after `--`.
- Update `CHANGELOG.md` (the *Unreleased* section) and the docs if behaviour changes.
- UI text is English; Arabic file names and titles must keep working (don't strip Unicode).

## Releasing (maintainers)
1. Update `__version__` in `media_tools.py` and `CHANGELOG.md`.
2. Tag and push: `git tag v1.0.1 && git push origin v1.0.1`.
3. The *Release* workflow builds Windows, Linux and macOS apps, publishes SHA-256 checksums
   and build-provenance attestations.
