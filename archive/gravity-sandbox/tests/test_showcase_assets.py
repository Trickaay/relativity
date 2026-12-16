"""Committed showcase assets: build manifest, vendored bridge, and (when the
VisiLang runtime and glslang are present) a byte-for-byte rebuild."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

import _showcase_paths as paths

COMPILED = paths.SHOWCASE / "compiled"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_manifest_outputs_match_files_on_disk():
    manifest = json.loads((COMPILED / "BUILD_MANIFEST.json").read_text(encoding="utf-8"))
    for name, digest in manifest["outputs"].items():
        assert sha(COMPILED / name) == digest, f"compiled/{name} differs from BUILD_MANIFEST"


def test_manifest_inputs_match_current_sources():
    """Editing gravity.rfrk or a render shader without rebuilding fails here."""
    manifest = json.loads((COMPILED / "BUILD_MANIFEST.json").read_text(encoding="utf-8"))
    for rel, digest in manifest["inputs"].items():
        assert sha(paths.SHOWCASE / rel) == digest, f"{rel} changed since compiled/ was built"


def test_manifest_names_the_visilang_compiler():
    comp = json.loads((COMPILED / "BUILD_MANIFEST.json").read_text(encoding="utf-8"))["compiler"]
    assert comp["package"].startswith("relativity-runtime")
    assert comp["version"].startswith("0.1.0a18")


def test_vendored_bridge_is_byte_identical_to_its_record():
    vend = paths.SHOWCASE / "pygame_sdl3gpu"
    recorded = dict((path, digest) for digest, path in
                    re.findall(r"^([0-9a-f]{64})\s+\*?\./(\S+)$",
                               (vend / "VENDORED.md").read_text(encoding="utf-8"), re.M))
    assert recorded, "VENDORED.md lists no hashes"
    on_disk = {p.relative_to(vend).as_posix() for p in vend.rglob("*")
               if p.is_file() and p.name != "VENDORED.md" and "__pycache__" not in p.parts}
    assert on_disk == set(recorded), "vendored file set changed"
    for rel, digest in recorded.items():
        assert sha(vend / rel) == digest, f"vendored {rel} was edited"


def _glslang():
    for c in (os.environ.get("GLSLANG"), shutil.which("glslangValidator"), shutil.which("glslang")):
        if c:
            return c
    bundled = paths.REPO / ".venv" / "tools" / "glslang" / "bin" / "glslang.exe"
    return str(bundled) if bundled.is_file() else None


@pytest.mark.skipif(not paths.runtime_available() or _glslang() is None,
                    reason="needs the VisiLang runtime source and glslang")
def test_rebuild_reproduces_compiled_assets():
    # A subprocess: the runtime's relativity_kernel_dsl must not meet the
    # repo's own package of the same name that conftest.py put on sys.path.
    result = subprocess.run(
        [sys.executable, "-B", str(paths.SHOWCASE / "build_kernels.py"), "--check",
         "--runtime-src", str(paths.RUNTIME_SRC), "--glslang", _glslang()],
        capture_output=True, text=True, cwd=str(paths.REPO))
    assert result.returncode == 0, result.stdout + result.stderr
