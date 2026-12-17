"""The compiled .rfrk kernels on a real SDL3_GPU device.

Skipped under SDL's dummy video driver (conftest.py's default), so a plain
``pytest`` run does not exercise them. Run them with a real driver, e.g. in
PowerShell:

    $env:SDL_VIDEODRIVER='windows'; $env:SHOWCASE_REQUIRE_GPU='1'
    python -m pytest tests/test_showcase_gpu.py

With SHOWCASE_REQUIRE_GPU=1 a missing GPU fails instead of skipping.
"""
import os

import numpy as np
import pytest

import _showcase_paths  # noqa: F401

REQUIRE = os.environ.get("SHOWCASE_REQUIRE_GPU") == "1"


def _unavailable(reason):
    if REQUIRE:
        pytest.fail(f"SHOWCASE_REQUIRE_GPU=1 but {reason}")
    pytest.skip(reason)


@pytest.fixture(scope="module", autouse=True)
def _real_driver():
    if os.environ.get("SDL_VIDEODRIVER") == "dummy":
        _unavailable("SDL3_GPU needs a real video driver (SDL_VIDEODRIVER is 'dummy')")

EPS = 0.05


@pytest.fixture(scope="module")
def device():
    import pygame
    from pygame_sdl3gpu import GPUCapabilityError, GPUDevice
    pygame.init()
    try:
        dev = GPUDevice(320, 180)
    except GPUCapabilityError as exc:
        _unavailable(f"no SDL3_GPU backend: {exc}")
    if dev.capabilities.shader_format != "SPIRV":
        label = dev.capabilities.label
        dev.close()
        _unavailable(f"the showcase ships SPIR-V only; this backend is {label}")
    yield dev
    dev.close()
    assert dev.ledger.live_total == 0, dev.ledger.summary()


def plummer(n, seed=0):
    rng = np.random.default_rng(seed)
    r = (rng.uniform(0.05, 0.95, n) ** (-2 / 3) - 1) ** -0.5
    d = rng.normal(size=(n, 3))
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    pos = d * r[:, None]
    vel = rng.normal(0, 0.3, (n, 3))
    bodies = np.column_stack([pos, np.full(n, 1.0 / n)]).astype(np.float32)
    v = np.column_stack([vel, np.zeros(n)]).astype(np.float32)
    return bodies, v


def reference_accel(bodies):
    b = bodies.astype(np.float64)
    d = b[None, :, :3] - b[:, None, :3]
    r2 = (d * d).sum(-1) + EPS * EPS
    inv = r2 ** -0.5
    acc = (d * (b[None, :, 3] * inv ** 3)[..., None]).sum(1)
    np.fill_diagonal(inv, 0.0)                       # the kernel skips the self term in phi
    phi = -(b[None, :, 3] * inv).sum(1)
    return acc, phi


def make_sim(device, bodies, vel, eps=EPS):
    from galaxy_sandbox import gpu
    sim = gpu.GravitySim(device, len(bodies))
    sim.upload(0, bodies, vel, np.zeros_like(bodies))
    sim.prime(len(bodies), eps * eps, 1.0)
    return sim


def submit_steps(device, sim, n, dt, eps, steps):
    from galaxy_sandbox import gpu
    gpu._submit(device, lambda cmd: sim.record_steps(cmd, n, dt, eps * eps, 1.0, steps), "test steps")


def test_accel_kernel_matches_float64_direct_sum(device):
    bodies, vel = plummer(1000)
    sim = make_sim(device, bodies, vel)
    got = sim.download(("acc",))["acc"].astype(np.float64)
    acc, phi = reference_accel(bodies)
    rel = np.linalg.norm(got[:, :3] - acc, axis=1) / np.linalg.norm(acc, axis=1)
    assert rel.max() < 1e-4
    assert np.abs(got[:, 3] - phi).max() / np.abs(phi).max() < 1e-5
    sim.release_buffers()


def test_kick_drift_kick_matches_numpy_and_keeps_mass_and_kind(device):
    bodies, vel = plummer(512, seed=1)
    vel[:, 3] = 2.25
    sim = make_sim(device, bodies, vel)
    dt = 0.01
    submit_steps(device, sim, len(bodies), dt, EPS, 1)
    st = sim.download()
    a0, _ = reference_accel(bodies)
    v_half = vel[:, :3] + a0 * 0.5 * dt
    x1 = bodies[:, :3] + v_half * dt
    a1, _ = reference_accel(np.column_stack([x1, bodies[:, 3]]))
    v1 = v_half + a1 * 0.5 * dt
    assert np.abs(st["bodies"][:, :3] - x1).max() < 1e-5
    assert np.abs(st["vel"][:, :3] - v1).max() < 1e-4
    assert np.array_equal(st["bodies"][:, 3], bodies[:, 3])
    assert np.array_equal(st["vel"][:, 3], vel[:, 3])
    sim.release_buffers()


