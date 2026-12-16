# Relativity

**Explore the Solar System with a live VisiLang gravity simulation.** Follow Earth, orbit Saturn, then change the Sun’s mass to see how ten interacting bodies leave their original paths.

![Relativity showing Saturn and its rings](qualification/saturn.png)

## Run locally

Open [index.html](index.html) in a browser with WebGL 2 and floating-point colour buffers. This single file works offline. The source checkout, package manager, backend server and language compiler are unnecessary at runtime.

- Drag to orbit and scroll or pinch to zoom. Use the bottom strip or arrow keys to select a world.
- Press **M** for the system map. Click a planet to inspect it. The Moon has its own shortcut in the strip.
- Use **Space** to pause. Step six simulated hours at a time or change the rate.
- Choose **Solar mass** and try 0.5×. Positions and velocities stay continuous at the change. Gravity updates immediately. The thin curves show the original orbits. **Reset** restores the initial state.
- Open **How it works** to inspect the VisiLang gravity kernels running behind the view.

## Where VisiLang runs

[gravity.rfrk](engine/gravity.rfrk) supplies the direct sum of gravitational accelerations, potential, kick and drift. The [material functions](engine/material.rfrk) shade the illuminated limb and gas bands. The VisiLang SDK produces typed IR and GLSL. A small [adapter](tools/lower.py) converts the three compute entry points to floating-point texture passes and embeds the two material functions in the [planet shader](body.glsl). [JavaScript](sim.js) manages buffers, timing, camera and controls. The sky, procedural surface detail, atmosphere and ring geometry are handwritten GLSL.

The simulation uses Newtonian dynamics with a fixed quarter-day leapfrog step. Planet positions start from approximate J2000 elements. Distances are measured in AU and velocities in AU/day before display conversion. The Moon’s phase, spin rates, clouds and visual materials are illustrative. The overview uses compressed orbital distances and enlarged bodies. Close-ups use a separate camera scale. There is no collision response, relativistic model or long-term orbital prediction guarantee.

## Project guide

- [Rebuild and verify](BUILD.md) · [Numerical and browser checks](qualification/RESULTS.md)
- [Data and source provenance](PROVENANCE.md)
- [Earlier SDL3 and pygame Gravity Sandbox](archive/gravity-sandbox/README.md)

The launch candidate is self-contained. Only the generated index.html is needed for a static demo. Publication and the project's distribution licence remain pending.
