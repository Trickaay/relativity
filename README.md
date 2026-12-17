# Relativity

**Relativity is a live, interactive Solar System — a real-time gravity simulator whose physics is written in VisiLang and runs on your GPU.** Explore it: follow Earth, orbit Saturn, then change the Sun’s mass to see how ten interacting bodies leave their original paths.

![Free flight above Saturn with the live graphics inspector](qualification/release/flight.png)

Choose **Free flight** over a world. Select Earth and press **Travel**. Open **Demos** along the way for a black hole or ten particle systems. **Back to space** resumes your paused journey. Press **F2** or **Pipeline** to inspect the running graphics programs.

**[Take control of Artemis II](ARTEMIS.md)** from a recorded mission state, change three velocity components and compare your coast with both a no-burn prediction and the JPL history. Use **Missions → Artemis II → Take control**. On a phone, choose **Edit**.

## Run locally

Open [index.html](index.html) in a browser with WebGL 2 and floating-point colour buffers. This single file works offline. The source checkout, package manager, backend server and language compiler are unnecessary at runtime.

- Drag to orbit and scroll or pinch to zoom. Use the bottom strip or arrow keys to select a world.
- Press **M** for the system map. Click a planet to inspect it. The Moon has its own shortcut in the strip.
- Use **Space** to pause. Step six simulated hours at a time or change the rate.
- Choose **Descend** over Mercury, Earth, Mars or the Moon. Use **WASD** to travel, drag to look around and scroll to change altitude. Use **Orbit** to climb. Venus and the giants offer cloud-top views.
- Choose **Eclipse** over Earth or the Moon for a controlled alignment. Pause and step the shadow across the surface. Exit the alignment before resuming the gravity clock.
- Open **Gravity lab** and try half the original solar mass, or add a velocity impulse to one planet. Changing mass alone preserves velocities. The thin paths show initial orbits and the gold trace follows the selected planet after the experiment. **Reset** restores the initial state.
- Open **Missions** and select a [JPL Horizons encounter](ENCOUNTERS.md). Scrub time, follow the spacecraft or inspect an eclipse from its position. **Exit replay** returns to your experiment.
- Open **How it works** to inspect the VisiLang gravity kernels running behind the view.

## Fly the camera

Choose a world in the normal view and exit eclipse mode before boarding. **Free flight** bookmarks the sandbox and starts an independent gravity preview from its exact GPU state. Range is in kilometres. Positions stay in one continuous frame from the surface to the outer planets. At this scale a distant planet can be smaller than a pixel. The gold indicator marks its bearing.

| Input | Action |
| --- | --- |
| W / S, A / D, R / F | Thrust ahead or back, left or right, up or down |
| Mouse drag or arrows, Q / E | Look around, roll |
| Wheel, brackets or slider | Adjust acceleration from 0.01 to 100 million km/s² |
| Space or Brake | Decelerate to rest in the simulation frame |
| M or Match velocity | Follow the selected body at a fixed relative offset |
| Orbit | Within 60 body radii, follow a circular camera path at the speed implied by the current mass |
| T or Aim | Face the target |
| Travel / Stop | Follow or interrupt an accelerated camera path, then match the target |
| Esc | Close the inspector, leave a demo or exit flight |

Open **Controls** for touch thrust and roll. After thrust ends the camera coasts. Steering changes the view without turning the velocity vector. The preview advances at up to one simulated second per second. The camera is massless and receives no gravitational acceleration in manual mode. Guided travel is a viewing aid and can exceed physical speeds. Use the mission tools for orbital trajectory experiments. Exiting flight restores the original sandbox, including any mass or impulse experiment.

## Live demos

- **Black hole** illustrates the hot disk around a dark centre. Drag the image, change heat or tilt, and pause or step the animation. The bright arc is an artistic approximation.
- **Particle Atlas** opens on Swarmalators. Use the scene selector for Seeded rules, Particle Lenia rotor, Primordial cells, Gas to crystal, River, Territories, Spiral waves, Evolving rules and 3D membranes. Try a new seed, step individual updates or drag the membranes to rotate them. Arrow keys switch scenes when the canvas has focus.
- The demo gallery pauses the flight clock and has separate GPU buffers. Returning to space releases the gallery state.

[Accretion disk](qualification/release/disk.png) · [Swarmalators](qualification/release/atlas3.png) · [Membranes on a narrow display](qualification/release/mobile-atlas.png)

## Inspect the pipeline

Select **Pipeline** or press **F2**. Choose a program and expand **Inspect source & hashes**. You can compare the submitted vertex and fragment text with the build and inspect the included VisiLang source, typed IR and SDK GLSL for applicable stages. Try **Check gravity** to compare all 40 acceleration and potential values from the most recent sandbox readback against a double-precision CPU calculation. **Save JSON** exports that sample, the renderer string, program identities and draw counts locally. The test is scoped to the bookmarked sandbox during flight. The panel displays draw submissions, not timings. On browsers without Web Crypto, runtime hashes are unavailable.

## Where VisiLang runs

[gravity.rfrk](engine/gravity.rfrk) supplies the direct sum of gravitational accelerations, potential, kick and drift. The [material functions](engine/material.rfrk) supply the surface tint, gas bands, inverse-square irradiance and exponential density profile. The VisiLang SDK produces typed IR and GLSL. A small [adapter](tools/lower.py) converts the three compute entry points to floating-point texture passes and embeds the generated functions in the [planet shader](body.glsl). [JavaScript](sim.js) manages buffers, timing, camera and controls. Handwritten GLSL handles ray intersections, the sky, terrain, integration of the atmospheric column, apparent disc overlap and ring geometry.

The simulation uses Newtonian dynamics with a fixed quarter-day leapfrog step. Planet positions start from approximate J2000 elements. Distances are measured in AU and velocities in AU/day before display conversion. The Moon’s phase, spin rates, clouds and visual materials are illustrative. The overview uses compressed orbital distances and enlarged bodies. The transition blends into a local perspective camera. The low pass stays above the reference sphere. It is an illustrative flight over procedural relief. Map travel uses a compressed diagram, without a physical interplanetary trajectory. There is no collision response, relativistic model or long-term orbital prediction guarantee.

## Project guide

- [Free flight, demos and pipeline checks](qualification/release/RESULTS.md)
- [Static hosting on GitHub Pages](PAGES.md) · [Artemis II results](qualification/reconstruction/RESULTS.md)
- [Rebuild and verify](BUILD.md) · [Numerical and browser checks](qualification/exploration/RESULTS.md) · [Original checks](qualification/RESULTS.md)
- [Data and source provenance](PROVENANCE.md)
- [Earlier SDL3 and pygame Gravity Sandbox](archive/gravity-sandbox/README.md)

The launch candidate is self-contained: only the generated index.html is needed for a static demo. The project is now public; a formal distribution licence is still to be finalised.

## Acknowledgements

Built in partnership with Claude — a peer for rapid-fire feedback and pattern recognition, and a steady insistence on provenance over silent assumptions. The work and its direction are my own.
