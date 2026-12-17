# Relativity

**Explore the Solar System with a live VisiLang gravity simulation.** Follow Earth, orbit Saturn, then change the Sun’s mass to see how ten interacting bodies leave their original paths.

![Artemis II with a simulated 100 m/s velocity change](qualification/reconstruction/branch.png)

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

## Where VisiLang runs

[gravity.rfrk](engine/gravity.rfrk) supplies the direct sum of gravitational accelerations, potential, kick and drift. The [material functions](engine/material.rfrk) supply the surface tint, gas bands, inverse-square irradiance and exponential density profile. The VisiLang SDK produces typed IR and GLSL. A small [adapter](tools/lower.py) converts the three compute entry points to floating-point texture passes and embeds the generated functions in the [planet shader](body.glsl). [JavaScript](sim.js) manages buffers, timing, camera and controls. Handwritten GLSL handles ray intersections, the sky, terrain, integration of the atmospheric column, apparent disc overlap and ring geometry.

The simulation uses Newtonian dynamics with a fixed quarter-day leapfrog step. Planet positions start from approximate J2000 elements. Distances are measured in AU and velocities in AU/day before display conversion. The Moon’s phase, spin rates, clouds and visual materials are illustrative. The overview uses compressed orbital distances and enlarged bodies. The transition blends into a local perspective camera. The low pass stays above the reference sphere. It is an illustrative flight over procedural relief. Map travel uses a compressed diagram, without a physical interplanetary trajectory. There is no collision response, relativistic model or long-term orbital prediction guarantee.

## Project guide

- [Static hosting on GitHub Pages](PAGES.md) · [Artemis II results](qualification/reconstruction/RESULTS.md)
- [Rebuild and verify](BUILD.md) · [Numerical and browser checks](qualification/exploration/RESULTS.md) · [Original checks](qualification/RESULTS.md)
- [Data and source provenance](PROVENANCE.md)
- [Earlier SDL3 and pygame Gravity Sandbox](archive/gravity-sandbox/README.md)

The launch candidate is self-contained. Only the generated index.html is needed for a static demo. Publication and the project's distribution licence remain pending.
