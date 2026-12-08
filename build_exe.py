"""Backward-compatible entry point for the cross-platform build script."""
from build import main


if __name__ == "__main__":
    raise SystemExit(main())

