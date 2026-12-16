"""Initial conditions: buffer layout invariants every scene must keep (numpy only)."""
import numpy as np
import pytest

import _showcase_paths  # noqa: F401
from galaxy_sandbox import presets
from galaxy_sandbox.presets import HOLE, LENS_SLOTS, SPARE, SPARE_TAIL, SUN


@pytest.fixture(params=presets.SCENES, ids=lambda f: f.__name__)
def scene(request):
    return request.param(4096)


def test_layout_and_finiteness(scene):
    assert scene.bodies.shape == scene.vel.shape == (scene.n, 4)
    assert scene.bodies.dtype == scene.vel.dtype == np.float32
    assert np.isfinite(scene.bodies).all() and np.isfinite(scene.vel).all()
    assert scene.dt > 0 and scene.eps > 0 and scene.steps_per_frame >= 1


def test_kinds_are_valid_and_masses_nonnegative(scene):
    kinds = np.floor(scene.vel[:, 3]).astype(int)
    assert ((kinds >= 0) & (kinds <= 7)).all()
    assert (scene.bodies[:, 3] >= 0).all()


def test_lens_slots_hold_only_holes_spares_or_the_star(scene):
    kinds = np.floor(scene.vel[:LENS_SLOTS, 3]).astype(int)
    assert set(kinds) <= {HOLE, SPARE, SUN}


def test_spares_are_massless_far_and_the_tail_is_free(scene):
    kinds = np.floor(scene.vel[:, 3]).astype(int)
    spare = kinds == SPARE
    assert (scene.bodies[spare, 3] == 0).all()
    assert (np.abs(scene.bodies[spare, :3]) >= 1e3).all()
    assert (kinds[-SPARE_TAIL:] == SPARE).all(), "run-time spawns need the tail free"


def test_scenes_scale_with_capacity():
    for make in presets.SCENES:
        assert make(8192).n == 8192


def test_centre_of_mass_is_at_rest_at_the_origin(scene):
    """Otherwise the scene drifts out of the fixed camera's view."""
    live = (scene.bodies[:, 3] > 0) & (np.floor(scene.vel[:, 3]) != SPARE)
    m = scene.bodies[live, 3].astype(np.float64)
    com = (scene.bodies[live, :3] * m[:, None]).sum(0) / m.sum()
    vcom = (scene.vel[live, :3] * m[:, None]).sum(0) / m.sum()
    assert np.abs(com).max() < 1e-4 and np.abs(vcom).max() < 1e-5


def test_debris_disk_orbits_its_star():
    """Dust starts on near-circular Kepler orbits around the star, not around the origin."""
    sc = presets.planetary_disk(4096)
    kinds = np.floor(sc.vel[:, 3]).astype(int)
    sun = int(np.flatnonzero(kinds == SUN)[0])
    dust = (kinds == presets.STAR) & (sc.bodies[:, 3] < 1e-6)
    rel_x = sc.bodies[dust, :3].astype(np.float64) - sc.bodies[sun, :3]
    rel_v = sc.vel[dust, :3].astype(np.float64) - sc.vel[sun, :3]
    r = np.linalg.norm(rel_x, axis=1)
    v_kepler = np.sqrt(sc.bodies[sun, 3] / r)
    assert np.median(np.abs(np.linalg.norm(rel_v, axis=1) / v_kepler - 1)) < 0.02
