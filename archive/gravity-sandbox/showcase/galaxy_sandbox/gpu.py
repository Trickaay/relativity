"""GPU simulation and rendering on top of the vendored ``pygame_sdl3gpu`` device.

The bridge supplies the device lifecycle (backend probe, resource ledger,
idempotent close). Its own offscreen RGBA8 target and transfer buffer are created
by the bridge but not used here: the renderer below draws into its own B8G8R8A8
target, whose bytes pygame can show without a per-pixel conversion. This module
adds what the showcase needs and the bridge deliberately does not have:

* compute pipelines with read-only *and* read-write storage buffers, built from
  the compiled ``.rfrk`` kernels and their reflection (``compiled/kernels.json``);
* storage buffers that both compute and the vertex stage can read, so sprites are
  pulled straight from the simulation state (the stars' positions are not sent
  to the CPU to be drawn);
* an HDR float target, additive sprites, trails, a two-level bloom and a
  composite pass.

Every frame is one command buffer: physics passes, render passes, then two
downloads (the final image, and the LENS_SLOTS reserved bodies so the CPU can
place the lensing overlay on the next frame). While unpaused, the app also
downloads the whole state every 20 frames for the energy readout.
"""

from __future__ import annotations

import ctypes
import json
import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import sdl3

COMPILED = Path(__file__).resolve().parent.parent / "compiled"
HDR_FORMAT = sdl3.SDL_GPU_TEXTUREFORMAT_R16G16B16A16_FLOAT
# The final image is written as B8G8R8A8: its bytes are already in the order of a
# little-endian XRGB8888 window surface, so pygame blits it without a per-pixel
# conversion (that conversion cost more than the whole GPU frame at 1600x900).
OUT_FORMAT = sdl3.SDL_GPU_TEXTUREFORMAT_B8G8R8A8_UNORM
BUF_PTR = ctypes.POINTER(sdl3.SDL_GPUBuffer)
LENS_SLOTS = 8          # bodies [0, LENS_SLOTS) are downloaded each frame


class GPUFrameError(RuntimeError):
    """An SDL_GPU call in the frame path failed."""


def _check(ok, what: str):
    if not ok:
        raise GPUFrameError(f"{what}: {sdl3.SDL_GetError()}")
    return ok


def _submit(dev, record, what: str) -> None:
    """Acquire a command buffer, let ``record(cmd)`` fill it, submit, wait.

    If recording raises, the command buffer is cancelled rather than left
    acquired (an unsubmitted buffer would outlive the error into device close).
    """
    cmd = _check(sdl3.SDL_AcquireGPUCommandBuffer(dev.device), "acquire command buffer")
    try:
        record(cmd)
    except BaseException:
        sdl3.SDL_CancelGPUCommandBuffer(cmd)
        raise
    _check(sdl3.SDL_SubmitGPUCommandBuffer(cmd), f"submit {what}")
    dev.wait_idle()


def _copy_pass(cmd):
    return _check(sdl3.SDL_BeginGPUCopyPass(cmd), "begin copy pass")


def _bytes_ptr(data: bytes):
    raw = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    return raw, ctypes.cast(raw, ctypes.c_void_p)


def _buffer_array(buffers):
    return (BUF_PTR * len(buffers))(*buffers)


# --------------------------------------------------------------------- shaders

def _load_spirv(name: str) -> bytes:
    path = COMPILED / name
    if not path.is_file():
        raise FileNotFoundError(f"compiled asset missing: {path} (run showcase/build_kernels.py)")
    return path.read_bytes()


def _make_shader(dev, name: str, stage, *, samplers=0, storage_buffers=0, uniforms=0):
    code = _load_spirv(name)
    raw = (ctypes.c_ubyte * len(code)).from_buffer_copy(code)
    dev._keepalive.append(raw)
    info = sdl3.SDL_GPUShaderCreateInfo(
        code_size=len(code), code=ctypes.cast(raw, sdl3.LP_c_ubyte),
        entrypoint=b"main", format=sdl3.SDL_GPU_SHADERFORMAT_SPIRV, stage=stage,
        num_samplers=samplers, num_storage_textures=0,
        num_storage_buffers=storage_buffers, num_uniform_buffers=uniforms, props=0)
    shader = _check(sdl3.SDL_CreateGPUShader(dev.device, ctypes.byref(info)), f"shader {name}")
    return dev.ledger.acquire("shader", shader)


