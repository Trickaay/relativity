# Build and verification

## Static simulator

Open index.html directly. Use WebGL 2 with EXT_color_buffer_float. No network or server is needed. For a static preview only that file is needed. The launch candidate uses procedural materials and includes its geographic mask inline.

With Python 3.10 or later, run these commands from the repository root. Verify before rebuilding so that a stale checkout is apparent.

```sh
python -B qualification/verify.py
python -B tools/bundle.py
python -B qualification/verify.py
```

The first check validates source and generated file hashes, then replays the recorded numerical comparisons. It does not execute a new GPU test. The bundler checks VisiLang inputs and generated outputs before rebuilding index.html and RELEASE.json. The qualification record binds the tested HTML. Preserve that record when testing new builds. Small differences in platform math libraries can change the serialized starting values. Use the checked-in HTML for comparisons.

## Regenerate the VisiLang stages

This step requires access to the separate SDK. The checkout includes its outputs. With the pipeline at revision 6caadd8836c5f7023b4ebb05490528a9b4d156d0, supply the directory containing relativity_kernel_dsl. Use a fresh output directory.

```sh
python -B tools/lower.py /path/to/compiler/visilang-pipeline-lead-2026-12-12/base/src regenerated
git diff --no-index -- engine/generated regenerated
```

The adapter checks the Python source fingerprint, invokes sdk.compile_source and emits the canonical IR and SDK GLSL. The generated programs.json supplies WebGL 2 entry points. The Orion functions also have a narrow JS Number adapter. Run lower.py from an LF SDK checkout for matching raw SDK metadata. Each compute invocation becomes one fragment at a fixed body index. Each of the three banks holds two ten-texel RGBA32F textures. A pass reads the current targets, writes the alternate texture for its destination and swaps that bank. The next pass samples the completed result in the same context. Readback uses RGBA/FLOAT after a batch. The browser displays the generated tint, belts, relative_flux and air_density functions within body.glsl. The standalone sample entry point is retained as compiler evidence.

## Live browser check

Provide Node.js, an installed Playwright module and a Chromium-family executable. Run from the repository root with an unused output path.

```sh
python -B qualification/compare_flight.py qualification/release/results.json
node qualification/freeflight.cjs /absolute/path/to/playwright /absolute/path/to/browser index.html local-results/flight-inspector
node qualification/freeflight.cjs /absolute/path/to/playwright /absolute/path/to/browser index.html local-results/flight-hosted --pages
node qualification/takeover.cjs /absolute/path/to/playwright /absolute/path/to/browser index.html local-results/takeover-01
node qualification/takeover.cjs /absolute/path/to/playwright /absolute/path/to/browser index.html local-results/pages-01 --pages
node qualification/browser.cjs /absolute/path/to/playwright /absolute/path/to/browser index.html local-results/run-01
node qualification/lighting.cjs /absolute/path/to/playwright /absolute/path/to/browser index.html local-results/light-01
node qualification/exploration.cjs /absolute/path/to/playwright /absolute/path/to/browser index.html local-results/flight-01
```

Create the local-results parent first. The test blocks external requests, captures live device identity, screenshots, numerical state and a year of energy samples, and checks interaction. Compare [takeover results](qualification/reconstruction/RESULTS.md) and [previous results](qualification/exploration/RESULTS.md). Preserve any first failure and use a fresh directory for a repeat. The native Vulkan and Metal checks use storage buffers and compute dispatches separately.

The additional freeflight check uses program identity and mutation probes, deterministic camera substeps, keyboard and on-screen controls, a paused mid-transfer excursion, per-model framebuffer readback and a downloaded pipeline receipt. Capture directories must be new. Browser checks require hardware acceleration. The inspector uses Web Crypto for SHA-256. If the machine lacks it, the runtime identity check cannot pass.

The bundle includes the contents of gallery/ through tools/gallery.py. Those stages come from the earlier Atlas and RFR paths. Regenerating the three SDK programs above covers only the pinned gravity, material and Orion inputs. All evidence from the prior releases remains in the earlier qualification folders.

## Next release work

The map now blends into a local observer, and the impulse experiment records a measured trail. Longer trajectory checks against an independent ephemeris remain open. Keep the public experiment separate from the research projects. Review licence scope and historical media before deciding what to publish.
