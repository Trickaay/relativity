"""pygame_sdl3gpu — a small bridge between pygame-ce and SDL3_GPU.

pygame-ce stays the familiar Python window/input/application layer; this package
puts a modern GPU device behind a narrow seam. It knows nothing about any
particular scene, does not open a window, and does not own an event loop.

    from pygame_sdl3gpu import GPUDevice

    gpu = GPUDevice(512, 512)          # one device, for the application lifetime
    pipeline = gpu.graphics_pipeline("fullscreen_triangle", "planet_surface")
    frame = gpu.render_offscreen(pipeline, fragment_uniform_bytes=...)
    gpu.close()                        # idempotent

Presentation is a CPU readback into a surface: there is no swapchain path here.
The backend (Vulkan/SPIR-V or Metal/MSL) is chosen at run time and reported, and
the device fails closed with a typed error rather than falling back to CPU.

The package name is provisional — see the release plan, §4.1.
"""

from .capabilities import GPUCapabilities
from .device import GPUDevice
from .errors import (GPUError, GPUCapabilityError, ShaderAssetError,
                     ShaderBuildError, ShaderToolError)

__version__ = "0.1.0"
__all__ = ["GPUDevice", "GPUCapabilities", "GPUError", "GPUCapabilityError",
           "ShaderAssetError", "ShaderBuildError", "ShaderToolError"]
