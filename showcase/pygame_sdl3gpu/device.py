"""One persistent SDL3_GPU device, shared by every consumer.

The bridge owns exactly one device for the application lifetime and hands it to
whatever wants to draw or compute. A device per scene turns a scene switch into
an allocation/teardown event, and cross-instance interference then surfaces as a
wrong number rather than an exception.

It owns the resources it creates and releases only what it took:
``SDL_InitSubSystem``/``SDL_QuitSubSystem``, never the process-global
``SDL_Quit``. ``close()`` is idempotent.

This module knows nothing about scenes, and does not open a window, pump events
or own a main loop.
"""

from __future__ import annotations

from pathlib import Path

import sdl3

from . import capabilities as _capabilities
from . import compute as _compute
from . import offscreen as _offscreen
from . import resources as _resources
from . import shaders as _shaders
from .errors import (GPUError, GPUCapabilityError, ShaderAssetError,  # noqa: F401
                     ShaderBuildError, ShaderToolError)
from .lifecycle import ResourceLedger, SubsystemOwnership

__all__ = ["GPUDevice", "GPUCapabilities", "GPUError", "GPUCapabilityError",
           "ShaderAssetError", "ShaderBuildError", "ShaderToolError"]


class GPUDevice:
    """A single persistent offscreen SDL3_GPU device."""

    def __init__(self, width: int, height: int, *, prefer: str | None = None,
                 strict: bool = False):
        self.width = int(width)
        self.height = int(height)
        self.ledger = ResourceLedger()
        self.ownership = SubsystemOwnership()
        self._keepalive: list = []
        self._pipelines: dict = {}
        self._closed = False
        self.pipeline_creations = 0
        self.device_creations = 0

        self.device, self.capabilities = _capabilities.open_device(
            self.ownership, prefer, strict)
        # The device is a ledger resource like any other: open_device() returns it
        # rather than acquiring it, so it must be recorded here or close() releases
        # one more handle than it created.
        self.ledger.acquire("device", self.device)
        self.device_creations += 1
        self.color_format = sdl3.SDL_GPU_TEXTUREFORMAT_R8G8B8A8_UNORM
        _offscreen.create_targets(self)

    # ------------------------------------------------------------- shaders

    def shader_path(self, name: str) -> Path:
        """The asset this backend will actually load for ``name``."""
        return _shaders.resolve(name, self.capabilities)

    # ----------------------------------------------------------- pipelines

    def graphics_pipeline(self, vert: str, frag: str, **kwargs):
        return _offscreen.graphics_pipeline(self, vert, frag, **kwargs)

    def compute_pipeline(self, shader: str, **kwargs):
        return _compute.compute_pipeline(self, shader, **kwargs)

    # ----------------------------------------------------------- resources

    def create_storage_buffer(self, nbytes: int):
        return _resources.create_storage_buffer(self, nbytes)

    def release_storage_buffer(self, buffer) -> None:
        _resources.release_storage_buffer(self, buffer)

    def upload_buffer_data(self, buffer, data) -> None:
        _resources.upload_buffer_data(self, buffer, data)

    def download_buffer(self, buffer, nbytes: int, dtype=None):
        import numpy as np
        return _resources.download_buffer(
            self, buffer, nbytes, np.float32 if dtype is None else dtype)

    # --------------------------------------------------------------- work

    def dispatch(self, pipeline, group_counts, **kwargs) -> None:
        _compute.dispatch(self, pipeline, group_counts, **kwargs)

    def render_offscreen(self, pipeline, **kwargs):
        return _offscreen.render_offscreen(self, pipeline, **kwargs)

    def wait_idle(self) -> None:
        sdl3.SDL_WaitForGPUIdle(self.device)

    # -------------------------------------------------------------- resize

    def resize(self, width: int, height: int) -> bool:
        """Recreate the offscreen targets at a new size. Never the device.

        Returns True when the size actually changed. Pipelines are unaffected:
        they are sized to the target format, not to the viewport.
        """
        width, height = int(width), int(height)
        if (width, height) == (self.width, self.height):
            return False
        if width <= 0 or height <= 0:
            raise ValueError(f"invalid resize target: {width}x{height}")
        self.wait_idle()
        _offscreen.release_targets(self)
        self.width, self.height = width, height
        _offscreen.create_targets(self)
        return True

    # --------------------------------------------------------------- close

    _RELEASERS = (
        ("graphics_pipeline", sdl3.SDL_ReleaseGPUGraphicsPipeline),
        ("compute_pipeline", sdl3.SDL_ReleaseGPUComputePipeline),
        ("shader", sdl3.SDL_ReleaseGPUShader),
        ("buffer", sdl3.SDL_ReleaseGPUBuffer),
        ("texture", sdl3.SDL_ReleaseGPUTexture),
        ("transfer", sdl3.SDL_ReleaseGPUTransferBuffer),
    )

    def close(self) -> None:
        """Idempotent. Releases only what this object created."""
        if self._closed:
            return
        self._closed = True
        try:
            sdl3.SDL_WaitForGPUIdle(self.device)
            for kind, releaser in self._RELEASERS:
                for handle in list(self.ledger.handles.get(kind, [])):
                    releaser(self.device, handle)
                    self.ledger.release(kind, handle)
            self._pipelines.clear()
        finally:
            device = self.device
            sdl3.SDL_DestroyGPUDevice(device)
            self.ledger.release("device", device)
            self.ownership.release()
            self._keepalive.clear()

    @property
    def closed(self) -> bool:
        return self._closed

    def summary(self) -> dict:
        return dict(**self.capabilities.as_dict(),
                    device_creations=self.device_creations,
                    pipeline_creations=self.pipeline_creations,
                    size=(self.width, self.height),
                    ledger=self.ledger.summary(),
                    closed=self._closed)


from .capabilities import GPUCapabilities  # noqa: E402  (public re-export)
