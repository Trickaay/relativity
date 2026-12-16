"""Launch the Relativity gravity sandbox.

    python showcase/run.py                     # 16,384 bodies, scene 1
    python showcase/run.py --scene 3 --n 32768
    python showcase/run.py --help

Needs pygame-ce, PySDL3 and numpy, and a real window (SDL3_GPU is not created
under a dummy video driver). The physics and render shaders are prebuilt in
showcase/compiled/, so no shader toolchain is needed to run it.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("SDL_CHECK_VERSION", "0")     # PySDL3: skip its PyPI version probe

from galaxy_sandbox.app import main  # noqa: E402

if __name__ == "__main__":
    main()
