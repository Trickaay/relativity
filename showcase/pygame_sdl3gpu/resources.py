"""GPU buffers and the CPU<->GPU transfer path.

Buffers belong to whoever created them; the ledger keeps the handle so it can be
released. Transfer buffers are created per call and always released in a
``finally`` block — a leaked transfer buffer is the classic slow GPU memory
growth, and it is invisible until it is not.
"""

from __future__ import annotations

import ctypes

import numpy as np
import sdl3

from .errors import GPUError


def create_storage_buffer(dev, nbytes: int):
    info = sdl3.SDL_GPUBufferCreateInfo(
        usage=(sdl3.SDL_GPU_BUFFERUSAGE_COMPUTE_STORAGE_READ
               | sdl3.SDL_GPU_BUFFERUSAGE_COMPUTE_STORAGE_WRITE),
        size=nbytes, props=0)
    buffer = sdl3.SDL_CreateGPUBuffer(dev.device, ctypes.byref(info))
    if not buffer:
        raise RuntimeError("storage buffer: " + sdl3.SDL_GetError())
    return dev.ledger.acquire("buffer", buffer)


def release_storage_buffer(dev, buffer) -> None:
    """Release a buffer, refusing to release the same handle twice.

    A double release reaches ``SDL_ReleaseGPUBuffer`` as a double free and
    corrupts the heap — on Windows that is a process-killing
    ``STATUS_HEAP_CORRUPTION``, not an exception. The ledger knows what is live,
    so the mistake is turned into a clear Python error before any native call.
    """
    if buffer not in dev.ledger.handles.get("buffer", []):
        raise GPUError("refusing to release a buffer that is not live (double release)")
    sdl3.SDL_ReleaseGPUBuffer(dev.device, buffer)
    dev.ledger.release("buffer", buffer)


def upload_buffer_data(dev, buffer, data) -> None:
    raw = np.ascontiguousarray(data).tobytes()
    info = sdl3.SDL_GPUTransferBufferCreateInfo(
        usage=sdl3.SDL_GPU_TRANSFERBUFFERUSAGE_UPLOAD, size=len(raw), props=0)
    transfer = sdl3.SDL_CreateGPUTransferBuffer(dev.device, ctypes.byref(info))
    if not transfer:
        raise RuntimeError("upload buffer: " + sdl3.SDL_GetError())
    dev.ledger.acquire("transfer", transfer)
    try:
        pointer = sdl3.SDL_MapGPUTransferBuffer(dev.device, transfer, False)
        if not pointer:
            raise RuntimeError(sdl3.SDL_GetError())
        try:
            ctypes.memmove(pointer, raw, len(raw))
        finally:
            sdl3.SDL_UnmapGPUTransferBuffer(dev.device, transfer)
        cmd = sdl3.SDL_AcquireGPUCommandBuffer(dev.device)
        copy = sdl3.SDL_BeginGPUCopyPass(cmd)
        source = sdl3.SDL_GPUTransferBufferLocation(transfer_buffer=transfer, offset=0)
        target = sdl3.SDL_GPUBufferRegion(buffer=buffer, offset=0, size=len(raw))
        sdl3.SDL_UploadToGPUBuffer(copy, ctypes.byref(source), ctypes.byref(target), False)
        sdl3.SDL_EndGPUCopyPass(copy)
        if not sdl3.SDL_SubmitGPUCommandBuffer(cmd):
            raise RuntimeError(sdl3.SDL_GetError())
        dev.wait_idle()
    finally:
        sdl3.SDL_ReleaseGPUTransferBuffer(dev.device, transfer)
        dev.ledger.release("transfer", transfer)


def download_buffer(dev, buffer, nbytes: int, dtype=np.float32) -> np.ndarray:
    info = sdl3.SDL_GPUTransferBufferCreateInfo(
        usage=sdl3.SDL_GPU_TRANSFERBUFFERUSAGE_DOWNLOAD, size=nbytes, props=0)
    transfer = sdl3.SDL_CreateGPUTransferBuffer(dev.device, ctypes.byref(info))
    if not transfer:
        raise RuntimeError(sdl3.SDL_GetError())
    dev.ledger.acquire("transfer", transfer)
    try:
        cmd = sdl3.SDL_AcquireGPUCommandBuffer(dev.device)
        copy = sdl3.SDL_BeginGPUCopyPass(cmd)
        source = sdl3.SDL_GPUBufferRegion(buffer=buffer, offset=0, size=nbytes)
        target = sdl3.SDL_GPUTransferBufferLocation(transfer_buffer=transfer, offset=0)
        sdl3.SDL_DownloadFromGPUBuffer(copy, ctypes.byref(source), ctypes.byref(target))
        sdl3.SDL_EndGPUCopyPass(copy)
        if not sdl3.SDL_SubmitGPUCommandBuffer(cmd):
            raise RuntimeError(sdl3.SDL_GetError())
        dev.wait_idle()

        pointer = sdl3.SDL_MapGPUTransferBuffer(dev.device, transfer, False)
        if not pointer:
            raise RuntimeError(sdl3.SDL_GetError())
        try:
            raw = ctypes.cast(pointer, ctypes.POINTER(ctypes.c_ubyte * nbytes)).contents
            return np.frombuffer(bytes(raw), dtype=dtype).copy()
        finally:
            sdl3.SDL_UnmapGPUTransferBuffer(dev.device, transfer)
    finally:
        sdl3.SDL_ReleaseGPUTransferBuffer(dev.device, transfer)
        dev.ledger.release("transfer", transfer)
