"""The VisiLang audit path: TensorIR oracle vs the runtime's float64 reference.

Runs in a subprocess so the runtime's relativity_kernel_dsl does not collide
with this repo's package of the same name (conftest.py puts src/ on sys.path).
"""
import json
import subprocess
import sys

import numpy as np
import pytest

import _showcase_paths as paths
from galaxy_sandbox import audit

SCRIPT = r"""
import json, sys
import numpy as np
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[2])
from galaxy_sandbox import audit
mods = audit.load_runtime(sys.argv[2])
rng = np.random.default_rng(3)
pos = rng.normal(size=(48, 3)); mass = rng.uniform(0.5, 1.5, 48) / 48
eps, g = 0.05, 1.0
ref = audit.float64_accelerations(mods, pos, mass, eps, g)
oracle, ops, diags, sha = audit.tensor_ir_accelerations(mods, pos, g * mass, eps * eps)
bad = ref * np.array([1.0, 1.0, 1.01])            # a 1% error the audit must expose
res = audit.compare(mods, pos, mass, bad.astype(np.float32), eps, g)
good = audit.compare(mods, pos, mass, ref.astype(np.float32), eps, g)
print(json.dumps(dict(oracle_vs_ref=audit.max_rel(oracle, ref), ops=ops, diags=diags,
                      sha=sha, bad_gpu=res.gpu_vs_f64, compare_oracle=good.oracle_vs_f64,
                      compare_gpu=good.gpu_vs_f64)))
"""


@pytest.mark.skipif(not paths.runtime_available(), reason="needs the VisiLang runtime source")
def test_tensor_ir_oracle_agrees_with_float64_and_exposes_a_wrong_kernel():
    out = subprocess.run([sys.executable, "-B", "-c", SCRIPT, str(paths.SHOWCASE),
                          str(paths.RUNTIME_SRC)], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    r = json.loads(out.stdout.strip().splitlines()[-1])
    assert r["oracle_vs_ref"] < 1e-5
    assert r["ops"] == 14 and r["diags"] == 0 and len(r["sha"]) == 64
    assert r["bad_gpu"] > 5e-3
    # compare() itself must square eps for TensorIR and pass eps to SolverParams
    assert r["compare_oracle"] < 1e-5 and r["compare_gpu"] < 1e-6


def test_sample_takes_holes_first_and_never_spares():
    n = 600
    bodies = np.zeros((n, 4), np.float32)
    vel = np.zeros((n, 4), np.float32)
    bodies[:, 3] = 1.0
    vel[:, 3] = 0.5
    vel[:3, 3] = 3.5                      # holes
    vel[-50:, 3] = 5.5                    # spares
    bodies[-50:, 3] = 0.0
    idx = audit.choose_sample(bodies, vel)
    assert len(idx) == audit.SAMPLE and len(set(idx)) == len(idx)
    assert {0, 1, 2} <= set(idx)
    assert not set(idx) & set(range(n - 50, n))
