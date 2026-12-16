"""Build the showcase's GPU assets.

Physics: ``kernels/gravity.rfrk`` -> the VisiLang/Relativity compiler from
relativity-runtime 0.1.0a18, a separate runtime that is not part of this
repository and not yet published (``relativity_kernel_dsl.sdk.compile_source``,
target ``glsl``; this repository's own ``src/relativity_kernel_dsl`` has no
``sdk``) -> SDL3 descriptor
layout (``galaxy_sandbox.kernel_layout``) -> glslang -> SPIR-V.

Rendering: the hand-written GLSL in ``shaders/`` -> glslang -> SPIR-V.

Everything lands in ``compiled/`` together with ``BUILD_MANIFEST.json``, which
records the SHA-256 of every input and output and the compiler identity. The
compiled assets are committed, so *running* the showcase needs neither the
compiler nor glslang; only rebuilding does.

    python showcase/build_kernels.py              # build
    python showcase/build_kernels.py --check      # rebuild in memory, compare with compiled/

The compiler is the VisiLang runtime source tree, found from
``--runtime-src``, ``$RELATIVITY_RUNTIME_SRC``, or a default local checkout path.
glslang is found from ``--glslang``, ``$GLSLANG``, PATH, or ``.venv/tools``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
KERNEL_SOURCE = HERE / "kernels" / "gravity.rfrk"
SHADER_DIR = HERE / "shaders"
OUT_DIR = HERE / "compiled"
DEFAULT_RUNTIME_SRC = (REPO.parent / "Research" / "visilang-umbrella-staging" / "packages"
                       / "relativity-runtime" / "src")
RENDER_SHADERS = ("fullscreen.vert", "stars.vert", "stars.frag", "fade.frag",
                  "bright.frag", "blur.frag", "composite.frag")

sys.path.insert(0, str(HERE))
from galaxy_sandbox.kernel_layout import BindingSpec, sdl3_vulkan_layout  # noqa: E402


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def find_glslang(explicit: str | None) -> str:
    for candidate in (explicit, os.environ.get("GLSLANG"), shutil.which("glslangValidator"),
                      shutil.which("glslang")):
        if candidate and Path(candidate).is_file():
            return candidate
    bundled = REPO / ".venv" / "tools" / "glslang" / "bin" / "glslang.exe"
    if bundled.is_file():
        return str(bundled)
    raise SystemExit("glslang not found: pass --glslang, set GLSLANG, or put it on PATH")


def glslang_version(tool: str) -> str:
    out = subprocess.run([tool, "--version"], capture_output=True, text=True).stdout
    return out.splitlines()[0].strip() if out else "unknown"


def compile_spirv(tool: str, source: str, stage: str, label: str) -> bytes:
    with tempfile.TemporaryDirectory(prefix="relativity_showcase_") as tmp:
        src = Path(tmp) / f"shader.{stage}"
        spv = Path(tmp) / "shader.spv"
        src.write_text(source, encoding="utf-8", newline="\n")
        result = subprocess.run([tool, "-V", "--target-env", "vulkan1.0", str(src), "-o", str(spv)],
                                capture_output=True, text=True)
        if result.returncode != 0:
            raise SystemExit(f"glslang failed for {label}:\n{result.stdout}\n{result.stderr}")
        return spv.read_bytes()


def load_compiler(runtime_src: Path):
    if not (runtime_src / "relativity_kernel_dsl" / "sdk.py").is_file():
        raise SystemExit(f"VisiLang runtime source not found at {runtime_src} "
                         "(pass --runtime-src or set RELATIVITY_RUNTIME_SRC)")
    sys.path.insert(0, str(runtime_src))
    from relativity_kernel_dsl import sdk  # the current VisiLang compiler
    return sdk


def runtime_identity(runtime_src: Path) -> dict:
    pyproject = runtime_src.parent / "pyproject.toml"
    version = "unknown"
    if pyproject.is_file():
        for line in pyproject.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("version"):
                version = line.split("=", 1)[1].strip().strip('"')
                break
    sums = runtime_src.parent / "COMPONENT_SHA256SUMS.txt"
    return {
        "package": "relativity-runtime (VisiLang)",
        "version": version,
        "component_digest": sha256(sums.read_bytes()) if sums.is_file() else None,
    }


def build(runtime_src: Path, tool: str) -> dict[str, bytes]:
    """Return {relative output path: bytes}. Pure apart from running the tools."""
    sdk = load_compiler(runtime_src)
    source = KERNEL_SOURCE.read_text(encoding="utf-8")
    artifact = sdk.compile_source(source, source_id="gravity.rfrk")

    outputs: dict[str, bytes] = {}
    reflections = {}
    for shader in artifact.shaders:
        if shader.stage != "compute":
            raise SystemExit(f"unexpected stage {shader.stage!r} for {shader.name}")
        specs = [BindingSpec(b.name, b.binding, b.mode, b.struct_name) for b in shader.bindings]
        params = [(p.name, p.type) for p in shader.uniform_params]
        glsl, refl = sdl3_vulkan_layout(shader.glsl_source, specs, params, name=shader.name)
        refl["threadcount"] = [int(shader.local_size), 1, 1]
        refl["dispatch_param"] = shader.dispatch_param
        outputs[f"{shader.name}.comp"] = glsl.encode("utf-8")
        outputs[f"{shader.name}.spv"] = compile_spirv(tool, glsl, "comp", shader.name)
        reflections[shader.name] = refl
    outputs["kernels.json"] = (json.dumps(reflections, indent=2, sort_keys=True) + "\n").encode()

    for name in RENDER_SHADERS:
        stem, stage = name.rsplit(".", 1)
        text = (SHADER_DIR / name).read_text(encoding="utf-8")
        outputs[f"{stem}_{stage}.spv"] = compile_spirv(tool, text, stage, name)

    manifest = {
        "schema": "relativity-showcase/build-manifest-v1",
        "compiler": runtime_identity(runtime_src),
        "glslang": glslang_version(tool),
        "inputs": {"kernels/gravity.rfrk": sha256(KERNEL_SOURCE.read_bytes()),
                   **{f"shaders/{n}": sha256((SHADER_DIR / n).read_bytes())
                      for n in RENDER_SHADERS}},
        "outputs": {k: sha256(v) for k, v in sorted(outputs.items())},
    }
    outputs["BUILD_MANIFEST.json"] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    return outputs


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--runtime-src", type=Path,
                        default=Path(os.environ.get("RELATIVITY_RUNTIME_SRC", DEFAULT_RUNTIME_SRC)))
    parser.add_argument("--glslang")
    parser.add_argument("--check", action="store_true",
                        help="rebuild in memory and report any difference from compiled/")
    args = parser.parse_args(argv)

    outputs = build(args.runtime_src, find_glslang(args.glslang))
    if args.check:
        stale = [name for name, data in outputs.items()
                 if not (OUT_DIR / name).is_file() or (OUT_DIR / name).read_bytes() != data]
        extra = sorted(p.name for p in OUT_DIR.iterdir() if p.name not in outputs)
        for name in stale:
            print(f"STALE  compiled/{name}")
        for name in extra:
            print(f"EXTRA  compiled/{name}")
        print("compiled/ is up to date" if not (stale or extra) else "compiled/ differs from a rebuild")
        return 1 if (stale or extra) else 0

    OUT_DIR.mkdir(exist_ok=True)
    for name, data in outputs.items():
        (OUT_DIR / name).write_bytes(data)
    print(f"wrote {len(outputs)} files to {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
