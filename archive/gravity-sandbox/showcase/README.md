# Relativity gravity sandbox

![Two disk galaxies with central black holes mid-collision, a tidal tail streaming away](media/collision.jpg)

An interactive Newtonian N-body sandbox: galaxies collide, black holes bend the
light behind them (a screen-space effect), planets carve gaps in a debris disk.
**The physics is written in Relativity's `.rfrk` kernel DSL**, compiled to SPIR-V
by the VisiLang/Relativity compiler, and run every frame on the GPU through
SDL3_GPU (Vulkan). pygame-ce owns the window, the input and the HUD, as in the
rest of this repository.

The compiler that built `compiled/` is **relativity-runtime 0.1.0a18**
(`relativity_kernel_dsl.sdk.compile_source`), a separate VisiLang runtime that
is not part of this repository and is not yet published. This repository's own
`src/relativity_kernel_dsl` is the original, smaller compiler and has no `sdk`.
You need the separate runtime only to rebuild `compiled/` or to run the audit;
running the sandbox needs neither.

It was inspired by Galaxy Engine and Universe Sandbox: the same kind of thing to
play with. It is not affiliated with or endorsed by either, and uses no code,
assets or designs from them.

| | |
|---|---|
| ![Binary black hole in a circumbinary disk, each hole lensing its surroundings](media/binary.jpg) | ![A star, planets and a debris disk with gaps and rings](media/disk.jpg) |
| ![Cosmic web: filaments and halos condensing from an expanding lattice](media/web.jpg) | ![HUD with the running gravity.rfrk kernel and a VisiLang audit result](media/hud.jpg) |

## What runs where

| stage | what it is | where it comes from |
|---|---|---|
| **physics** | `accel` (softened direct-sum gravity and potential), `kick`, `drift`: kick-drift-kick leapfrog | [`kernels/gravity.rfrk`](kernels/gravity.rfrk) → `relativity_kernel_dsl.sdk.compile_source` (relativity-runtime 0.1.0a18) → SDL3 descriptor layout ([`galaxy_sandbox/kernel_layout.py`](galaxy_sandbox/kernel_layout.py)) → glslang → SPIR-V |
| **rendering** | camera-facing sprites pulled from the simulation buffers, trails, two-level bloom, procedural sky, screen-space lensing, tone mapping | hand-written GLSL in [`shaders/`](shaders/) → glslang → SPIR-V |
| **GPU device** | backend probe, persistent device, resource ledger, idempotent close | the vendored [`pygame_sdl3gpu`](pygame_sdl3gpu/VENDORED.md) bridge, unedited |
| **frame** | one command buffer per frame: physics passes, render passes, then a readback of the final image and of the 8 reserved black-hole slots | [`galaxy_sandbox/gpu.py`](galaxy_sandbox/gpu.py) |
| **window, input, HUD** | pygame-ce | [`galaxy_sandbox/app.py`](galaxy_sandbox/app.py) |

The stars' positions are not sent to the CPU to be drawn: the vertex shader reads
them from the same storage buffers the compute kernels write. What does reach the
CPU:
- every frame, the finished image (as in the vendored bridge; there is no
  swapchain path), plus the 8 reserved black-hole slots, which the CPU projects
  to place the lensing on the next frame;
- every 20 frames while unpaused, the whole state, for the energy readout;
- the state when you spawn something or run the audit.

## Run it

```
pip install -r showcase/requirements.txt
python showcase/run.py                      # 16,384 bodies, scene 1
python showcase/run.py --scene 3 --n 32768  # binary black hole, 32,768 bodies
```

The compiled shaders are committed in [`compiled/`](compiled/), so running needs
no shader toolchain. A real window is required: SDL3_GPU does not create a device
under a dummy video driver.

**Platform.** Tested on Windows 11 with Vulkan (NVIDIA GeForce GTX 1660 Ti). The
showcase ships SPIR-V only. If the GPU backend is not a SPIR-V one, it stops
with a message saying so. macOS (Metal) would need MSL builds of these shaders,
which have not been made or tested.

