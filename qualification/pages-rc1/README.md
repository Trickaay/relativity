# Relativity showcase · local candidate 1

Prepared 17 December 2026 for a project path such as `/relativity/`. No upload, Pages configuration, workflow, public release or licensing change is part of this work.

## Preview

From the repository root with Python 3.10 or later, run

```sh
python -B qualification/pages-rc1/showcase.py --preview 8765
```

Open [the local showcase](http://127.0.0.1:8765/relativity/). The preview serves only the verified public files from memory, on loopback for up to two hours. Stop earlier with Ctrl+C. Port 0 selects an available port.

The [landing page](../../docs/index.html) also opens as a file. Some browsers isolate local documents. In that case the simulator opens at Saturn and the top bar gives instructions for the selected scene. Use the local HTTP preview for automatic scene selection. The standalone simulator always starts at Saturn. Returning to the showcase ends the active session. Reopening starts fresh.

## Site boundary

Only [docs](../../docs/) is the site. It contains a self-contained copy of the simulator, the 32-second 1280 × 720 trailer, stills, the static interface and a .nojekyll marker. All assets use relative paths. No service, analytics, external fonts or network mission feeds are needed. Keep root sources, the nested archive, tools, Mac ZIPs, receipts and the 1080p master outside the public directory. Review repository visibility, distribution terms and credits separately before deciding to publish.

The showcase uses two ordinary documents. The landing page loads no GPU runtime or video stream at startup. The play page frames the original simulator and uses its existing buttons and selector. It never evaluates query parameters as code. The planet and mission links use fixed English labels, so rerun the route tests if those controls change. The full-screen and standalone controls are independent. The VisiLang and generated GLSL excerpts reproduce kick from engine/gravity.rfrk and engine/generated/kick.glsl. The latter precedes WebGL adaptation. Open the pipeline inspector for linked GLSL ES.

The cover and trailer come from the original RC1 delivery. The five wide and five compact planet views were drawn with RC1's planet and sky programs, using custom camera poses without interface overlays. The scene thumbnails come from trailer capture frames 201, 404, 739 and 724. [Capture hashes](captures.json) identify the source frames and output files. These images are presentation assets.

## Checks and export

```sh
python -B qualification/verify.py
python -B qualification/pages-rc1/showcase.py
python -B qualification/pages-rc1/showcase.py --zip Relativity-Pages-local.zip
```

Use a new output name. The last command reopens the ZIP, compares every member, and writes a SHA-256 sidecar. The archive has index.html at its root. The [Edge receipt](edge.json) locks the exact 24 public files. Replacing the simulator or any site assets requires another check and a new receipt. Keep this record unchanged.

With Node 22+, Playwright and sharp resolvable in Node, run the browser test against a fresh output directory. Set EDGE_EXE to the Edge executable for the recorded browser family. Without that variable Playwright uses its installed Chromium.

```sh
node qualification/pages-rc1/test.cjs docs local-results-new
```

Edge 159.0.4402.55 used ANGLE on the NVIDIA GeForce GTX 1660 Ti via D3D11. Local HTTP at /relativity/ passed the five world entries, Artemis II, black hole, 3D membranes and pipeline entry. The tests include the live gravity comparison, F2, return navigation, full screen, trailer playback, seeking and dismissal, unknown view fallback and a local file launch. Eight viewport widths from 320 to 2560 px were checked. Narrow screens are resized browser tests. No outside requests or unexpected errors occurred.

The first visual pass exposed a cropped mobile planet. Compact views corrected it. The first forced WebGL outage produced the expected RC1 console error and failed a blanket zero-error assertion. The final test requires exactly that one diagnostic during the negative control and zero other errors. The trailer still played. No simulator edits or numerical changes were made.

## Simulator evidence

- RC1 source commit `b5e038aea1ae03f76e20464820b182c0a0c8f367`. Standalone HTML SHA-256 `4e78175ee048f7396d0956e07419a9fa244056688307fe154f7d07a8e41f3d40`. [Original Windows checks](../release/RESULTS.md).
- Mac handoff manifest `84738facec1165fa6ecad078e7258c2a719d9fc6374759a6c5d9ec571e5d94a4`. Mac Windows return ZIP `b39cae34f7b29a79ad80f4b4f0b2aec351152e00f339aba6c1bc76a1e1c99c83`. Return manifest `d229d8bc56b4a0399ad27dcc1c37bc37593a73732163715bc4d3bd6979cfeb44`. All four nested payload inventories verified.
- [Mac output replay](mac-replay.json) used the original Windows handoff references. Native Metal passed seven gravity snapshots, 512 material samples and 11 Orion force samples. The two fragment SPIR-V digests match their Windows inputs. This covers bounded kernels. The site renders via WebGL 2.
- The initial Mac job preceded Safari automation permission. Browser2 retained its failure on local icon requests. Browser3 passed the reduced run. Browser4 passed all six automated lanes under the original allowlist. Raw state and year captures match across browser2 through browser4. The compiler, 11 program hash sets and Orion hashes matched Windows. The mission replay validator accepted the returned takeover data.
- The Safari gravity captures passed the frozen numerical checks, with 93 of 840 F32 words different from Windows. First mismatch at prime acceleration index 14, Safari af83fe60 and Windows af83fe5f. Bitwise equality remains unestablished.
- The new wrapper still needs its own Safari pass. Manual Safari controls, a real file save, direct console and network inspection, physical touch and a hosted github.io deployment remain unchecked. The original Mac test covers the simulator only.
