# Security Policy

## Supported versions

Security fixes are applied to the latest source on the `main` branch.

## Reporting a vulnerability

Please **do not** open a public issue for a security problem.
Use GitHub's private reporting: *Security → Report a vulnerability* on this repository.
You will get a reply as soon as possible, and credit in the changelog if you wish.

## What MediaTools does (and does not do)

- MediaTools is a local desktop program. It has **no accounts or telemetry**. Downloads are
  handled by the `yt-dlp` process.
- Source and locally built apps use `yt-dlp`, `ffmpeg`, and `ffprobe` from the Python
  environment or system `PATH`. Processes are started **without a shell**, with arguments
  passed as a list, and links are validated (`http(s)://`, no quotes) and passed after `--`
  so they cannot be read as options.
- The **Add Prefix / Remove Prefix / Rename Files** tabs rename files **in place** inside the
  folder you choose. They never overwrite an existing file, but there is no undo — try them on
  a copy first.

The project provides source code rather than prebuilt application downloads. Build the app
yourself using the instructions in [docs/BUILD.md](docs/BUILD.md).
