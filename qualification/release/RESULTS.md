# Relativity · Free flight and live gallery RC1

**Windows browser checks passed** for index.html SHA-256 `4e78175ee048f7396d0956e07419a9fa244056688307fe154f7d07a8e41f3d40`. Parent 4afd343579885cc7831f11dcde4df798cb3389c1. [Acceptance plan](PLAN.md) · [Build instructions](../../BUILD.md) · [Origins](../../PROVENANCE.md)

Headless Edge 159.0.4402.55 used WebGL 2 with ANGLE on Direct3D 11, NVIDIA GeForce GTX 1660 Ti. Both local file and loopback /relativity/ trials blocked other requests. No external requests or uncaught page errors were recorded. Narrow screen and orientation checks used resized browser viewports and pointer events. Physical phones, Safari, Firefox, native Metal, Vulkan on this revision and a deployed website remain untested.

## Camera

[File record](flight.json) · [Project path record](hosted.json) · [Flight screenshot](flight.png) · [Arrival](earth.png) · [Narrow layout](mobile.png)

- Six signed translation controls and three rotation axes passed. After 3,000 compounded turns the largest basis error was 2.23 × 10⁻¹⁶ or less. A 100-fold change in thrust gave 100-fold velocity change. Coasting preserved velocity. Braking reduced 5 km/s to 3 km/s in 0.2 s at 10 km/s², then stopped without overshoot. Held input, high-speed sphere entry, a reversing trajectory and an exterior near miss passed.
- A circular camera path retained radius and matched the expected speed within 10⁻⁸ relative error. Body-relative tracking remained within 10⁻⁵ km across a preview step boundary. The interpolated world is a disposable copy of the bookmarked state.
- A frozen snapshot in each browser run covered 90 ordered source and destination pairs. Each path was sampled at 121 positions with intervening segment tests. Largest segment fraction was below 0.056 of initial range against a limit of 0.12. No sphere contacts. The two snapshots occurred at slightly different flight times. Path measurements differ by up to 1.47 × 10⁻¹⁰ in segment fraction. These are geometry tests at two nearby epochs.
- A live travelling camera left Saturn, stopped and restarted, paused during a disk visit, then reached Earth at 3.65 radii from the centre with zero relative speed. Both gallery visits preserved the suspended flight state. Exiting flight restored the complete original sandbox banks. Other epochs and user-altered systems can obstruct a guided route. The camera stops at a surface limit in that case.

## GPU observations

[Downloaded JSON](pipeline.json) · [Source inspector](pipeline.png) · [Compiler and gallery identities](regeneration.json)

The inspector compared both attached shader sources with SHA-256 expectations from the bundle. Eleven programs are in the downloaded JSON. The twelfth, the lazy Orion sample, is in the flight records. All had successful links and draws. Raw readback comparison at sandbox step zero covered all 40 F32 acceleration and potential components with maximum absolute difference 5.653 × 10⁻¹¹ against 2 × 10⁻⁶. A changed potential component failed. A substituted expected fragment hash triggered a mismatch. The source text and typed IR were checked against the build. The panel establishes in-page consistency and a numerical sample. It cannot authenticate a modified distribution or prove device instruction identity.

The first regeneration used CRLF SDK sources. All outputs matched except the raw SDK file hash in build.json. An LF copy of those same Python sources reproduced all eleven generated files byte for byte including build.json. The shader-bridge record covers lexical inspection of accel.glsl. The separate browser checks establish execution. The recent-pass counters include preview work. The gravity sample always refers to the latest sandbox readback at the recorded step.

## Earlier demos

[Black hole](disk.png) · [Swarmalators](atlas3.png) · [3D membranes](mobile-atlas.png)

The disk's raw image changed when the temperature control moved from 12,000 K to 40,000 K. All ten Atlas modes changed finite GPU state after five updates and reproduced the same state fingerprint from seed 44. A sixth tick changed the displayed framebuffer for each. The initial, final, replay and image measurements matched across both hosting paths. The recorded 32-bit fingerprints are smoke checks, distinct from SHA-256 source identities. These short runs do not establish long-term stability or parity with the native Atlas. No physical lensing or astrophysical blackbody calibration is claimed.

## Regression and review

[Gravity](result.json) · [Lighting](lighting.json) · [Encounters](checks.json) · [Artemis offline](offline.json) · [Artemis hosted](results.json) · [Independent comparison](comparison.json)

The original WebGL state, error and year files matched byte for byte. Peak annual relative energy drift was 2.182 × 10⁻⁶ against 0.001. The illumination mutation was rejected. Four mission replays covered 1,024 saved positions. Artemis takeover results matched apart from the hosting flag. The independent comparison rejected a corrupted force sample and passed the four coast cases. Earlier native receipts remain historical.

A fresh-context same-model source review identified held-thrust cancellation, a possible reversing-path surface crossing, stale velocity in guided telemetry, a departure view snap and a resize clearance risk. The revised controls suppress held inputs, subdivide accelerated paths near spheres, export a null guided velocity, blend into target tracking and clamp zoom on resize. These findings and their fixes were separate from the hardware results. The release remains local pending owner publication and rights review.
