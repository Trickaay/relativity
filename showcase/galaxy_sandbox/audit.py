"""VisiLang audit of the running physics.

Press ``A`` in the sandbox: a 128-body sample of the live state goes through
three independent paths and the HUD shows how far they disagree.

1. **GPU** - the same compiled ``accel`` SPIR-V the simulation runs, dispatched on
   the sample alone.
2. **TensorIR oracle** - the force law written as a VisiLang TensorIR-v1 program
   (BROADCAST_TO / SUB / MUL / REDUCE_SUM / SQRT / DIV over F32) and executed by
   ``tensor_oracle_v1``, the runtime's reference interpreter. Its result is then
   re-checked with ``validate_tensor_oracle_result_v1``.
3. **float64 reference** - ``relativity_lpb.exact_accelerations``, the runtime's
   double-precision direct sum.

This audits the kernel on a sample, not the whole N-body system: with n = 128 the
sample feels only its own members. It does tell you whether the code the GPU
runs computes the force law the reference defines.
"""

from __future__ import annotations

import hashlib
import struct
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

SAMPLE = 128


@dataclass
class AuditResult:
    n: int
    gpu_vs_f64: float
    oracle_vs_f64: float
    gpu_vs_oracle: float
    oracle_ops: int
    oracle_diagnostics: int
    program_sha256: str
    seconds: float

    def lines(self) -> list[str]:
        return [
            f"VisiLang audit  n={self.n}  ({self.seconds:.1f} s)",
            f"GPU kernel  vs float64   max rel {self.gpu_vs_f64:.1e}",
            f"TensorIR    vs float64   max rel {self.oracle_vs_f64:.1e}",
            f"GPU kernel  vs TensorIR  max rel {self.gpu_vs_oracle:.1e}",
            f"oracle {self.oracle_ops} ops, {self.oracle_diagnostics} diagnostics, "
            f"program {self.program_sha256[:10]}",
        ]


def load_runtime(runtime_src: Path):
    """Import the VisiLang runtime modules the audit needs, or raise ImportError."""
    src = Path(runtime_src)
    if not (src / "relativity_kernel_dsl" / "tensor_oracle_v1.py").is_file():
        raise ImportError(f"VisiLang runtime not found at {src}")
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))
    from relativity_kernel_dsl import tensor_ir_v1, tensor_oracle_v1, tensor_shapes_v1
    from relativity_lpb import core
    return tensor_ir_v1, tensor_oracle_v1, tensor_shapes_v1, core


def choose_sample(bodies: np.ndarray, vel: np.ndarray, rng=None) -> np.ndarray:
    """Indices of up to SAMPLE massive, non-spare bodies (holes always included)."""
    rng = np.random.default_rng(0) if rng is None else rng
    kinds = np.floor(vel[:, 3]).astype(int)
    live = np.flatnonzero((bodies[:, 3] > 0) & (kinds != 5))
    holes = live[kinds[live] == 3]
    rest = np.setdiff1d(live, holes)
    take = min(SAMPLE - len(holes), len(rest))
    return np.concatenate([holes, rng.choice(rest, take, replace=False)]).astype(int)