def _blend(kind: str):
    if kind == "add":
        return sdl3.SDL_GPUColorTargetBlendState(
            src_color_blendfactor=sdl3.SDL_GPU_BLENDFACTOR_ONE,
            dst_color_blendfactor=sdl3.SDL_GPU_BLENDFACTOR_ONE,
            color_blend_op=sdl3.SDL_GPU_BLENDOP_ADD,
            src_alpha_blendfactor=sdl3.SDL_GPU_BLENDFACTOR_ONE,
            dst_alpha_blendfactor=sdl3.SDL_GPU_BLENDFACTOR_ONE,
            alpha_blend_op=sdl3.SDL_GPU_BLENDOP_ADD, enable_blend=True)
    if kind == "fade":
        return sdl3.SDL_GPUColorTargetBlendState(
            src_color_blendfactor=sdl3.SDL_GPU_BLENDFACTOR_ZERO,
            dst_color_blendfactor=sdl3.SDL_GPU_BLENDFACTOR_ONE_MINUS_SRC_ALPHA,
            color_blend_op=sdl3.SDL_GPU_BLENDOP_ADD,
            src_alpha_blendfactor=sdl3.SDL_GPU_BLENDFACTOR_ZERO,
            dst_alpha_blendfactor=sdl3.SDL_GPU_BLENDFACTOR_ONE,
            alpha_blend_op=sdl3.SDL_GPU_BLENDOP_ADD, enable_blend=True)
    return sdl3.SDL_GPUColorTargetBlendState()


def _graphics_pipeline(dev, vert, frag, fmt, blend: str):
    color = sdl3.SDL_GPUColorTargetDescription(format=fmt, blend_state=_blend(blend))
    target = sdl3.SDL_GPUGraphicsPipelineTargetInfo(
        color_target_descriptions=ctypes.pointer(color), num_color_targets=1,
        depth_stencil_format=0, has_depth_stencil_target=False)
    info = sdl3.SDL_GPUGraphicsPipelineCreateInfo(
        vertex_shader=vert, fragment_shader=frag,
        vertex_input_state=sdl3.SDL_GPUVertexInputState(),
        primitive_type=sdl3.SDL_GPU_PRIMITIVETYPE_TRIANGLELIST,
        rasterizer_state=sdl3.SDL_GPURasterizerState(
            fill_mode=sdl3.SDL_GPU_FILLMODE_FILL, cull_mode=sdl3.SDL_GPU_CULLMODE_NONE,
            front_face=sdl3.SDL_GPU_FRONTFACE_COUNTER_CLOCKWISE),
        multisample_state=sdl3.SDL_GPUMultisampleState(sample_count=sdl3.SDL_GPU_SAMPLECOUNT_1),
        depth_stencil_state=sdl3.SDL_GPUDepthStencilState(),
        target_info=target, props=0)
    pipe = _check(sdl3.SDL_CreateGPUGraphicsPipeline(dev.device, ctypes.byref(info)),
                  "graphics pipeline")
    return dev.ledger.acquire("graphics_pipeline", pipe)


def _texture(dev, w, h, fmt, usage):
    info = sdl3.SDL_GPUTextureCreateInfo(
        type=sdl3.SDL_GPU_TEXTURETYPE_2D, format=fmt, usage=usage, width=w, height=h,
        layer_count_or_depth=1, num_levels=1, sample_count=sdl3.SDL_GPU_SAMPLECOUNT_1, props=0)
    tex = _check(sdl3.SDL_CreateGPUTexture(dev.device, ctypes.byref(info)), "texture")
    return dev.ledger.acquire("texture", tex)


def _transfer(dev, nbytes, usage):
    info = sdl3.SDL_GPUTransferBufferCreateInfo(usage=usage, size=nbytes, props=0)
    t = _check(sdl3.SDL_CreateGPUTransferBuffer(dev.device, ctypes.byref(info)), "transfer buffer")
    return dev.ledger.acquire("transfer", t)


def _map_copy(dev, transfer, nbytes) -> bytes:
    pointer = _check(sdl3.SDL_MapGPUTransferBuffer(dev.device, transfer, False), "map")
    try:
        return ctypes.string_at(pointer, nbytes)
    finally:
        sdl3.SDL_UnmapGPUTransferBuffer(dev.device, transfer)