**SDL binaries.** On first import, PySDL3 downloads SDL binaries from its own
GitHub releases unless it finds them. To stay offline, point it at a folder holding an SDL 3
build you already have (`SDL3.dll` on Windows), e.g. in PowerShell:

```
$env:SDL_BINARY_PATH='C:\path\to\sdl3\bin'; $env:SDL_DOWNLOAD_BINARIES='0'; $env:SDL_DISABLE_METADATA='1'
```

Without `SDL_DISABLE_METADATA=1`, PySDL3 only loads from a folder it populated
itself (one with its `metadata.json`).
`run.py` turns off only PySDL3's PyPI version check (`SDL_CHECK_VERSION=0`).

## Controls

| input | action |
|---|---|
| left drag / right drag / wheel | orbit / pan / zoom |
| shift + left drag | throw a black hole (the curve is a rough preview: other holes held fixed, the rest of the mass lumped at its centre) |
| ctrl + left drag | throw a 48-star cluster (up to 5 per scene; `r` frees the slots) |
| `q` / `e` | lighter / heavier black hole |
| `1`-`6` | scenes, `r` restarts |
| `space`, `,` `.`, `-` | pause, slower / faster, **reverse time** |
| `+` / `[` | more / fewer bodies (4k to 64k) |
| `c` | colour: natural / speed / Doppler (line-of-sight velocity) |
| `t` `b` `l` `d` | trails, bloom, lensing, show dark matter |
| `k` | show the `.rfrk` kernel that is running and its compiler |
| `a` | run the VisiLang audit (below) |
| `f` `o` `h` `p` | focus on the centre of mass, auto-orbit, hide the HUD, screenshot |
| `esc` | quit |

Reversing time works because leapfrog is time-reversible: the same steps with
`-dt` retrace the motion, apart from floating-point rounding.

## Scenes

1. **Twin spirals collide**: two disk galaxies with black holes, bulges and dark halos on a close passage.
2. **Grand-design spiral**: a self-gravitating disk with seeded arms forms a bar, then shears and heats.
3. **Binary black hole**: a black-hole pair inside a circumbinary disk that starts outside the binary; the binary's torque keeps the cavity open.
4. **Cold collapse**: a cold, clumpy cloud collapses and relaxes into a hot cluster.
5. **Cosmic web**: Zel'dovich-style initial conditions (48 random plane waves on an isolated sphere with a Hubble-like flow, no periodic box) grow sheets, filaments and halos.
6. **Planets and debris disk**: a star, four planets and a near-massless debris disk (1e-9 per particle); the planets clear gaps and sculpt resonant rings. Nothing forms: there are no collisions.

Every scene starts with its centre of mass at rest at the origin.

## The VisiLang audit (`a`)

A 128-body sample of the live state is evaluated three ways:

1. the same compiled `accel` SPIR-V, on the GPU;
2. the force law as a **VisiLang TensorIR-v1** program, run by the runtime's
   reference interpreter (`tensor_oracle_v1`) and re-checked by
   `validate_tensor_oracle_result_v1`;
3. `relativity_lpb.exact_accelerations`, the runtime's float64 direct sum.

The HUD then shows the largest relative disagreement between each pair (around
1e-6 at float32 on this machine). This tests that the code the GPU runs computes
the force law the reference defines. It is a sample of the kernel, not a check of
the whole N-body system. The audit needs the separate relativity-runtime source: set
`RELATIVITY_RUNTIME_SRC` to its `packages/relativity-runtime/src` directory.
Without it the sandbox runs and the audit reports that the runtime is unavailable.

## What the HUD numbers mean