def run_steps(device, sim, n, dt, steps):
    submit_steps(device, sim, n, dt, EPS, steps)


def energy(st):
    b, v, a = (st[k].astype(np.float64) for k in ("bodies", "vel", "acc"))
    m = b[:, 3]
    return 0.5 * (m * (v[:, :3] ** 2).sum(1)).sum() + 0.5 * (m * a[:, 3]).sum()


def test_leapfrog_conserves_energy_and_runs_backwards(device):
    bodies, vel = plummer(1024, seed=2)
    sim = make_sim(device, bodies, vel)
    e0 = energy(sim.download())
    run_steps(device, sim, len(bodies), 0.005, 400)
    e1 = energy(sim.download())
    assert abs(e1 - e0) / abs(e0) < 2e-3
    # Leapfrog is time-reversible: the same number of steps with -dt comes back.
    run_steps(device, sim, len(bodies), -0.005, 400)
    back = sim.download(("bodies", "vel"))
    assert np.abs(back["bodies"][:, :3] - bodies[:, :3]).max() < 2e-4
    assert np.abs(back["vel"][:, :3] - vel[:, :3]).max() < 2e-4
    sim.release_buffers()


def test_potential_at_a_heavy_body_keeps_the_light_bodies(device):
    """Holes among ~3800 light bodies, at the scene's own softening: phi at a hole
    must include them all, which float32 loses if the self term -m/eps is summed
    in first."""
    from galaxy_sandbox import presets
    scene = presets.binary_black_holes(4096)
    live = scene.bodies[:, 3] > 0
    bodies, vel = scene.bodies[live], scene.vel[live]
    eps = scene.eps
    sim = make_sim(device, bodies, vel, eps)
    got = sim.download(("acc",))["acc"][:, 3].astype(np.float64)
    b = bodies.astype(np.float64)
    d = b[None, :, :3] - b[:, None, :3]
    inv = ((d * d).sum(-1) + eps * eps) ** -0.5
    np.fill_diagonal(inv, 0.0)
    phi = -(b[None, :, 3] * inv).sum(1)
    holes = np.floor(vel[:, 3]) == presets.HOLE
    assert holes.sum() == 2
    assert np.abs(got[holes] - phi[holes]).max() / np.abs(phi[holes]).max() < 1e-5
    pe_got, pe_ref = 0.5 * (b[:, 3] * got).sum(), 0.5 * (b[:, 3] * phi).sum()
    assert abs(pe_got - pe_ref) / abs(pe_ref) < 1e-5
    sim.release_buffers()


def test_frame_renders_an_image_and_reads_back_lens_slots(device):
    from galaxy_sandbox import gpu, presets
    scene = presets.twin_spirals(4096)
    sim = make_sim(device, scene.bodies, scene.vel, scene.eps)
    a0 = sim.download(("acc",))["acc"][:2, :3].astype(np.float64)
    renderer = gpu.Renderer(device)
    try:
        eye = np.array([0.0, -30.0, 12.0])
        f = -eye / np.linalg.norm(eye)
        s = np.cross(f, [0, 0, 1.0]); s /= np.linalg.norm(s)
        u = np.cross(s, f)
        view = np.eye(4); view[0, :3], view[1, :3], view[2, :3] = s, u, -f
        view[:3, 3] = -view[:3, :3] @ eye
        fy = 1 / np.tan(np.radians(22.5))
        proj = np.array([[fy * 180 / 320, 0, 0, 0], [0, fy, 0, 0],
                         [0, 0, -1.0001, -0.02], [0, 0, -1, 0]])
        vp = proj @ view
        style = gpu.FrameStyle(view_proj=vp, inv_view_proj=np.linalg.inv(vp), cam_pos=eye,
                               proj_scale=fy, brightness=0.2, star_radius=0.06)
        pixels, lens = gpu.frame(device, sim, renderer, n=scene.n, dt=scene.dt,
                                 eps2=scene.eps ** 2, g=1.0, steps=1, style=style)
        image = np.frombuffer(pixels, np.uint8).reshape(180, 320, 4)
        assert image[..., :3].mean() > 2, "frame is black"
        assert image[..., :3].max() > 200, "no bright stars"
        # the first lens slots are the scene's two black holes, moved by one step
        assert np.allclose(lens[:2, 3], scene.bodies[:2, 3])
        dt = scene.dt                                # one KDK step from rest of the state
        moved = scene.bodies[:2, :3] + scene.vel[:2, :3] * dt + 0.5 * a0 * dt * dt
        assert np.abs(lens[:2, :3] - moved).max() < 1e-5
        assert np.abs(lens[:2, :3] - scene.bodies[:2, :3]).max() > 1e-3
    finally:
        renderer.close()
        sim.release_buffers()
