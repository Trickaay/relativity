"""Initial conditions for the sandbox scenes (plain numpy, no GPU).

Units are G = 1. Every scene returns a :class:`Scene` whose arrays are laid out
exactly like the GPU buffers in ``kernels/gravity.rfrk``:

    bodies[i] = (x, y, z, mass)      vel[i] = (vx, vy, vz, kind + t)

``kind`` selects the sprite style (see ``shaders/stars.vert``) and ``t`` in
[0, 1) is a per-body colour parameter. Physics never reads it.

Slots ``[0, LENS_SLOTS)`` are reserved for black holes: scene black holes come
first and the rest of those slots are massless spares, so a hole spawned at run
time also lands in a slot the lens overlay watches. Spare slots at the end take
other spawned bodies.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

LENS_SLOTS = 8
SPARE_TAIL = 256

STAR, BULGE, GAS, HOLE, PLANET, SPARE, DARK, SUN = range(8)


@dataclass
class Scene:
    name: str
    bodies: np.ndarray            # (capacity, 4) float32
    vel: np.ndarray               # (capacity, 4) float32
    n: int                        # bodies dispatched (capacity)
    dt: float
    eps: float
    steps_per_frame: int
    star_radius: float
    speed_scale: float
    camera: dict = field(default_factory=dict)
    blurb: str = ""
    lens_strength: float = 1.0

    @property
    def counts(self) -> dict:
        kinds = np.floor(self.vel[:, 3]).astype(int)
        names = ("stars", "bulge", "gas", "holes", "planets", "spare", "dark", "suns")
        return {names[k]: int((kinds == k).sum()) for k in range(8) if (kinds == k).any()}


# ----------------------------------------------------------------- helpers

def _rotation(incl_deg: float, node_deg: float) -> np.ndarray:
    i, o = np.radians(incl_deg), np.radians(node_deg)
    rx = np.array([[1, 0, 0], [0, np.cos(i), -np.sin(i)], [0, np.sin(i), np.cos(i)]])
    rz = np.array([[np.cos(o), -np.sin(o), 0], [np.sin(o), np.cos(o), 0], [0, 0, 1]])
    return rz @ rx


def _hernquist_radii(rng, n, a, rmax):
    u = rng.uniform(0, 1, n) * (rmax / (rmax + a)) ** 2
    s = np.sqrt(u)
    return a * s / (1 - s)


def _iso_dirs(rng, n):
    v = rng.normal(size=(n, 3))
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def _vcirc(points, masses, eps, query):
    """Circular speed at |query| from the spherically enclosed mass of the given points."""
    r = np.linalg.norm(points, axis=1)
    order = np.argsort(r)
    rs, cm = r[order], np.cumsum(masses[order])
    rq = np.linalg.norm(query, axis=1)
    m_enc = np.interp(rq, rs, cm, left=0.0)
    return np.sqrt(m_enc * rq * rq / (rq * rq + eps * eps) ** 1.5)


def galaxy(rng, *, n_disk, n_bulge, n_gas, n_dark, m_disk=1.0, m_bulge=0.25, m_dark=3.0,
           m_hole=0.08, r_disk=1.0, eps=0.04, arms=2, pitch_deg=16.0, spin=1.0,
           incl=0.0, node=0.0, center=(0, 0, 0), velocity=(0, 0, 0), sigma=0.10):
    """One spiral galaxy: hole + exponential disk + bulge + gas knots + dark halo.

    Returns (hole_body, hole_vel, bodies, vel) with the hole separated so the
    caller can place it in a lens slot.
    """
    # Disk: exponential surface density (r = -Rd ln(u1 u2)), thin, with a
    # log-spiral overdensity so arms are visible from the first frame.
    r = np.minimum(-r_disk * np.log(rng.uniform(1e-6, 1, n_disk) * rng.uniform(1e-6, 1, n_disk)),
                   6 * r_disk)
    theta = rng.uniform(0, 2 * np.pi, n_disk)
    in_arm = rng.uniform(0, 1, n_disk) < 0.55
    arm_phase = (rng.integers(0, arms, n_disk) * 2 * np.pi / arms)
    spiral = arm_phase + np.log(np.maximum(r, 0.05) / r_disk) / np.tan(np.radians(pitch_deg))
    theta = np.where(in_arm, spiral + rng.normal(0, 0.22, n_disk), theta)
    z = rng.normal(0, 0.04 * r_disk, n_disk)
    disk = np.stack([r * np.cos(theta), r * np.sin(theta), z], 1)
    disk_t = np.where(in_arm, rng.uniform(0.45, 0.99, n_disk), rng.uniform(0.05, 0.6, n_disk))

    # Gas / H-II knots sit on the arms, a little outside the bulge.
    rg = np.clip(rng.gamma(3.0, 0.7 * r_disk, n_gas), 0.6 * r_disk, 5.5 * r_disk)
    pg = (rng.integers(0, arms, n_gas) * 2 * np.pi / arms
          + np.log(rg / r_disk) / np.tan(np.radians(pitch_deg)) + rng.normal(0, 0.12, n_gas))
    gas = np.stack([rg * np.cos(pg), rg * np.sin(pg), rng.normal(0, 0.03 * r_disk, n_gas)], 1)
    gas_t = rng.uniform(0, 0.999, n_gas)

    bulge = _iso_dirs(rng, n_bulge) * _hernquist_radii(rng, n_bulge, 0.25 * r_disk, 3 * r_disk)[:, None]
    bulge[:, 2] *= 0.7
    dark = _iso_dirs(rng, n_dark) * _hernquist_radii(rng, n_dark, 3.0 * r_disk, 18 * r_disk)[:, None]

    m = np.concatenate([np.full(n_disk, m_disk * 0.92 / n_disk), np.full(n_gas, m_disk * 0.08 / max(n_gas, 1)),
                        np.full(n_bulge, m_bulge / max(n_bulge, 1)), np.full(n_dark, m_dark / max(n_dark, 1))])
    pts = np.concatenate([disk, gas, bulge, dark])
    allp = np.concatenate([pts, np.zeros((1, 3))])
    allm = np.concatenate([m, [m_hole]])

    vc = _vcirc(allp, allm, eps, pts)
    # Disk and gas: circular rotation about z, small dispersion.
    nd = n_disk + n_gas
    tang = np.stack([-pts[:nd, 1], pts[:nd, 0], np.zeros(nd)], 1)
    tang /= np.maximum(np.linalg.norm(tang, axis=1, keepdims=True), 1e-9)
    v = np.zeros_like(pts)
    v[:nd] = tang * (vc[:nd, None] * 0.97 * spin) + rng.normal(0, 1, (nd, 3)) * (vc[:nd, None] * np.array([sigma, sigma, 0.4 * sigma]))
    # Spheroids: isotropic, roughly virialised.
    v[nd:] = rng.normal(0, 1, (len(pts) - nd, 3)) * (vc[nd:, None] * 0.55)

    kinds = np.concatenate([STAR + disk_t, GAS + gas_t, BULGE + rng.uniform(0, 0.999, n_bulge),
                            DARK + rng.uniform(0, 0.999, n_dark)])

    rot = _rotation(incl, node)
    pts = pts @ rot.T + np.asarray(center, float)
    v = v @ rot.T + np.asarray(velocity, float)
    bodies = np.column_stack([pts, m]).astype(np.float32)
    vel = np.column_stack([v, kinds]).astype(np.float32)
    hole_b = np.array([*center, m_hole], np.float32)
    hole_v = np.array([*velocity, HOLE + 0.5], np.float32)
    return hole_b, hole_v, bodies, vel


def _assemble(name, holes, groups, *, total, dt, eps, steps, star_radius, speed_scale,
              camera, blurb, lens_strength=1.0, recentre=True):
    """Holes into lens slots, groups after, spares fill the rest up to ``total``."""
    if len(holes) > LENS_SLOTS:
        raise ValueError("more black holes than lens slots")
    bodies = np.zeros((total, 4), np.float32)
    vel = np.zeros((total, 4), np.float32)
    vel[:, 3] = SPARE + 0.5
    for k, (hb, hv) in enumerate(holes):
        bodies[k], vel[k] = hb, hv
    cursor = LENS_SLOTS
    for gb, gv in groups:
        take = min(len(gb), total - SPARE_TAIL - cursor)
        bodies[cursor:cursor + take], vel[cursor:cursor + take] = gb[:take], gv[:take]
        cursor += take
    # Spares sit far away with zero mass: they cost a lane in the force loop, nothing else.
    spare = np.floor(vel[:, 3]) == SPARE
    bodies[spare, :3] = 1e4
    scene = Scene(name, bodies, vel, total, dt, eps, steps, star_radius, speed_scale,
                  camera, blurb, lens_strength)
    if recentre:
        _recentre(scene)
    return scene


def _recentre(scene):
    """Put the centre of mass at rest at the origin, so a scene does not drift
    out of the camera's view (random halo velocities and lattice cuts leave a net
    momentum otherwise)."""
    m = scene.bodies[:, 3].astype(np.float64)
    real = np.floor(scene.vel[:, 3]) != SPARE
    massive = real & (m > 0)
    w = m[massive, None] / m[massive].sum()
    com = (scene.bodies[massive, :3] * w).sum(0)
    vcom = (scene.vel[massive, :3] * w).sum(0)
    # Shift every non-spare body, massless tracers included, by the same amount.
    scene.bodies[real, :3] -= com.astype(np.float32)
    scene.vel[real, :3] -= vcom.astype(np.float32)


# ------------------------------------------------------------------ scenes

def twin_spirals(total=16384, seed=1):
    rng = np.random.default_rng(seed)
    per = (total - LENS_SLOTS - SPARE_TAIL) // 2
    nd, nb, ng = int(per * 0.62), int(per * 0.12), int(per * 0.07)
    nk = per - nd - nb - ng
    h1b, h1v, b1, v1 = galaxy(rng, n_disk=nd, n_bulge=nb, n_gas=ng, n_dark=nk, incl=25, node=10,
                              center=(-7.0, -2.2, 0.0), velocity=(0.42, 0.0, 0.0), spin=1.0)
    h2b, h2v, b2, v2 = galaxy(rng, n_disk=nd, n_bulge=nb, n_gas=ng, n_dark=nk, incl=-55, node=70,
                              center=(7.0, 2.2, 0.8), velocity=(-0.42, 0.0, 0.0), spin=-1.0,
                              arms=3, pitch_deg=20)
    return _assemble("Twin spirals collide", [(h1b, h1v), (h2b, h2v)], [(b1, v1), (b2, v2)],
                     total=total, dt=0.012, eps=0.04, steps=2, star_radius=0.035, speed_scale=1.2,
                     camera=dict(distance=26.0, yaw=0.35, pitch=0.75),
                     blurb="Two disk galaxies with central black holes on a close passage. "
                           "Tidal tails and bridges form from gravity alone.")


def grand_spiral(total=16384, seed=2):
    rng = np.random.default_rng(seed)
    usable = total - LENS_SLOTS - SPARE_TAIL
    nd, nb, ng = int(usable * 0.66), int(usable * 0.10), int(usable * 0.08)
    nk = usable - nd - nb - ng
    # A marginally stable disk (Toomre Q of order 1.2) in a heavy halo: arms come and go without the
    # disk fragmenting into clumps.
    hb, hv, b, v = galaxy(rng, n_disk=nd, n_bulge=nb, n_gas=ng, n_dark=nk, m_disk=1.0, m_dark=4.5,
                          incl=0, arms=2, pitch_deg=14, m_hole=0.1, sigma=0.125)
    return _assemble("Grand-design spiral", [(hb, hv)], [(b, v)], total=total, dt=0.01, eps=0.07,
                     steps=2, star_radius=0.03, speed_scale=1.3,
                     camera=dict(distance=14.0, yaw=0.0, pitch=1.05),
                     blurb="A self-gravitating disk in a dark halo. The seeded arms form a bar, "
                           "then shear and heat the disk. Press D to see the halo.")


def binary_black_holes(total=16384, seed=3):
    rng = np.random.default_rng(seed)
    usable = total - LENS_SLOTS - SPARE_TAIL
    m1, m2, a = 1.0, 0.6, 1.2
    mt = m1 + m2
    vrel = np.sqrt(mt / a)
    x1, x2 = -a * m2 / mt, a * m1 / mt
    h1 = (np.array([x1, 0, 0, m1], np.float32), np.array([0, -vrel * m2 / mt, 0, HOLE + 0.3], np.float32))
    h2 = (np.array([x2, 0, 0, m2], np.float32), np.array([0, vrel * m1 / mt, 0, HOLE + 0.7], np.float32))
    # Circumbinary disk from 2.2a to 9a, Keplerian about the total mass.
    n_gas, n_star = usable // 3, usable - usable // 3
    r = np.sqrt(rng.uniform((2.2 * a) ** 2, (9 * a) ** 2, usable))
    th = rng.uniform(0, 2 * np.pi, usable)
    pos = np.stack([r * np.cos(th), r * np.sin(th), rng.normal(0, 0.02 * r)], 1)
    vk = np.sqrt(mt / r)
    vel3 = np.stack([-np.sin(th) * vk, np.cos(th) * vk, np.zeros(usable)], 1) + rng.normal(0, 0.01, (usable, 3))
    mass = np.full(usable, 0.05 / usable)
    kinds = np.concatenate([GAS + rng.uniform(0, 0.4, n_gas), STAR + rng.uniform(0.3, 0.99, n_star)])
    rng.shuffle(kinds)
    b = np.column_stack([pos, mass]).astype(np.float32)
    v = np.column_stack([vel3, kinds]).astype(np.float32)
    return _assemble("Binary black hole", [h1, h2], [(b, v)], total=total, dt=0.004, eps=0.02,
                     steps=3, star_radius=0.025, speed_scale=0.9,
                     camera=dict(distance=16.0, yaw=0.6, pitch=0.9),
                     blurb="Two black holes orbit inside a circumbinary disk that starts outside "
                           "the binary; its torque keeps the cavity open and drives spiral waves.", lens_strength=0.5)


def cold_collapse(total=16384, seed=4):
    rng = np.random.default_rng(seed)
    usable = total - LENS_SLOTS - SPARE_TAIL
    # A cold, slightly clumpy sphere: violent relaxation into a hot cluster.
    clumps = rng.normal(0, 2.0, (40, 3))
    owner = rng.integers(0, 40, usable)
    pos = np.where(rng.uniform(0, 1, (usable, 1)) < 0.5,
                   _iso_dirs(rng, usable) * (rng.uniform(0, 1, usable) ** (1 / 3) * 5.0)[:, None],
                   clumps[owner] + rng.normal(0, 0.45, (usable, 3)))
    vel3 = rng.normal(0, 0.02, (usable, 3)) + 0.06 * np.cross(np.array([0, 0, 1.0]), pos)
    b = np.column_stack([pos, np.full(usable, 4.0 / usable)]).astype(np.float32)
    v = np.column_stack([vel3, STAR + rng.uniform(0, 0.999, usable)]).astype(np.float32)
    return _assemble("Cold collapse", [], [(b, v)], total=total, dt=0.01, eps=0.05, steps=2,
                     star_radius=0.03, speed_scale=1.4,
                     camera=dict(distance=18.0, yaw=0.2, pitch=0.5),
                     blurb="A cold, clumpy cloud falls in on itself, overshoots, and "
                           "relaxes into a hot cluster.")


def cosmic_web(total=16384, seed=5):
    rng = np.random.default_rng(seed)
    usable = total - LENS_SLOTS - SPARE_TAIL
    # Zel'dovich-style initial conditions: a lattice displaced along a random field of
    # long-wavelength modes (growing mode: velocity parallel to displacement) on
    # top of a Hubble flow just below escape speed. Gravity amplifies the
    # displacement field into sheets, filaments and halos.
    side = int(np.ceil((usable * 6 / np.pi) ** (1 / 3))) + 1
    g = (np.arange(side) - (side - 1) / 2) / ((side - 1) / 2)
    q = np.stack(np.meshgrid(g, g, g, indexing="ij"), -1).reshape(-1, 3)
    q = q[np.linalg.norm(q, axis=1) <= 1.0]
    q = q[rng.permutation(len(q))[:usable]] * 9.0
    psi = np.zeros_like(q)
    for _ in range(48):
        kdir = _iso_dirs(rng, 1)[0]
        kmag = rng.uniform(0.25, 1.4)
        amp = 0.55 * kmag ** -1.6 / 48 ** 0.5
        psi += amp * kdir * np.sin(q @ (kdir * kmag) + rng.uniform(0, 2 * np.pi))[:, None]
    pos = q + psi
    mtot = 8.0
    h = 0.85 * np.sqrt(2 * mtot / 9.0 ** 3)
    vel3 = h * pos + 1.2 * h * psi
    b = np.column_stack([pos, np.full(len(pos), mtot / len(pos))]).astype(np.float32)
    density = np.linalg.norm(psi, axis=1)
    t = np.clip(density / (density.max() + 1e-9), 0, 0.999)
    kinds = np.where(rng.uniform(0, 1, len(pos)) < 0.12, GAS + t, STAR + 0.25 + 0.7 * t)
    v = np.column_stack([vel3, kinds]).astype(np.float32)
    return _assemble("Cosmic web", [], [(b, v)], total=total, dt=0.012, eps=0.07, steps=3,
                     star_radius=0.04, speed_scale=0.8,
                     camera=dict(distance=34.0, yaw=0.4, pitch=0.45),
                     blurb="Zel'dovich-style initial conditions on an expanding lattice. Gravity "
                           "amplifies the ripples into sheets, filaments and halos.")


def planetary_disk(total=16384, seed=6):
    rng = np.random.default_rng(seed)
    usable = total - LENS_SLOTS - SPARE_TAIL
    sun = (np.array([0, 0, 0, 1.0], np.float32), np.array([0, 0, 0, SUN + 0.5], np.float32))
    planets_b, planets_v = [], []
    for k, (a, m) in enumerate([(1.2, 3e-4), (2.0, 1e-3), (3.3, 6e-3), (5.0, 2e-3)]):
        th = rng.uniform(0, 2 * np.pi)
        vk = np.sqrt(1.0 / a)
        planets_b.append([a * np.cos(th), a * np.sin(th), 0, m])
        planets_v.append([-np.sin(th) * vk, np.cos(th) * vk, 0, PLANET + 0.2 * k + 0.1])
    r = np.sqrt(rng.uniform(0.6 ** 2, 7.0 ** 2, usable - 4))
    th = rng.uniform(0, 2 * np.pi, len(r))
    pos = np.stack([r * np.cos(th), r * np.sin(th), rng.normal(0, 0.015 * r)], 1)
    vk = np.sqrt(1.0 / r)
    vel3 = np.stack([-np.sin(th) * vk, np.cos(th) * vk, np.zeros(len(r))], 1) * (1 + rng.normal(0, 0.01, (len(r), 1)))
    # Warm rocky dust inside the snow line, icy blue-white beyond it.
    kinds = np.where(r > 3.6, STAR + rng.uniform(0.75, 0.99, len(r)), STAR + rng.uniform(0.05, 0.35, len(r)))
    b = np.column_stack([pos, np.full(len(r), 1e-9)]).astype(np.float32)
    v = np.column_stack([vel3, kinds]).astype(np.float32)
    group_b = np.concatenate([np.array(planets_b, np.float32), b])
    group_v = np.concatenate([np.array(planets_v, np.float32), v])
    scene = _assemble("Planets and debris disk", [], [(group_b, group_v)], total=total, dt=0.006,
                      eps=0.04, steps=3, star_radius=0.02, speed_scale=1.2,
                      camera=dict(distance=12.0, yaw=0.3, pitch=0.55), recentre=False,
                      blurb="A star, four planets and a near-massless debris disk. The giant clears a gap and "
                            "sculpts resonant rings in the dust.")
    # The star takes the last reserved slot; the lens overlay ignores it (not a hole).
    scene.bodies[LENS_SLOTS - 1], scene.vel[LENS_SLOTS - 1] = sun
    # Recentre only now, with the star in: the star then takes the planets' reflex
    # motion. Recentring before it was placed would subtract the planets' momentum
    # from the disk alone and throw the whole disk off the star.
    _recentre(scene)
    return scene


SCENES = (twin_spirals, grand_spiral, binary_black_holes, cold_collapse, cosmic_web, planetary_disk)
