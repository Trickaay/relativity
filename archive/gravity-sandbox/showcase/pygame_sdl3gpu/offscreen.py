"""Offscreen graphics pipelines, rendering and readback.

Presentation is deliberately absent: this renders to an offscreen colour target
and reads it back to CPU pixels, which the host composites however it likes.
There is no swapchain path here, and this module does not open a window.
"""

from __future__ import annotations

import ctypes

import numpy as np
import sdl3

from .errors import ShaderBuildError
from .shaders import load_shader


def create_targets(dev) -> None:
    """Create the colour target and its readback transfer buffer."""
    info = sdl3.SDL_GPUTextureCreateInfo(
        type=sdl3.SDL_GPU_TEXTURETYPE_2D, format=dev.color_format,
        usage=sdl3.SDL_GPU_TEXTUREUSAGE_COLOR_TARGET,
        width=dev.width, height=dev.height, layer_count_or_depth=1,
        num_levels=1, sample_count=sdl3.SDL_GPU_SAMPLECOUNT_1, props=0)
    texture = sdl3.SDL_CreateGPUTexture(dev.device, ctypes.byref(info))
    if not texture:
        raise RuntimeError("colour target: " + sdl3.SDL_GetError())
    dev.color_texture = dev.ledger.acquire("texture", texture)

    tinfo = sdl3.SDL_GPUTransferBufferCreateInfo(
        usage=sdl3.SDL_GPU_TRANSFERBUFFERUSAGE_DOWNLOAD,
        size=dev.width * dev.height * 4, props=0)
    transfer = sdl3.SDL_CreateGPUTransferBuffer(dev.device, ctypes.byref(tinfo))
    if not transfer:
        raise RuntimeError("download buffer: " + sdl3.SDL_GetError())
    dev.transfer_buffer = dev.ledger.acquire("transfer", transfer)


def release_targets(dev) -> None:
    sdl3.SDL_ReleaseGPUTexture(dev.device, dev.color_texture)
    dev.ledger.release("texture", dev.color_texture)
    sdl3.SDL_ReleaseGPUTransferBuffer(dev.device, dev.transfer_buffer)
    dev.ledger.release("transfer", dev.transfer_buffer)


def graphics_pipeline(dev, vert: str, frag: str, *, frag_uniform_buffers: int = 1,
                      frag_samplers: int = 0, frag_storage_buffers: int = 0):
    """Cached: the same shader pair returns the same pipeline."""
    key = ("graphics", vert, frag, frag_uniform_buffers, frag_samplers,
           frag_storage_buffers)
    if key in dev._pipelines:
        return dev._pipelines[key]

    vertex = load_shader(dev, vert, sdl3.SDL_GPU_SHADERSTAGE_VERTEX)
    fragment = load_shader(dev, frag, sdl3.SDL_GPU_SHADERSTAGE_FRAGMENT,
                           num_uniform_buffers=frag_uniform_buffers,
                           num_samplers=frag_samplers,
                           num_storage_buffers=frag_storage_buffers)

    color = sdl3.SDL_GPUColorTargetDescription(
        format=dev.color_format, blend_state=sdl3.SDL_GPUColorTargetBlendState())
    target = sdl3.SDL_GPUGraphicsPipelineTargetInfo(
        color_target_descriptions=ctypes.pointer(color), num_color_targets=1,
        depth_stencil_format=0, has_depth_stencil_target=False)
    info = sdl3.SDL_GPUGraphicsPipelineCreateInfo(
        vertex_shader=vertex, fragment_shader=fragment,
        vertex_input_state=sdl3.SDL_GPUVertexInputState(),   # fullscreen triangle
        primitive_type=sdl3.SDL_GPU_PRIMITIVETYPE_TRIANGLELIST,
        rasterizer_state=sdl3.SDL_GPURasterizerState(
            fill_mode=sdl3.SDL_GPU_FILLMODE_FILL,
            cull_mode=sdl3.SDL_GPU_CULLMODE_NONE,
            front_face=sdl3.SDL_GPU_FRONTFACE_CLOCKWISE),
        multisample_state=sdl3.SDL_GPUMultisampleState(
            sample_count=sdl3.SDL_GPU_SAMPLECOUNT_1),
        depth_stencil_state=sdl3.SDL_GPUDepthStencilState(),
        target_info=target, props=0)
    pipeline = sdl3.SDL_CreateGPUGraphicsPipeline(dev.device, ctypes.byref(info))
    if not pipeline:
        raise ShaderBuildError(
            f"graphics pipeline {vert}+{frag} rejected: {sdl3.SDL_GetError()}")
    dev.pipeline_creations += 1
    dev._pipelines[key] = dev.ledger.acquire("graphics_pipeline", pipeline)
    return dev._pipelines[key]


def render_offscreen(dev, pipeline, *, fragment_uniform_bytes=None) -> np.ndarray:
    """Draw the fullscreen triangle, read the colour target back to CPU."""
    cmd = sdl3.SDL_AcquireGPUCommandBuffer(dev.device)
    if not cmd:
        raise RuntimeError(sdl3.SDL_GetError())

    target = sdl3.SDL_GPUColorTargetInfo(
        texture=dev.color_texture, mip_level=0, layer_or_depth_plane=0,
        clear_color=sdl3.SDL_FColor(r=0.0, g=0.0, b=0.0, a=1.0),
        load_op=sdl3.SDL_GPU_LOADOP_CLEAR, store_op=sdl3.SDL_GPU_STOREOP_STORE)
    render = sdl3.SDL_BeginGPURenderPass(cmd, ctypes.byref(target), 1, None)
    try:
        sdl3.SDL_BindGPUGraphicsPipeline(render, pipeline)
        if fragment_uniform_bytes is not None:
            raw = (ctypes.c_ubyte * len(fragment_uniform_bytes)).from_buffer_copy(
                fragment_uniform_bytes)
            sdl3.SDL_PushGPUFragmentUniformData(
                cmd, 0, ctypes.cast(raw, ctypes.c_void_p),
                len(fragment_uniform_bytes))
        sdl3.SDL_DrawGPUPrimitives(render, 3, 1, 0, 0)
    finally:
        sdl3.SDL_EndGPURenderPass(render)

    copy = sdl3.SDL_BeginGPUCopyPass(cmd)
    source = sdl3.SDL_GPUTextureRegion(
        texture=dev.color_texture, mip_level=0, layer=0, x=0, y=0, z=0,
        w=dev.width, h=dev.height, d=1)
    destination = sdl3.SDL_GPUTextureTransferInfo(
        transfer_buffer=dev.transfer_buffer, offset=0,
        pixels_per_row=dev.width, rows_per_layer=dev.height)
    sdl3.SDL_DownloadFromGPUTexture(copy, ctypes.byref(source),
                                    ctypes.byref(destination))
    sdl3.SDL_EndGPUCopyPass(copy)
    if not sdl3.SDL_SubmitGPUCommandBuffer(cmd):
        raise RuntimeError(sdl3.SDL_GetError())
    dev.wait_idle()

    pointer = sdl3.SDL_MapGPUTransferBuffer(dev.device, dev.transfer_buffer, False)
    if not pointer:
        raise RuntimeError(sdl3.SDL_GetError())
    try:
        nbytes = dev.width * dev.height * 4
        raw = ctypes.cast(pointer, ctypes.POINTER(ctypes.c_ubyte * nbytes)).contents
        return np.frombuffer(bytes(raw), dtype=np.uint8).reshape(
            dev.height, dev.width, 4).copy()
    finally:
        sdl3.SDL_UnmapGPUTransferBuffer(dev.device, dev.transfer_buffer)
