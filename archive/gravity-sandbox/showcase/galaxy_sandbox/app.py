"""Relativity gravity sandbox - the pygame-ce application.

pygame-ce owns the window, input, HUD and main loop. SDL3_GPU (through the
vendored ``pygame_sdl3gpu`` device plus ``gpu.py``) runs the physics kernels
compiled from ``kernels/gravity.rfrk`` and renders the image, which comes back to
pygame as one readback per frame.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import threading
import time
from pathlib import Path

import numpy as np
import pygame

from pygame_sdl3gpu import GPUDevice

from . import audit, gpu, presets
from .presets import HOLE, LENS_SLOTS, SPARE, SPARE_TAIL, STAR

HERE = Path(__file__).resolve().parent.parent
KERNEL_FILE = HERE / "kernels" / "gravity.rfrk"
MANIFEST_FILE = HERE / "compiled" / "BUILD_MANIFEST.json"
DEFAULT_RUNTIME_SRC = (HERE.parent.parent / "Research" / "visilang-umbrella-staging" / "packages"
                       / "relativity-runtime" / "src")
N_LEVELS = (4096, 8192, 16384, 32768, 65536)
SPEEDS = ((1, 0.25), (1, 0.5), (1, 1.0), (2, 1.0), (3, 1.0), (4, 1.0), (6, 1.0), (8, 1.0))
COLOR_MODES = ("natural", "speed", "doppler")

CYAN = (34, 211, 238)
ORANGE = (251, 146, 60)
DIM = (120, 130, 150)
TEXT = (220, 226, 236)
PANEL = (8, 10, 16, 178)
HAIR = (40, 46, 62)


# ---------------------------------------------------------------- camera

class OrbitCamera:
    def __init__(self, distance=20.0, yaw=0.3, pitch=0.7, fov_deg=45.0):
        self.target = np.zeros(3)
        self.distance, self.yaw, self.pitch = distance, yaw, pitch
        self.fov = math.radians(fov_deg)
        self.near, self.far = 0.02, 4000.0

    def eye(self):
        cp = math.cos(self.pitch)
        return self.target + self.distance * np.array(
            [cp * math.cos(self.yaw), cp * math.sin(self.yaw), math.sin(self.pitch)])

    def view(self):
        eye = self.eye()
        f = self.target - eye
        f /= np.linalg.norm(f)
        up = np.array([0.0, 0.0, 1.0])
        s = np.cross(f, up)
        s /= max(np.linalg.norm(s), 1e-9)
        u = np.cross(s, f)
        m = np.eye(4)
        m[0, :3], m[1, :3], m[2, :3] = s, u, -f
        m[:3, 3] = -m[:3, :3] @ eye
        return m

    def proj(self, aspect):
        f = 1.0 / math.tan(self.fov / 2)
        n, fa = self.near, self.far
        return np.array([[f / aspect, 0, 0, 0], [0, f, 0, 0],
                         [0, 0, fa / (n - fa), n * fa / (n - fa)], [0, 0, -1, 0]])

    def matrices(self, w, h):
        vp = self.proj(w / h) @ self.view()
        return vp, np.linalg.inv(vp), 1.0 / math.tan(self.fov / 2)

    def ray(self, mx, my, w, h):
        _, inv, _ = self.matrices(w, h)
        ndc = np.array([2 * mx / w - 1, 1 - 2 * my / h])
        a = inv @ np.array([*ndc, 0.0, 1.0])
        b = inv @ np.array([*ndc, 1.0, 1.0])
        a, b = a[:3] / a[3], b[:3] / b[3]
        d = b - a
        return a, d / np.linalg.norm(d)

    def pick_plane(self, mx, my, w, h):
        """Point under the cursor on the plane through the target facing the camera."""
        origin, d = self.ray(mx, my, w, h)
        n = self.eye() - self.target
        n /= np.linalg.norm(n)
        denom = d @ n
        if abs(denom) < 1e-6:
            return self.target.copy()
        return origin + d * ((self.target - origin) @ n / denom)

    def project(self, p, w, h):
        vp, _, _ = self.matrices(w, h)
        c = vp @ np.array([*p, 1.0])
        if c[3] <= 1e-4:
            return None
        return ((c[0] / c[3] + 1) * 0.5 * w, (1 - c[1] / c[3]) * 0.5 * h, c[3])


# ------------------------------------------------------------------- app

class Sandbox:
    def __init__(self, args):
        self.args = args
        pygame.init()
        flags = pygame.RESIZABLE if not args.screenshot else 0
        self.screen = pygame.display.set_mode(args.size, flags)
        pygame.display.set_caption("Relativity // Gravity Sandbox")
        self.w, self.h = args.size
        self.font = pygame.font.SysFont("consolas,cascadiamono,menlo,dejavusansmono", 15)
        self.small = pygame.font.SysFont("consolas,cascadiamono,menlo,dejavusansmono", 13)
        self.big = pygame.font.SysFont("consolas,cascadiamono,menlo,dejavusansmono", 22, bold=True)
        self.dev = GPUDevice(self.w, self.h)
        if self.dev.capabilities.shader_format != "SPIRV":
            label = self.dev.capabilities.label
            self.dev.close()
            raise SystemExit(f"this showcase ships SPIR-V shaders only; the GPU backend here is {label}")
        self.renderer = gpu.Renderer(self.dev)
        self.sim = None
        self.audit_sim = None
        self.n_level = N_LEVELS.index(args.n) if args.n in N_LEVELS else 2
        self.scene_index = args.scene - 1
        self.manifest = json.loads(MANIFEST_FILE.read_text(encoding="utf-8"))
        self.kernel_text = self._kernel_excerpt()
        self.stale = self._stale_assets()
        self.runtime_src = Path(os.environ.get("RELATIVITY_RUNTIME_SRC", DEFAULT_RUNTIME_SRC))
        self.audit_modules = None
        self.audit_state = "idle"
        self.audit_result = None
        self.audit_error = ""
        self.color_mode = 0
        self.trails = False
        self.bloom = True
        self.lensing = True
        self.show_dark = False
        self.show_kernel = False
        self.show_hud = not args.clean
        self.auto_orbit = args.auto_orbit
        self.paused = False
        self.direction = 1.0
        self.message, self.message_until = "", 0.0
        self.spawn_mass = 0.15
        self.tail_cursor = 0
        self.drag = None
        self.frame_times = []
        self._panels = {}
        self.load_scene()

    # -- scene management

    def _kernel_excerpt(self):
        lines = KERNEL_FILE.read_text(encoding="utf-8").splitlines()
        start = next(i for i, l in enumerate(lines) if l.startswith("kernel accel"))
        end = next(i for i, l in enumerate(lines) if l.startswith("kernel kick"))
        return [l for l in lines[start:end] if l.strip()]

    def _stale_assets(self):
        """Names of kernel inputs/outputs whose bytes differ from BUILD_MANIFEST.json."""
        pairs = [("kernels/gravity.rfrk", self.manifest["inputs"]), ("compiled/accel.spv", None)]
        stale = []
        for rel, table in pairs:
            digest = hashlib.sha256((HERE / rel).read_bytes()).hexdigest()
            expected = (table or self.manifest["outputs"]).get(rel if table else Path(rel).name)
            if digest != expected:
                stale.append(rel)
        return stale

    def load_scene(self):
        n = N_LEVELS[self.n_level]
        self.scene = presets.SCENES[self.scene_index](n)
        sc = self.scene
        if self.sim is None:
            self.sim = gpu.GravitySim(self.dev, sc.n)
        elif self.sim.capacity != sc.n:
            self.sim.realloc(sc.n)
        self.kinds = np.floor(sc.vel[:, 3]).astype(int)
        self.sim.upload(0, sc.bodies, sc.vel, np.zeros_like(sc.bodies))
        self.eps2 = sc.eps * sc.eps
        self.sim.prime(sc.n, self.eps2, 1.0)
        self.cam = OrbitCamera(**sc.camera)
        self.speed = SPEEDS.index((sc.steps_per_frame, 1.0))
        self.sim_time = 0.0
        self.direction = 1.0
        self.tail_cursor = 0
        self.lens_bodies = sc.bodies[:LENS_SLOTS].copy()
        self.energy0 = None
        self.energy = None
        self.renderer.trail_valid = False
        self.measure_energy()
        self.energy0 = self.energy
        self.flash(f"{sc.name}  -  {sc.n:,} bodies")

    def flash(self, text, seconds=2.5):
        self.message, self.message_until = text, time.perf_counter() + seconds

    # -- diagnostics

    def measure_energy(self):
        st = self.sim.download()
        b, v, a = (st[k].astype(np.float64) for k in ("bodies", "vel", "acc"))
        m = b[:, 3]
        live = m > 0
        ke = 0.5 * (m * (v[:, :3] ** 2).sum(1))[live].sum()
        # acc.w is the potential from all other bodies; halve the pair sum.
        pe = 0.5 * (m * a[:, 3])[live].sum()
        e = ke + pe
        com = (b[live, :3] * m[live, None]).sum(0) / m[live].sum()
        self.energy = dict(E=e, K=ke, W=pe, virial=2 * ke / abs(pe) if pe else 0.0, com=com,
                           mass=m[live].sum())
        self.last_state = st

    def start_audit(self):
        if self.audit_state == "running":
            return
        try:
            if self.audit_modules is None:
                self.audit_modules = audit.load_runtime(self.runtime_src)
        except ImportError as exc:
            self.audit_state, self.audit_error = "unavailable", str(exc)
            self.flash("VisiLang runtime not found: set RELATIVITY_RUNTIME_SRC", 4)
            return
        st = self.sim.download(("bodies", "vel"))
        idx = audit.choose_sample(st["bodies"], st["vel"])
        sample_b = st["bodies"][idx]
        if self.audit_sim is None:
            self.audit_sim = gpu.GravitySim(self.dev, audit.SAMPLE)
        pad = np.zeros((audit.SAMPLE, 4), np.float32)
        pad[:len(idx)] = sample_b
        self.audit_sim.upload(0, pad, np.zeros_like(pad))
        self.audit_sim.run("accel", len(idx), self.eps2, 1.0)
        gpu_acc = self.audit_sim.download(("acc",))["acc"][:len(idx), :3]
        pos, mass = sample_b[:, :3].astype(np.float64), sample_b[:, 3].astype(np.float64)
        self.audit_state = "running"
        eps = math.sqrt(self.eps2)

        def work():
            try:
                self.audit_result = audit.compare(self.audit_modules, pos, mass, gpu_acc, eps, 1.0)
                self.audit_state = "done"
            except Exception as exc:  # surfaced in the HUD, not swallowed
                self.audit_state, self.audit_error = "failed", f"{type(exc).__name__}: {exc}"

        threading.Thread(target=work, daemon=True).start()

    # -- spawning

    def spawn(self, start_world, end_world, cluster: bool):
        velocity = (end_world - start_world) * 0.35
        st = self.lens_bodies
        if not cluster:
            free = [k for k in range(LENS_SLOTS)
                    if self.kinds[k] == SPARE or (st[k, 3] == 0 and self.kinds[k] != HOLE)]
            if not free:
                self.flash("all black-hole slots in use")
                return
            k = free[0]
            self.sim.upload(k, np.array([[*start_world, self.spawn_mass]]),
                            np.array([[*velocity, HOLE + 0.5]]))
            self.kinds[k] = HOLE
            self.flash(f"black hole  m={self.spawn_mass:.2f}")
        else:
            count = 48
            if self.tail_cursor + count > SPARE_TAIL:
                self.flash("spare slots used up (R resets)")
                return
            base = self.scene.n - SPARE_TAIL + self.tail_cursor
            rng = np.random.default_rng(self.tail_cursor + 17)
            r = 0.25 * (rng.uniform(0, 1, count) ** (-2 / 3) - 1) ** -0.5
            d = rng.normal(size=(count, 3))
            d /= np.linalg.norm(d, axis=1, keepdims=True)
            pos = start_world + d * np.minimum(r, 1.2)[:, None]
            bodies = np.column_stack([pos, np.full(count, 0.06 / count)])
            vel = np.column_stack([velocity + rng.normal(0, 0.05, (count, 3)),
                                   STAR + rng.uniform(0.5, 0.99, count)])
            self.sim.upload(base, bodies, vel)
            self.kinds[base:base + count] = STAR
            self.tail_cursor += count
            self.flash("star cluster")
        self.sim.prime(self.scene.n, self.eps2, 1.0)
        self.energy0 = None
        self.measure_energy()
        self.energy0 = self.energy

    def predict(self, start_world, end_world, steps=260):
        """Rough trajectory preview: the holes held fixed, all other mass lumped at its
        centre of mass, semi-implicit Euler at 4 dt (in the current time direction)."""
        if self.energy is None:
            return []
        lens = self.lens_bodies
        src = [(lens[k, :3].astype(float), float(lens[k, 3])) for k in range(LENS_SLOTS)
               if self.kinds[k] == HOLE and lens[k, 3] > 0]
        rest = self.energy["mass"] - sum(m for _, m in src)
        if rest > 0:
            src.append((self.energy["com"], rest))
        p, v = start_world.astype(float), (end_world - start_world) * 0.35
        dt = self.scene.dt * 4 * self.direction
        out = []
        eps2 = max(self.eps2, 0.05)
        for _ in range(steps):
            a = sum(((q - p) * m / ((q - p) @ (q - p) + eps2) ** 1.5 for q, m in src), np.zeros(3))
            v = v + a * dt
            p = p + v * dt
            out.append(p.copy())
        return out

    # -- input

    def handle(self, ev):
        if ev.type == pygame.QUIT:
            return False
        if ev.type == pygame.VIDEORESIZE:
            self.w, self.h = max(ev.w, 320), max(ev.h, 200)
            self.renderer.resize(self.w, self.h)
        elif ev.type == pygame.KEYDOWN:
            return self.key(ev)
        elif ev.type == pygame.MOUSEBUTTONDOWN:
            mods = pygame.key.get_mods()
            if ev.button == 1 and mods & (pygame.KMOD_SHIFT | pygame.KMOD_CTRL):
                start = self.cam.pick_plane(*ev.pos, self.w, self.h)
                self.drag = dict(kind="spawn", cluster=bool(mods & pygame.KMOD_CTRL),
                                 start=start, start_px=ev.pos, pos=ev.pos)
            elif ev.button in (1, 3):
                self.drag = dict(kind="orbit" if ev.button == 1 else "pan", last=ev.pos)
            elif ev.button == 4:
                self.cam.distance *= 0.9
            elif ev.button == 5:
                self.cam.distance /= 0.9
        elif ev.type == pygame.MOUSEBUTTONUP and self.drag:
            if self.drag["kind"] == "spawn":
                end = self.cam.pick_plane(*ev.pos, self.w, self.h)
                self.spawn(self.drag["start"], end, self.drag["cluster"])
            self.drag = None
        elif ev.type == pygame.MOUSEMOTION and self.drag:
            if self.drag["kind"] == "spawn":
                self.drag["pos"] = ev.pos
            else:
                dx, dy = ev.pos[0] - self.drag["last"][0], ev.pos[1] - self.drag["last"][1]
                self.drag["last"] = ev.pos
                if self.drag["kind"] == "orbit":
                    self.cam.yaw -= dx * 0.006
                    self.cam.pitch = float(np.clip(self.cam.pitch + dy * 0.006, -1.5, 1.5))
                else:
                    view = self.cam.view()
                    scale = self.cam.distance * 0.0016
                    self.cam.target += (-view[0, :3] * dx + view[1, :3] * dy) * scale
        return True

    def key(self, ev):
        k = ev.key
        if k == pygame.K_ESCAPE:
            return False
        if pygame.K_1 <= k <= pygame.K_6:
            self.scene_index = k - pygame.K_1
            self.load_scene()
        elif k == pygame.K_r:
            self.load_scene()
        elif k == pygame.K_SPACE:
            self.paused = not self.paused
        elif k == pygame.K_PERIOD:
            self.speed = min(self.speed + 1, len(SPEEDS) - 1)
        elif k == pygame.K_COMMA:
            self.speed = max(self.speed - 1, 0)
        elif k == pygame.K_MINUS and not (ev.mod & pygame.KMOD_SHIFT):
            self.direction *= -1
            self.flash("time reversed" if self.direction < 0 else "time forward")
        elif k in (pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS):
            if self.n_level < len(N_LEVELS) - 1:
                self.n_level += 1
                self.load_scene()
        elif k in (pygame.K_LEFTBRACKET, pygame.K_KP_MINUS):
            if self.n_level > 0:
                self.n_level -= 1
                self.load_scene()
        elif k == pygame.K_c:
            self.color_mode = (self.color_mode + 1) % len(COLOR_MODES)
            self.flash(f"colour: {COLOR_MODES[self.color_mode]}")
        elif k == pygame.K_t:
            self.trails = not self.trails
        elif k == pygame.K_b:
            self.bloom = not self.bloom
        elif k == pygame.K_l:
            self.lensing = not self.lensing
        elif k == pygame.K_d:
            self.show_dark = not self.show_dark
        elif k == pygame.K_k:
            self.show_kernel = not self.show_kernel
        elif k == pygame.K_h:
            self.show_hud = not self.show_hud
        elif k == pygame.K_o:
            self.auto_orbit = not self.auto_orbit
        elif k == pygame.K_f and self.energy is not None:
            self.cam.target = self.energy["com"].copy()
        elif k == pygame.K_a:
            self.start_audit()
        elif k == pygame.K_q:
            self.spawn_mass = max(self.spawn_mass / 1.5, 0.01)
        elif k == pygame.K_e:
            self.spawn_mass = min(self.spawn_mass * 1.5, 5.0)
        elif k == pygame.K_p:
            self.save_screenshot()
        return True

    def save_screenshot(self, path=None):
        path = Path(path or f"relativity_sandbox_{int(time.time())}.png")
        pygame.image.save(self.screen, str(path))
        self.flash(f"saved {path.name}")
        return path

    # -- frame

    def lenses(self, vp_scale):
        if not self.lensing:
            return ()
        out = []
        for k in range(LENS_SLOTS):
            if self.kinds[k] != HOLE or self.lens_bodies[k, 3] <= 0:
                continue
            pr = self.cam.project(self.lens_bodies[k, :3], self.w, self.h)
            if pr is None:
                continue
            x, y, depth = pr
            theta_world = 1.1 * self.scene.lens_strength * math.sqrt(float(self.lens_bodies[k, 3]))
            theta_px = theta_world * vp_scale / depth * self.h * 0.5
            theta_px = min(theta_px, 0.25 * self.h)
            out.append((x, y, theta_px, 0.42 * theta_px))
        return tuple(out)

    def step(self, dt_wall):
        sc = self.scene
        if self.auto_orbit and not self.drag:
            self.cam.yaw += 0.06 * dt_wall
        steps, mult = SPEEDS[self.speed]
        steps = 0 if self.paused else steps
        dt = sc.dt * mult * self.direction
        vp, inv, pscale = self.cam.matrices(self.w, self.h)
        style = gpu.FrameStyle(
            view_proj=vp, inv_view_proj=inv, cam_pos=self.cam.eye(), proj_scale=pscale,
            color_mode=self.color_mode, show_dark=self.show_dark,
            star_radius=sc.star_radius * 1.7, speed_scale=sc.speed_scale, time=self.sim_time,
            exposure=1.5, bloom=1.0 if self.bloom else 0.0, brightness=0.085, sky_nebula=0.45, sky_stars=0.8,
            trails=0.12 if self.trails else 0.0, lenses=self.lenses(pscale))
        pixels, lens = gpu.frame(self.dev, self.sim, self.renderer, n=sc.n, dt=dt,
                                 eps2=self.eps2, g=1.0, steps=steps, style=style)
        self.lens_bodies = lens
        self.sim_time += dt * steps
        return pixels

    # -- HUD

    def panel(self, rect):
        key = rect.size
        surf = self._panels.get(key)
        if surf is None:
            surf = pygame.Surface(rect.size, pygame.SRCALPHA)
            surf.fill(PANEL)
            pygame.draw.rect(surf, HAIR, surf.get_rect(), 1)
            pygame.draw.line(surf, CYAN, (0, 0), (min(28, rect.w), 0), 2)
            self._panels[key] = surf.convert_alpha()
            surf = self._panels[key]
        self.screen.blit(surf, rect.topleft)

    def text(self, s, pos, color=TEXT, font=None):
        img = (font or self.font).render(s, True, color)
        self.screen.blit(img, pos)
        return img.get_height()

    def draw_hud(self, fps):
        sc = self.scene
        x, y = 16, 14
        self.panel(pygame.Rect(x - 8, y - 6, 470, 92))
        self.text("RELATIVITY // GRAVITY SANDBOX", (x, y), ORANGE, self.big)
        self.text(sc.name, (x, y + 30), CYAN)
        words, line, ly = sc.blurb.split(), "", y + 50
        for w_ in words:
            if self.small.size(line + " " + w_)[0] > 450:
                self.text(line, (x, ly), DIM, self.small)
                line, ly = w_, ly + 16
            else:
                line = (line + " " + w_).strip()
        self.text(line, (x, ly), DIM, self.small)

        e = self.energy or {}
        drift = (e["E"] - self.energy0["E"]) / abs(self.energy0["E"]) if self.energy0 and e else 0.0
        steps, mult = SPEEDS[self.speed]
        steps = 0 if self.paused else steps
        rows = [
            ("backend", self.dev.capabilities.label),
            ("bodies", f"{sc.n:,}  ({int((self.kinds != SPARE).sum()):,} live)"),
            ("fps", f"{fps:5.1f}"),
            ("sim time", f"{self.sim_time:8.2f}  {'PAUSED' if self.paused else ''}"
                         f"{' REVERSED' if self.direction < 0 else ''}"),
            ("speed", f"{steps * mult * sc.dt * fps * self.direction:+.3f} t/s  ({steps} step x {mult:g} dt)"),
            ("energy drift", f"{drift:+.2e}"),
            ("virial 2K/|W|", f"{e.get('virial', 0):.3f}"),
            ("colour", COLOR_MODES[self.color_mode]),
            ("spawn mass", f"{self.spawn_mass:.2f}"),
        ]
        pw = 392
        px0 = self.w - pw - 8
        self.panel(pygame.Rect(px0, 8, pw, 22 + 19 * len(rows)))
        for i, (k, v) in enumerate(rows):
            self.text(k, (px0 + 12, 18 + 19 * i), DIM, self.small)
            self.text(v, (px0 + 128, 17 + 19 * i), TEXT, self.small)

        ay = 30 + 19 * len(rows)
        if self.audit_state != "idle":
            lines = (self.audit_result.lines() if self.audit_state == "done" and self.audit_result
                     else ["VisiLang audit: running TensorIR oracle..."] if self.audit_state == "running"
                     else [f"VisiLang audit {self.audit_state}", self.audit_error[:60]])
            self.panel(pygame.Rect(px0, ay, pw, 14 + 18 * len(lines)))
            for i, line in enumerate(lines):
                self.text(line, (px0 + 12, ay + 8 + 18 * i), ORANGE if i == 0 else TEXT, self.small)

        if self.show_kernel:
            comp = self.manifest["compiler"]
            head = ("kernels/gravity.rfrk  (the physics that is running)" if not self.stale else
                    "STALE: " + ", ".join(self.stale) + " differ from the build; run build_kernels.py")
            lines = [head] + self.kernel_text + [
                "", f"compiled by {comp['package']} {comp['version']} -> GLSL -> SPIR-V",
                f"accel.spv sha256 {self.manifest['outputs']['accel.spv'][:16]}..."
                + ("  (matches loaded file)" if not self.stale else "")]
            ky = 118
            self.panel(pygame.Rect(8, ky, 520, 14 + 17 * len(lines)))
            for i, line in enumerate(lines):
                color = ORANGE if i == 0 else (DIM if line.startswith(("compiled", "accel.spv")) else CYAN)
                self.text(line, (18, ky + 8 + 17 * i), color, self.small)

        lines = self._help_lines()
        top = self.h - 8 - 17 * len(lines)
        self.panel(pygame.Rect(0, top - 2, self.w, self.h - top + 2))
        for i, line in enumerate(lines):
            self.text(line, (10, top + 17 * i), DIM, self.small)

    HELP = ("drag orbit", "rmb pan", "wheel zoom", "shift-drag black hole", "ctrl-drag cluster",
            "q/e hole mass", "1-6 scenes", "r restart", "space pause", ",/. speed", "- reverse",
            "c colour", "t trails", "b bloom", "l lensing", "d dark matter", "k kernel", "a audit",
            "+/[ bodies", "f focus", "o orbit", "p screenshot", "h hud", "esc quit")

    def _help_lines(self):
        """Wrap the key help to the window width (cached per width)."""
        if getattr(self, "_help_cache", (None,))[0] != self.w:
            lines, line = [], ""
            for item in self.HELP:
                trial = f"{line}  {item}" if line else item
                if line and self.small.size(trial)[0] > self.w - 20:
                    lines.append(line)
                    line = item
                else:
                    line = trial
            self._help_cache = (self.w, lines + [line])
        return self._help_cache[1]

    def draw_overlays(self):
        if self.drag and self.drag["kind"] == "spawn":
            end = self.cam.pick_plane(*self.drag["pos"], self.w, self.h)
            pts = [self.cam.project(p, self.w, self.h) for p in self.predict(self.drag["start"], end)]
            pts = [(p[0], p[1]) for p in pts if p is not None]
            if len(pts) > 1:
                pygame.draw.aalines(self.screen, (*ORANGE,), False, pts)
            pygame.draw.line(self.screen, CYAN, self.drag["start_px"], self.drag["pos"], 2)
            pygame.draw.circle(self.screen, CYAN, self.drag["start_px"], 6, 1)
        if self.message and time.perf_counter() < self.message_until:
            img = self.font.render(self.message, True, TEXT)
            r = img.get_rect(center=(self.w // 2, self.h - 76))
            self.panel(r.inflate(24, 12))
            self.screen.blit(img, r)

    # -- main loop

    def run(self):
        clock = pygame.time.Clock()
        frames = 0
        running = True
        last = time.perf_counter()
        try:
            while running:
                for ev in pygame.event.get():
                    if not self.handle(ev):
                        running = False
                now = time.perf_counter()
                dt_wall, last = now - last, now
                pixels = self.step(dt_wall)
                image = pygame.image.frombuffer(pixels, (self.w, self.h), "BGRA")
                self.screen.blit(image, (0, 0))
                frames += 1
                if frames % 20 == 0 and not self.paused:
                    self.measure_energy()
                self.frame_times = (self.frame_times + [dt_wall])[-30:]
                fps = len(self.frame_times) / max(sum(self.frame_times), 1e-6)
                if self.show_hud:
                    self.draw_hud(fps)
                self.draw_overlays()
                pygame.display.flip()
                if self.args.screenshot and frames >= self.args.frames:
                    self.measure_energy()
                    if self.show_hud:
                        self.screen.blit(image, (0, 0))
                        self.draw_hud(fps)
                    self.save_screenshot(self.args.screenshot)
                    running = False
                if not self.args.screenshot:
                    clock.tick(120)
        finally:
            self.close()

    def close(self):
        self.renderer.close()
        self.dev.close()
        pygame.quit()


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Relativity gravity sandbox (pygame-ce + SDL3_GPU)")
    p.add_argument("--size", default="1600x900",
                   type=lambda s: tuple(int(v) for v in s.lower().split("x")))
    p.add_argument("--scene", type=int, default=1, choices=range(1, len(presets.SCENES) + 1))
    p.add_argument("--n", type=int, default=16384, choices=N_LEVELS)
    p.add_argument("--clean", action="store_true", help="start with the HUD hidden")
    p.add_argument("--auto-orbit", action="store_true", help="slowly orbit the camera")
    p.add_argument("--screenshot", help="run --frames frames, save this PNG and exit")
    p.add_argument("--frames", type=int, default=240)
    p.add_argument("--color", type=int, default=0, choices=range(len(COLOR_MODES)))
    p.add_argument("--kernel-panel", action="store_true")
    p.add_argument("--audit", action="store_true", help="run the VisiLang audit at start")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    app = Sandbox(args)
    app.color_mode = args.color
    app.show_kernel = args.kernel_panel
    if args.audit:
        app.start_audit()
    app.run()