# ------------------------------------------------------------------ simulation

@dataclass
class Kernel:
    pipeline: object
    readonly: list
    readwrite: list
    fmt: str
    size: int
    threads: int


class GravitySim:
    """The compiled ``gravity.rfrk`` kernels and the three state buffers."""

    def __init__(self, dev, capacity: int):
        self.dev = dev
        self.buffers = {}
        self._make_buffers(capacity)
        reflection = json.loads((COMPILED / "kernels.json").read_text(encoding="utf-8"))
        self.kernels = {name: self._kernel(name, refl) for name, refl in reflection.items()}
        missing = {"accel", "kick", "drift"} - set(self.kernels)
        if missing:
            raise FileNotFoundError(f"compiled kernels missing: {sorted(missing)}")

    def _make_buffers(self, capacity: int) -> None:
        self.capacity = int(capacity)
        usage = (sdl3.SDL_GPU_BUFFERUSAGE_COMPUTE_STORAGE_READ
                 | sdl3.SDL_GPU_BUFFERUSAGE_COMPUTE_STORAGE_WRITE
                 | sdl3.SDL_GPU_BUFFERUSAGE_GRAPHICS_STORAGE_READ)
        for name in ("bodies", "vel", "acc"):
            info = sdl3.SDL_GPUBufferCreateInfo(usage=usage, size=self.capacity * 16, props=0)
            buf = _check(sdl3.SDL_CreateGPUBuffer(self.dev.device, ctypes.byref(info)), name)
            self.buffers[name] = self.dev.ledger.acquire("buffer", buf)

    def release_buffers(self) -> None:
        self.dev.wait_idle()
        for name, buf in list(self.buffers.items()):
            sdl3.SDL_ReleaseGPUBuffer(self.dev.device, buf)
            self.dev.ledger.release("buffer", buf)
        self.buffers.clear()

    def realloc(self, capacity: int) -> "GravitySim":
        """New state buffers at a new capacity; the compiled pipelines are kept."""
        self.release_buffers()
        self._make_buffers(capacity)
        return self

    def _kernel(self, name: str, refl: dict) -> Kernel:
        code = _load_spirv(f"{name}.spv")
        raw = (ctypes.c_ubyte * len(code)).from_buffer_copy(code)
        self.dev._keepalive.append(raw)
        tx, ty, tz = refl["threadcount"]
        info = sdl3.SDL_GPUComputePipelineCreateInfo(
            code_size=len(code), code=ctypes.cast(raw, sdl3.LP_c_ubyte), entrypoint=b"main",
            format=sdl3.SDL_GPU_SHADERFORMAT_SPIRV, num_samplers=0,
            num_readonly_storage_textures=0,
            num_readonly_storage_buffers=len(refl["readonly_storage_buffers"]),
            num_readwrite_storage_textures=0,
            num_readwrite_storage_buffers=len(refl["readwrite_storage_buffers"]),
            num_uniform_buffers=1, threadcount_x=tx, threadcount_y=ty, threadcount_z=tz, props=0)
        pipe = _check(sdl3.SDL_CreateGPUComputePipeline(self.dev.device, ctypes.byref(info)),
                      f"compute pipeline {name}")
        return Kernel(self.dev.ledger.acquire("compute_pipeline", pipe),
                      refl["readonly_storage_buffers"], refl["readwrite_storage_buffers"],
                      refl["uniform_format"], refl["uniform_size"], tx)

    # -- recording

    def record(self, cmd, name: str, n: int, *params) -> None:
        k = self.kernels[name]
        rw = [sdl3.SDL_GPUStorageBufferReadWriteBinding(buffer=self.buffers[b], cycle=False)
              for b in k.readwrite]
        rw_arr = (sdl3.SDL_GPUStorageBufferReadWriteBinding * len(rw))(*rw)
        compute = _check(sdl3.SDL_BeginGPUComputePass(cmd, None, 0, rw_arr, len(rw)),
                         f"compute pass {name}")
        try:
            sdl3.SDL_BindGPUComputePipeline(compute, k.pipeline)
            if k.readonly:
                ro = _buffer_array([self.buffers[b] for b in k.readonly])
                sdl3.SDL_BindGPUComputeStorageBuffers(compute, 0, ro, len(k.readonly))
            data = struct.pack(k.fmt, int(n), *params).ljust(k.size, b"\0")
            raw, ptr = _bytes_ptr(data)
            sdl3.SDL_PushGPUComputeUniformData(cmd, 0, ptr, len(data))
            sdl3.SDL_DispatchGPUCompute(compute, (int(n) + k.threads - 1) // k.threads, 1, 1)
        finally:
            sdl3.SDL_EndGPUComputePass(compute)

    def record_steps(self, cmd, n, dt, eps2, g, steps: int) -> None:
        """Kick-drift-kick leapfrog. ``acc`` must hold forces at the current positions."""
        for _ in range(int(steps)):
            self.record(cmd, "kick", n, 0.5 * dt)
            self.record(cmd, "drift", n, dt)
            self.record(cmd, "accel", n, eps2, g)
            self.record(cmd, "kick", n, 0.5 * dt)

    # -- host <-> device

    def upload(self, offset_index: int, bodies: np.ndarray, vel: np.ndarray,
               acc: np.ndarray | None = None) -> None:
        """Write rows ``[offset_index, offset_index + len)`` of the state buffers."""
        parts = [("bodies", bodies), ("vel", vel)] + ([("acc", acc)] if acc is not None else [])
        for name, rows in parts:
            data = np.ascontiguousarray(rows, dtype=np.float32).reshape(-1, 4).tobytes()
            if offset_index * 16 + len(data) > self.capacity * 16:
                raise ValueError("upload past buffer capacity")
            t = _transfer(self.dev, len(data), sdl3.SDL_GPU_TRANSFERBUFFERUSAGE_UPLOAD)
            try:
                ptr = _check(sdl3.SDL_MapGPUTransferBuffer(self.dev.device, t, False), "map")
                ctypes.memmove(ptr, data, len(data))
                sdl3.SDL_UnmapGPUTransferBuffer(self.dev.device, t)
                src = sdl3.SDL_GPUTransferBufferLocation(transfer_buffer=t, offset=0)
                dst = sdl3.SDL_GPUBufferRegion(buffer=self.buffers[name],
                                               offset=offset_index * 16, size=len(data))

                def record(cmd, src=src, dst=dst):
                    copy = _copy_pass(cmd)
                    sdl3.SDL_UploadToGPUBuffer(copy, ctypes.byref(src), ctypes.byref(dst), False)
                    sdl3.SDL_EndGPUCopyPass(copy)

                _submit(self.dev, record, "upload")
            finally:
                sdl3.SDL_ReleaseGPUTransferBuffer(self.dev.device, t)
                self.dev.ledger.release("transfer", t)

    def prime(self, n, eps2, g) -> None:
        """Compute forces at the uploaded positions (the leapfrog's first half-kick needs them)."""
        _submit(self.dev, lambda cmd: self.record(cmd, "accel", n, eps2, g), "prime")

    def run(self, kernel: str, n: int, *params) -> None:
        _submit(self.dev, lambda cmd: self.record(cmd, kernel, n, *params), kernel)

    def download(self, names=("bodies", "vel", "acc"), count: int | None = None) -> dict:
        count = self.capacity if count is None else int(count)
        nbytes = count * 16
        out = {}
        for name in names:
            t = _transfer(self.dev, nbytes, sdl3.SDL_GPU_TRANSFERBUFFERUSAGE_DOWNLOAD)
            try:
                src = sdl3.SDL_GPUBufferRegion(buffer=self.buffers[name], offset=0, size=nbytes)
                dst = sdl3.SDL_GPUTransferBufferLocation(transfer_buffer=t, offset=0)

                def record(cmd, src=src, dst=dst):
                    copy = _copy_pass(cmd)
                    sdl3.SDL_DownloadFromGPUBuffer(copy, ctypes.byref(src), ctypes.byref(dst))
                    sdl3.SDL_EndGPUCopyPass(copy)

                _submit(self.dev, record, "download")
                out[name] = np.frombuffer(_map_copy(self.dev, t, nbytes), np.float32).reshape(count, 4).copy()
            finally:
                sdl3.SDL_ReleaseGPUTransferBuffer(self.dev.device, t)
                self.dev.ledger.release("transfer", t)
        return out


# -------------------------------------------------------------------- renderer

@dataclass
class FrameStyle:
    view_proj: np.ndarray
    inv_view_proj: np.ndarray
    cam_pos: np.ndarray
    proj_scale: float
    color_mode: int = 0
    brightness: float = 1.0
    show_dark: bool = False
    star_radius: float = 0.02
    speed_scale: float = 1.0
    time: float = 0.0
    exposure: float = 1.0
    bloom: float = 0.8
    vignette: float = 0.6
    sky_stars: float = 1.0
    sky_nebula: float = 1.0
    trails: float = 0.0          # 0 = clear each frame, else the per-frame fade (0..1)
    min_px: float = 2.4
    max_px: float = 48.0
    lenses: tuple = ()           # ((x px, y px, theta_E px, shadow px), ...)


class Renderer:
    """HDR sprites -> bloom -> composite into this renderer's own B8G8R8A8 target, read back."""

    def __init__(self, dev):
        self.dev = dev
        V, F = sdl3.SDL_GPU_SHADERSTAGE_VERTEX, sdl3.SDL_GPU_SHADERSTAGE_FRAGMENT
        full = _make_shader(dev, "fullscreen_vert.spv", V)
        stars_v = _make_shader(dev, "stars_vert.spv", V, storage_buffers=2, uniforms=1)
        stars_f = _make_shader(dev, "stars_frag.spv", F)
        fade_f = _make_shader(dev, "fade_frag.spv", F, uniforms=1)
        bright_f = _make_shader(dev, "bright_frag.spv", F, samplers=1, uniforms=1)
        blur_f = _make_shader(dev, "blur_frag.spv", F, samplers=1, uniforms=1)
        comp_f = _make_shader(dev, "composite_frag.spv", F, samplers=3, uniforms=1)
        self.p_stars = _graphics_pipeline(dev, stars_v, stars_f, HDR_FORMAT, "add")
        self.p_fade = _graphics_pipeline(dev, full, fade_f, HDR_FORMAT, "fade")
        self.p_bright = _graphics_pipeline(dev, full, bright_f, HDR_FORMAT, "none")
        self.p_blur = _graphics_pipeline(dev, full, blur_f, HDR_FORMAT, "none")
        self.p_comp = _graphics_pipeline(dev, full, comp_f, OUT_FORMAT, "none")
        sinfo = sdl3.SDL_GPUSamplerCreateInfo(
            min_filter=sdl3.SDL_GPU_FILTER_LINEAR, mag_filter=sdl3.SDL_GPU_FILTER_LINEAR,
            mipmap_mode=sdl3.SDL_GPU_SAMPLERMIPMAPMODE_NEAREST,
            address_mode_u=sdl3.SDL_GPU_SAMPLERADDRESSMODE_CLAMP_TO_EDGE,
            address_mode_v=sdl3.SDL_GPU_SAMPLERADDRESSMODE_CLAMP_TO_EDGE,
            address_mode_w=sdl3.SDL_GPU_SAMPLERADDRESSMODE_CLAMP_TO_EDGE)
        self.sampler = _check(sdl3.SDL_CreateGPUSampler(dev.device, ctypes.byref(sinfo)), "sampler")
        self.lens_transfer = _transfer(dev, LENS_SLOTS * 16, sdl3.SDL_GPU_TRANSFERBUFFERUSAGE_DOWNLOAD)
        self._targets = None
        self._make_targets()
        self.trail_valid = False

    def _make_targets(self):
        """Create every size-dependent target; assign them only once all exist."""
        dev = self.dev
        usage = sdl3.SDL_GPU_TEXTUREUSAGE_COLOR_TARGET | sdl3.SDL_GPU_TEXTUREUSAGE_SAMPLER
        w, h = dev.width, dev.height
        qw, qh = max(w // 4, 1), max(h // 4, 1)
        ew, eh = max(w // 8, 1), max(h // 8, 1)
        targets = {
            "hdr": (_texture(dev, w, h, HDR_FORMAT, usage), w, h),
            "q0": (_texture(dev, qw, qh, HDR_FORMAT, usage), qw, qh),
            "q1": (_texture(dev, qw, qh, HDR_FORMAT, usage), qw, qh),
            "e0": (_texture(dev, ew, eh, HDR_FORMAT, usage), ew, eh),
            "e1": (_texture(dev, ew, eh, HDR_FORMAT, usage), ew, eh),
            "out": (_texture(dev, w, h, OUT_FORMAT, sdl3.SDL_GPU_TEXTUREUSAGE_COLOR_TARGET), w, h),
        }
        out_transfer = _transfer(dev, w * h * 4, sdl3.SDL_GPU_TRANSFERBUFFERUSAGE_DOWNLOAD)
        self._targets, self.out_transfer = targets, out_transfer
        self.trail_valid = self._trail_next = False

    def _release_targets(self, targets, out_transfer):
        for tex, _, _ in (targets or {}).values():
            sdl3.SDL_ReleaseGPUTexture(self.dev.device, tex)
            self.dev.ledger.release("texture", tex)
        if out_transfer is not None:
            sdl3.SDL_ReleaseGPUTransferBuffer(self.dev.device, out_transfer)
            self.dev.ledger.release("transfer", out_transfer)

    def resize(self, w, h) -> bool:
        if not self.dev.resize(w, h):
            return False
        # Build the new targets first: if that fails, the old ones are still
        # intact and owned (no half-built renderer, no handle released twice).
        old = (self._targets, self.out_transfer)
        self._make_targets()
        self._release_targets(*old)
        return True

    def close(self):
        """Release what the ledger's releasers do not cover (the sampler)."""
        if self.sampler:
            sdl3.SDL_ReleaseGPUSampler(self.dev.device, self.sampler)
            self.sampler = None

    # -- passes

    def _pass(self, cmd, tex, load_clear: bool):
        target = sdl3.SDL_GPUColorTargetInfo(
            texture=tex, mip_level=0, layer_or_depth_plane=0,
            clear_color=sdl3.SDL_FColor(r=0.0, g=0.0, b=0.0, a=1.0),
            load_op=sdl3.SDL_GPU_LOADOP_CLEAR if load_clear else sdl3.SDL_GPU_LOADOP_LOAD,
            store_op=sdl3.SDL_GPU_STOREOP_STORE)
        return _check(sdl3.SDL_BeginGPURenderPass(cmd, ctypes.byref(target), 1, None), "render pass")

    def _fullscreen(self, cmd, pipeline, out_tex, sources, uniform: bytes, clear=True):
        rp = self._pass(cmd, out_tex, clear)
        try:
            sdl3.SDL_BindGPUGraphicsPipeline(rp, pipeline)
            if sources:
                binds = (sdl3.SDL_GPUTextureSamplerBinding * len(sources))(
                    *(sdl3.SDL_GPUTextureSamplerBinding(texture=t, sampler=self.sampler)
                      for t in sources))
                sdl3.SDL_BindGPUFragmentSamplers(rp, 0, binds, len(sources))
            raw, ptr = _bytes_ptr(uniform)
            sdl3.SDL_PushGPUFragmentUniformData(cmd, 0, ptr, len(uniform))
            sdl3.SDL_DrawGPUPrimitives(rp, 3, 1, 0, 0)
        finally:
            sdl3.SDL_EndGPURenderPass(rp)

    def record_frame(self, cmd, sim: GravitySim, n: int, s: FrameStyle) -> None:
        T = self._targets
        hdr, w, h = T["hdr"]
        trails = s.trails > 0.0 and self.trail_valid

        if trails:
            self._fullscreen(cmd, self.p_fade, hdr, (), struct.pack("<4f", s.trails, 0, 0, 0),
                             clear=False)
        rp = self._pass(cmd, hdr, load_clear=not trails)
        try:
            sdl3.SDL_BindGPUGraphicsPipeline(rp, self.p_stars)
            bufs = _buffer_array([sim.buffers["bodies"], sim.buffers["vel"]])
            sdl3.SDL_BindGPUVertexStorageBuffers(rp, 0, bufs, 2)
            u = (s.view_proj.T.astype(np.float32).tobytes()
                 + struct.pack("<4f", *s.cam_pos[:3], s.proj_scale)
                 + struct.pack("<4f", w, h, s.min_px, s.max_px)
                 + struct.pack("<4f", s.color_mode, s.brightness, 1.0 if s.show_dark else 0.0,
                               s.star_radius)
                 + struct.pack("<4f", s.speed_scale, s.time, 0, 0))
            raw, ptr = _bytes_ptr(u)
            sdl3.SDL_PushGPUVertexUniformData(cmd, 0, ptr, len(u))
            sdl3.SDL_DrawGPUPrimitives(rp, 6, int(n), 0, 0)
        finally:
            sdl3.SDL_EndGPURenderPass(rp)
        self._trail_next = s.trails > 0.0     # becomes trail_valid once submitted

        q0, qw, qh = T["q0"]
        q1, _, _ = T["q1"]
        e0, ew, eh = T["e0"]
        e1, _, _ = T["e1"]
        # A q0 pixel spans r = w/qw HDR texels (4 when w divides by 4). Taps at
        # +-r/4 texels each average a bilinear 2x2, so the 4 taps cover the
        # whole footprint; in uv that offset is (r/4)/w = 0.25/qw.
        self._fullscreen(cmd, self.p_bright, q0, (hdr,),
                         struct.pack("<4f", 1.0, 0.6, 0.25 / qw, 0.25 / qh))
        self._fullscreen(cmd, self.p_blur, q1, (q0,), struct.pack("<4f", 1.0 / qw, 0, 0, 0))
        self._fullscreen(cmd, self.p_blur, q0, (q1,), struct.pack("<4f", 0, 1.0 / qh, 0, 0))
        self._fullscreen(cmd, self.p_blur, e0, (q0,), struct.pack("<4f", 1.0 / ew, 0, 0, 0))
        self._fullscreen(cmd, self.p_blur, e1, (e0,), struct.pack("<4f", 0, 1.0 / eh, 0, 0))

        lenses = list(s.lenses)[:8]
        lens_data = b"".join(struct.pack("<4f", *L) for L in lenses).ljust(8 * 16, b"\0")
        cu = (s.inv_view_proj.T.astype(np.float32).tobytes()
              + struct.pack("<4f", s.exposure, s.bloom, s.vignette, s.time)
              + struct.pack("<4f", s.sky_stars, s.sky_nebula, 1.5, float(len(lenses)))
              + struct.pack("<4f", w, h, 1.0 / w, 1.0 / h)
              + lens_data)
        self._fullscreen(cmd, self.p_comp, T["out"][0], (hdr, q0, e1), cu)

    def record_readback(self, cmd, sim: GravitySim) -> None:
        dev = self.dev
        copy = _copy_pass(cmd)
        src = sdl3.SDL_GPUTextureRegion(texture=self._targets["out"][0], mip_level=0, layer=0,
                                        x=0, y=0, z=0, w=dev.width, h=dev.height, d=1)
        dst = sdl3.SDL_GPUTextureTransferInfo(transfer_buffer=self.out_transfer, offset=0,
                                              pixels_per_row=dev.width, rows_per_layer=dev.height)
        sdl3.SDL_DownloadFromGPUTexture(copy, ctypes.byref(src), ctypes.byref(dst))
        bsrc = sdl3.SDL_GPUBufferRegion(buffer=sim.buffers["bodies"], offset=0, size=LENS_SLOTS * 16)
        bdst = sdl3.SDL_GPUTransferBufferLocation(transfer_buffer=self.lens_transfer, offset=0)
        sdl3.SDL_DownloadFromGPUBuffer(copy, ctypes.byref(bsrc), ctypes.byref(bdst))
        sdl3.SDL_EndGPUCopyPass(copy)

    def read_results(self):
        dev = self.dev
        pixels = _map_copy(dev, self.out_transfer, dev.width * dev.height * 4)
        lens = np.frombuffer(_map_copy(dev, self.lens_transfer, LENS_SLOTS * 16),
                             np.float32).reshape(LENS_SLOTS, 4).copy()
        return pixels, lens


def frame(dev, sim: GravitySim, renderer: Renderer, *, n, dt, eps2, g, steps,
          style: FrameStyle):
    """Record and submit one frame; returns (BGRA bytes, first LENS_SLOTS bodies)."""
    def record(cmd):
        if steps:
            sim.record_steps(cmd, n, dt, eps2, g, steps)
        renderer.record_frame(cmd, sim, n, style)
        renderer.record_readback(cmd, sim)

    _submit(dev, record, "frame")
    renderer.trail_valid = renderer._trail_next
    return renderer.read_results()
