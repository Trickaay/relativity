"""Compute pipelines and dispatch.

Pipelines are cached per (shader, stage, bindings) on the device, so switching
back to a scene that has already been visited compiles nothing.
"""

from __future__ import annotations

import ctypes

import sdl3

from .errors import ShaderBuildError
from .shaders import resolve


def compute_pipeline(dev, shader: str, *, num_readwrite_storage_buffers: int = 2,
                     num_uniform_buffers: int = 1, threadcount=(64, 1, 1),
                     num_readonly_storage_textures: int = 0,
                     num_readwrite_storage_textures: int = 0):
    key = ("compute", shader, num_readwrite_storage_buffers, num_uniform_buffers,
           tuple(threadcount), num_readonly_storage_textures,
           num_readwrite_storage_textures)
    if key in dev._pipelines:
        return dev._pipelines[key]

    path = resolve(shader, dev.capabilities)
    code = path.read_bytes()
    buffer = (ctypes.c_ubyte * len(code)).from_buffer_copy(code)
    dev._keepalive.append(buffer)

    info = sdl3.SDL_GPUComputePipelineCreateInfo(
        code_size=len(code), code=ctypes.cast(buffer, sdl3.LP_c_ubyte),
        entrypoint=dev.capabilities.entrypoint.encode(),
        format=(sdl3.SDL_GPU_SHADERFORMAT_SPIRV
                if dev.capabilities.shader_format == "SPIRV"
                else sdl3.SDL_GPU_SHADERFORMAT_MSL),
        num_samplers=0,
        num_readonly_storage_textures=num_readonly_storage_textures,
        num_readonly_storage_buffers=0,
        num_readwrite_storage_textures=num_readwrite_storage_textures,
        num_readwrite_storage_buffers=num_readwrite_storage_buffers,
        num_uniform_buffers=num_uniform_buffers,
        threadcount_x=threadcount[0], threadcount_y=threadcount[1],
        threadcount_z=threadcount[2], props=0)
    pipeline = sdl3.SDL_CreateGPUComputePipeline(dev.device, ctypes.byref(info))
    if not pipeline:
        raise ShaderBuildError(
            f"compute pipeline {shader} rejected: {sdl3.SDL_GetError()}")
    dev.pipeline_creations += 1
    dev._pipelines[key] = dev.ledger.acquire("compute_pipeline", pipeline)
    return dev._pipelines[key]


def dispatch(dev, pipeline, group_counts, *, storage_buffers=(), uniform_bytes=None):
    """One compute pass. Storage buffers bind in the order given: slot i is
    ``[[buffer(1+i)]]`` in MSL, with the uniform at ``[[buffer(0)]]``."""
    cmd = sdl3.SDL_AcquireGPUCommandBuffer(dev.device)
    if not cmd:
        raise RuntimeError(sdl3.SDL_GetError())

    buffers = list(storage_buffers)
    bindings = (sdl3.SDL_GPUStorageBufferReadWriteBinding * max(len(buffers), 1))(
        *(sdl3.SDL_GPUStorageBufferReadWriteBinding(buffer=b, cycle=False)
          for b in buffers))
    compute = sdl3.SDL_BeginGPUComputePass(
        cmd, None, 0, bindings if buffers else None, len(buffers))
    try:
        sdl3.SDL_BindGPUComputePipeline(compute, pipeline)
        if uniform_bytes is not None:
            raw = (ctypes.c_ubyte * len(uniform_bytes)).from_buffer_copy(uniform_bytes)
            sdl3.SDL_PushGPUComputeUniformData(
                cmd, 0, ctypes.cast(raw, ctypes.c_void_p), len(uniform_bytes))
        sdl3.SDL_DispatchGPUCompute(compute, *group_counts)
    finally:
        sdl3.SDL_EndGPUComputePass(compute)
    if not sdl3.SDL_SubmitGPUCommandBuffer(cmd):
        raise RuntimeError(sdl3.SDL_GetError())
    dev.wait_idle()
