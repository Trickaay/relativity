"""Backend probe and capability report.

The shader-format/driver pair is chosen at run time in a fixed order and the
result is read back from the driver. A device request hardcoded to one shader
format cannot start on another platform, and a label that is not read from the
driver misreports whichever backend was actually selected.
"""

from __future__ import annotations

from dataclasses import dataclass

import sdl3

from .errors import GPUCapabilityError
from .lifecycle import SubsystemOwnership

# Probe order: SPIR-V + Vulkan first (the accepted V04 path), then MSL + Metal.
BACKENDS = (
    ("vulkan", sdl3.SDL_GPU_SHADERFORMAT_SPIRV, "SPIRV", ".spv", "main"),
    ("metal", sdl3.SDL_GPU_SHADERFORMAT_MSL, "MSL", ".msl", "main0"),
)


@dataclass(frozen=True)
class GPUCapabilities:
    backend: str          # "vulkan" | "metal"
    shader_format: str    # "SPIRV" | "MSL"
    shader_ext: str       # ".spv"  | ".msl"
    entrypoint: str       # "main"  | "main0"
    driver: str
    sdl_version: int

    @property
    def label(self) -> str:
        return f"SDL3_GPU / {self.backend.upper()} {self.shader_format}"

    def as_dict(self) -> dict:
        return dict(backend=self.backend, shader_format=self.shader_format,
                    entrypoint=self.entrypoint, driver=self.driver,
                    sdl_version=self.sdl_version, label=self.label)


def open_device(ownership: SubsystemOwnership, prefer: str | None = None,
                strict: bool = False):
    """Create a GPU device and report which backend it actually is.

    ``strict`` with a named backend refuses to substitute another one. Returns
    ``(device, GPUCapabilities)``; raises :class:`GPUCapabilityError` when no
    backend yields a device, after releasing any subsystem it took.
    """
    order = BACKENDS
    if prefer:
        order = (tuple(b for b in BACKENDS if b[0] == prefer)
                 + tuple(b for b in BACKENDS if b[0] != prefer))
        if strict:
            order = tuple(b for b in order if b[0] == prefer)

    ownership.ensure_video()

    errors = []
    for name, fmt, fmt_name, ext, entrypoint in order:
        device = sdl3.SDL_CreateGPUDevice(fmt, True, name.encode())
        if not device:
            errors.append(f"{name}: {sdl3.SDL_GetError()}")
            continue
        driver = sdl3.SDL_GetGPUDeviceDriver(device).decode()
        if driver != name:
            # A device came back, but not on the backend that was asked for.
            # Refuse rather than report a backend we did not get.
            sdl3.SDL_DestroyGPUDevice(device)
            errors.append(f"{name}: driver reported {driver!r}")
            continue
        return device, GPUCapabilities(
            backend=name, shader_format=fmt_name, shader_ext=ext,
            entrypoint=entrypoint, driver=driver, sdl_version=sdl3.SDL_GetVersion())

    ownership.release()
    raise GPUCapabilityError(
        "no supported SDL_GPU backend (tried "
        + ", ".join(b[0] for b in order) + "): " + "; ".join(errors))