- **energy drift**: `(E - E0) / |E0|`, where E is kinetic energy plus the softened
  potential. The potential comes from `acc.w`, which the `accel` kernel fills
  (skipping each body's own term), so no second O(N²) pass is needed. It is
  measured every 20 frames. E0 is reset when a scene loads and whenever you
  spawn something, since a spawn adds energy.
- **speed**: simulated time per wall-clock second at the measured frame rate
  (negative when time runs backwards, 0 when paused).
- **virial 2K/|W|**: about 1 for a relaxed system.

## Measured on the test machine

These numbers are observations from one machine (GTX 1660 Ti, Vulkan,
1600×900), not performance claims:

- `accel` at 16,384 bodies: 3.3 ms per evaluation.
- At 32,768 bodies with two leapfrog steps per frame, the sandbox ran at about
  39 fps, including the image readback; at 65,536 bodies, about 12 fps. Re-measured after the last kernel change.
- Largest energy drift |ΔE/E0| over the first 10 time units at 32,768 bodies,
  measured every 50 steps: cosmic web 1.8e-6, planets and debris disk 1.5e-5,
  grand spiral 2.6e-5, binary black hole 2.8e-5, twin spirals 1.1e-4, cold
  collapse 2.2e-4.

## Honest limits

- **Direct summation, O(N²).** The DSL has no shared memory or barriers, so the
  kernel is the brute-force pairwise sum: exact up to softening and float32
  rounding (about 7e-5 relative at 16k bodies against float64), and interactive
  up to about 32k bodies here. There is no tree code.
- **The lensing is a screen-space approximation**: a point-lens deflection
  (θ_E²/r) with an opaque shadow disc, applied to the rendered image. It is not
  ray tracing through a metric. The simulation itself is Newtonian.
- **Doppler colouring is stylised.** Velocities in the scenes are far from the
  speed of light; the colour shift and brightening are exaggerated to be visible.
- **Initial conditions are approximate equilibria.** Disks are set up from the
  enclosed mass with a velocity dispersion, so they relax and heat a little at
  the start. There is no gas physics, star formation or collision handling.
- **Readback presentation.** Each frame's image crosses back to the CPU for pygame
  to show it, as in the vendored bridge.

## Rebuilding the shaders

Only needed after editing `kernels/gravity.rfrk` or `shaders/`:

```
python showcase/build_kernels.py            # writes compiled/ and BUILD_MANIFEST.json
python showcase/build_kernels.py --check    # rebuilds in memory and compares
```

This needs the VisiLang runtime source (`--runtime-src` or
`RELATIVITY_RUNTIME_SRC`) and glslang (`--glslang`, `GLSLANG`, or on `PATH`).
`BUILD_MANIFEST.json` records the SHA-256 of every input and output, the
compiler version and component digest, and the glslang version.

## Tests

```
python -m pytest tests -k showcase
```

That runs the headless parts. The GPU tests skip under the dummy video driver
that `tests/conftest.py` sets, so run them separately with a real driver
(PowerShell; `SHOWCASE_REQUIRE_GPU=1` turns a skip into a failure):

```
$env:SDL_VIDEODRIVER='windows'; $env:SHOWCASE_REQUIRE_GPU='1'; python -m pytest tests/test_showcase_gpu.py
```

The rebuild and audit tests skip unless the separate runtime
(`RELATIVITY_RUNTIME_SRC`) and glslang are available.

Covered:
- the layout rewrite and its typed failures;
- the committed assets against their manifest;
- the vendored bridge against its recorded hashes;
- a byte-for-byte rebuild through the VisiLang compiler (when the compiler is available);
- the scene invariants;
- the TensorIR audit path;
- on the GPU: the kernels against float64 numpy (including the potential at a
  heavy body), leapfrog energy conservation, time reversal of positions and
  velocities, and a rendered frame.

## Layout

```
showcase/
  run.py                 launcher
  build_kernels.py       .rfrk + GLSL -> compiled/ (needs the VisiLang runtime + glslang)
  kernels/gravity.rfrk   the physics
  shaders/               hand-written render shaders
  compiled/              SPIR-V, reflection, BUILD_MANIFEST.json (committed)
  galaxy_sandbox/        app (pygame), gpu (SDL3_GPU passes), presets, audit, kernel_layout
  pygame_sdl3gpu/        vendored bridge (unedited, MIT)
  media/                 screenshots from real runs
```
