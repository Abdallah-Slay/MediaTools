# Security Policy

## Supported versions
Only the latest release receives security fixes.

## Reporting a vulnerability
Please **do not** open a public issue for a security problem.
Use GitHub's private reporting: *Security → Report a vulnerability* on this repository.
You will get a reply as soon as possible, and credit in the changelog if you wish.

## What MediaTools does (and does not do)
- It is a local desktop program. It has **no accounts or telemetry**; downloads use the
  bundled `yt-dlp` process in release builds.
- Release builds prefer bundled `yt-dlp`, `ffmpeg`, and `ffprobe`; source and local builds
  use the tools on `PATH`. They are started **without a shell**, with arguments passed as a
  list, and links are validated (`http(s)://`, no quotes) and passed after `--` so they can
  never be read as options.
- The **Add Prefix / Remove Prefix / Rename Files** tabs rename files **in place** inside
  the folder you choose. They never overwrite an existing file, but there is no undo — try
  them on a copy first.

## Verifying a download
Release builds are produced by GitHub Actions on each target operating system from the
tagged source — not on a personal machine — and every release lists SHA-256 checksums and
build-provenance attestations. To verify the Windows release on PowerShell:

```powershell
Get-FileHash .\MediaTools-windows-x86_64.exe -Algorithm SHA256
```
Compare the result with `SHA256SUMS.txt` attached to the release. On Linux, use
`sha256sum MediaTools-linux-x86_64.deb` (or the matching `.AppImage` / ARM64 asset). On macOS,
use `shasum -a 256 MediaTools-macos-arm64.dmg` or the Intel asset name. With the GitHub CLI
you can also verify an asset, for example:

```sh
gh attestation verify MediaTools-windows-x86_64.exe --repo Abdallah-Slay/MediaTools
```

The Windows release executable is **not code-signed**, so Windows SmartScreen or some
antivirus programs may warn about it (a common false positive for PyInstaller programs).

## Known limitations
- Release builds use bundled helpers before consulting `PATH`. Source/local builds depend on
  the executables on `PATH`; keep those tool locations trusted.
