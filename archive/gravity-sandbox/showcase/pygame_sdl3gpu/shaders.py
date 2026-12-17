"""Shader asset resolution, tool discovery and shader creation.

Two backends do not share asset names for the compute shaders, and a missing
asset or a missing tool must be a *typed* failure rather than an assertion or a
silent substitution of some other file.
"""

from __future__ import annotations

import ctypes
import shutil
import subprocess
import tempfile
from pathlib import Path

import sdl3

from .errors import ShaderAssetError, ShaderBuildError, ShaderToolError

SHADER_DIR = Path(__file__).resolve().parent / "shaders"

# Tools used only by the optional GLSL->MSL build path. Never required to *run*:
# prebuilt assets ship for both backends.
BUILD_TOOLS = ("glslangValidator", "spirv-cross")

# The SPIR-V variants of the compute shaders carry this suffix, because SDL_GPU's
# SPIR-V convention needs different set numbers from the MSL pair. This is a
# platform-mapping rule, not knowledge of any particular shader.
_VULKAN_SUFFIX = "_vulkan"


def _candidate_names(name: str, capabilities):
    """Asset names to try for a request, most specific first.

    On Metal a ``*_vulkan`` request falls back to the base name: the MSL
    translated from the sets-1/2 Vulkan variant has different buffer bindings and
    is untested on Metal, so substituting it for the proven pair is refused.
    """
    yield name
    if capabilities.backend == "metal" and name.endswith(_VULKAN_SUFFIX):
        yield name[: -len(_VULKAN_SUFFIX)]


def discover_tool(name: str) -> str:
    """Locate a build tool on PATH, or raise naming the tool that is missing."""
    path = shutil.which(name)
    if not path:
        raise ShaderToolError(
            f"required shader build tool not found on PATH: {name} "
            f"(needed only to rebuild shader assets, not to run prebuilt ones)")
    return path


def resolve(name: str, capabilities, shader_dir: Path | None = None) -> Path:
    """Resolve a shader asset for the active backend.

    Raises :class:`ShaderAssetError` when no candidate asset exists. On Metal, a
    missing compute asset falls back to building it from the shipped GLSL, which
    raises :class:`ShaderToolError` when the toolchain is absent — never a silent
    substitute.
    """
    directory = Path(shader_dir) if shader_dir else SHADER_DIR
    candidates = list(_candidate_names(name, capabilities))

    for candidate in candidates:
        path = directory / (candidate + capabilities.shader_ext)
        if path.is_file():
            return path

    if capabilities.backend == "metal":
        for candidate in candidates:
            source = directory / (candidate + ".comp")
            if source.is_file():
                workdir = Path(tempfile.mkdtemp(prefix="sdl3gpu_shader_"))
                return build_glsl_to_msl(source.read_text(encoding="utf-8"),
                                         stage="comp", name=candidate, workdir=workdir)

    raise ShaderAssetError(
        f"shader asset missing for backend {capabilities.backend}: "
        + ", ".join(str(directory / (c + capabilities.shader_ext)) for c in candidates))


def build_glsl_to_msl(source: str, *, stage: str, name: str, workdir: Path) -> Path:
    """GLSL -> SPIR-V -> MSL. Discovers each tool and fails naming the one absent."""
    glslang = discover_tool("glslangValidator")
    spirv_cross = discover_tool("spirv-cross")
    workdir.mkdir(parents=True, exist_ok=True)
    src = workdir / f"{name}.{stage}"
    spv = workdir / f"{name}.spv"
    msl = workdir / f"{name}.msl"
    src.write_text(source, encoding="utf-8")

    result = subprocess.run([glslang, "-V", "--target-env", "vulkan1.1", str(src),
                             "-o", str(spv)], capture_output=True, text=True)
    if result.returncode != 0:
        raise ShaderBuildError(f"glslangValidator failed for {src.name}: "
                               f"{result.stderr.strip()[:200]}")
    result = subprocess.run([spirv_cross, "--msl", str(spv), "--output", str(msl)],
                            capture_output=True, text=True)
    if result.returncode != 0:
        raise ShaderBuildError(f"spirv-cross failed for {spv.name}: "
                               f"{result.stderr.strip()[:200]}")
    return msl


def load_shader(dev, name: str, stage, *, num_uniform_buffers: int = 0,
                num_samplers: int = 0, num_storage_buffers: int = 0):
    """Create an SDL_GPUShader from the resolved asset, typed-failing on rejection."""
    path = resolve(name, dev.capabilities)
    code = path.read_bytes()
    buffer = (ctypes.c_ubyte * len(code)).from_buffer_copy(code)
    dev._keepalive.append(buffer)          # must outlive the SDL call that reads it

    info = sdl3.SDL_GPUShaderCreateInfo(
        code_size=len(code), code=ctypes.cast(buffer, sdl3.LP_c_ubyte),
        entrypoint=dev.capabilities.entrypoint.encode(),
        format=(sdl3.SDL_GPU_SHADERFORMAT_SPIRV
                if dev.capabilities.shader_format == "SPIRV"
                else sdl3.SDL_GPU_SHADERFORMAT_MSL),
        stage=stage, num_samplers=num_samplers, num_storage_textures=0,
        num_storage_buffers=num_storage_buffers,
        num_uniform_buffers=num_uniform_buffers, props=0)
    shader = sdl3.SDL_CreateGPUShader(dev.device, ctypes.byref(info))
    if not shader:
        raise ShaderBuildError(
            f"driver rejected shader {path.name}: {sdl3.SDL_GetError()}")
    return dev.ledger.acquire("shader", shader)
