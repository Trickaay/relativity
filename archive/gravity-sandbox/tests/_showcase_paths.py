"""Shared locations for the showcase tests (showcase/ is not a package on sys.path)."""
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SHOWCASE = REPO / "showcase"
RUNTIME_SRC = Path(os.environ.get(
    "RELATIVITY_RUNTIME_SRC",
    REPO.parent / "Research" / "visilang-umbrella-staging" / "packages" / "relativity-runtime" / "src"))

# PySDL3 otherwise asks PyPI for a newer version on import (run.py does the same).
os.environ.setdefault("SDL_CHECK_VERSION", "0")

if str(SHOWCASE) not in sys.path:
    sys.path.insert(0, str(SHOWCASE))


def runtime_available() -> bool:
    return (RUNTIME_SRC / "relativity_kernel_dsl" / "sdk.py").is_file()