def tensor_ir_accelerations(modules, pos: np.ndarray, gm: np.ndarray, eps2: float):
    """Run the force law as a TensorIR-v1 program. Returns (acc, ops, diags, sha)."""
    T, O, S, _ = modules
    n = len(pos)

    def tt(*shape):
        return T.TensorTypeV1(T.DTypeV1.F32, tuple(T.StaticDimensionV1(x) for x in shape))

    def origin(line):
        return T.TensorOriginV1(T.TensorOriginKindV1.SOURCE, "showcase/gravity-audit", line, 1)

    def vid(name):
        return T.TensorValueIdV1(name)

    def f32(values):
        return b"".join(struct.pack("<f", float(v)) for v in np.asarray(values).reshape(-1))

    line = [10]

    def op(name, code, args, attrs, ty):
        line[0] += 1
        return T.TensorOperationV1(vid(name), code, tuple(vid(a) for a in args), attrs, ty,
                                   origin(line[0]))

    def none():
        return T.NoAttributesV1()          # each op needs its own attribute record

    def bcast(*shape):
        return T.BroadcastToAttributesV1(tt(*shape).shape)

    C = T.TensorOpcodeV1
    ops = (
        op("pjb", C.BROADCAST_TO, ("pj",), bcast(n, n, 3), tt(n, n, 3)),
        op("pib", C.BROADCAST_TO, ("pi",), bcast(n, n, 3), tt(n, n, 3)),
        op("d", C.SUB, ("pjb", "pib"), none(), tt(n, n, 3)),
        op("d2", C.MUL, ("d", "d"), none(), tt(n, n, 3)),
        op("r2", C.REDUCE_SUM, ("d2",), T.ReductionAttributesV1((2,), True), tt(n, n, 1)),
        op("epsb", C.BROADCAST_TO, ("eps2",), bcast(n, n, 1), tt(n, n, 1)),
        op("r2e", C.ADD, ("r2", "epsb"), none(), tt(n, n, 1)),
        op("r", C.SQRT, ("r2e",), none(), tt(n, n, 1)),
        op("r3", C.MUL, ("r2e", "r"), none(), tt(n, n, 1)),
        op("gmb", C.BROADCAST_TO, ("gm",), bcast(n, n, 1), tt(n, n, 1)),
        op("w", C.DIV, ("gmb", "r3"), none(), tt(n, n, 1)),
        op("wb", C.BROADCAST_TO, ("w",), bcast(n, n, 3), tt(n, n, 3)),
        op("f", C.MUL, ("d", "wb"), none(), tt(n, n, 3)),
        op("acc", C.REDUCE_SUM, ("f",), T.ReductionAttributesV1((1,), False), tt(n, 3)),
    )
    eps_bytes = f32([eps2])
    module = T.TensorModuleV1(
        "relativity.tensor-ir/v1", "showcase/gravity-audit", (),
        (T.TensorParameterV1(vid("pi"), tt(n, 1, 3), origin(2), ()),
         T.TensorParameterV1(vid("pj"), tt(1, n, 3), origin(3), ()),
         T.TensorParameterV1(vid("gm"), tt(1, n, 1), origin(4), ())),
        (T.TensorConstantV1(vid("eps2"), tt(1, 1, 1), eps_bytes.hex(),
                            hashlib.sha256(eps_bytes).hexdigest(), origin(5), ()),),
        ops, (T.TensorResultV1(vid("acc")),), origin(1))
    diagnostics = list(T.validate_tensor_module_v1(module))
    program = S.bind_tensor_module_v1(module, ())

    def tensor_input(name, ty, arr):
        data = f32(arr)
        return O.OracleTensorInputV1(vid(name), ty, data, hashlib.sha256(data).hexdigest())

    p32 = pos.astype(np.float32)
    inputs = (tensor_input("pi", tt(n, 1, 3), p32), tensor_input("pj", tt(1, n, 3), p32),
              tensor_input("gm", tt(1, n, 1), gm.astype(np.float32)))
    result = O.execute_tensor_oracle_v1(program, inputs)
    diagnostics += list(O.validate_tensor_oracle_result_v1(program, inputs, result))
    acc = np.frombuffer(result.outputs[0].data_le_bytes, dtype="<f4").reshape(n, 3).astype(np.float64)
    return acc, len(result.executed_operation_ids), len(diagnostics), result.program_sha256


def float64_accelerations(modules, pos, mass, eps, g):
    core = modules[3]
    state = core.NBodyState(positions=np.asarray(pos, np.float64),
                            velocities=np.zeros_like(pos, dtype=np.float64),
                            masses=np.asarray(mass, np.float64))
    return core.exact_accelerations(state, core.SolverParams(G=g, softening=eps))


def max_rel(a, b) -> float:
    return float((np.linalg.norm(a - b, axis=1) / np.maximum(np.linalg.norm(b, axis=1), 1e-30)).max())


def compare(modules, pos, mass, gpu_acc, eps, g) -> AuditResult:
    """The CPU half of an audit (safe to run off the main thread)."""
    t0 = time.perf_counter()
    oracle, ops, diags, sha = tensor_ir_accelerations(modules, pos, g * mass, eps * eps)
    ref = float64_accelerations(modules, pos, mass, eps, g)
    gpu = np.asarray(gpu_acc, np.float64)
    return AuditResult(len(pos), max_rel(gpu, ref), max_rel(oracle, ref), max_rel(gpu, oracle),
                       ops, diags, sha, time.perf_counter() - t0)
