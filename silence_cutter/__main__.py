"""Allow ``python -m silence_cutter``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
