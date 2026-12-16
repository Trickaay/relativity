"""Typed failures for the SDL3_GPU bridge.

Nothing on the shader path may raise a bare ``AssertionError``: every failure a
consumer can hit is one of these, so a caller can distinguish "this machine has
no usable GPU" from "this asset is missing" from "the driver rejected these
bytes" without parsing a message.
"""


class GPUError(RuntimeError):
    """Base class for every failure this bridge raises."""


class GPUCapabilityError(GPUError):
    """No supported SDL_GPU backend is available on this machine."""


class ShaderAssetError(GPUError):
    """A shader asset is missing for the backend that is actually in use."""


class ShaderToolError(GPUError):
    """A required build tool is absent. Names the tool."""


class ShaderBuildError(GPUError):
    """A build tool ran and failed, or the driver rejected the produced bytes."""
