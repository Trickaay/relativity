# Origins and scope

The complete tree of the earlier Gravity Sandbox at commit fafb1e94725c9841307266e881336c8135e72bb9 is retained at archive/gravity-sandbox. Its Git tree ID is 90983986227b86e830e5297ce2d303bd9b88a0f7. The original checkout’s 118 working files also matched the pre-move backup byte for byte. The Python virtual environment stays local. The archived package contains its own [MIT bridge licence](archive/gravity-sandbox/showcase/pygame_sdl3gpu/LICENSE), [source record](archive/gravity-sandbox/showcase/pygame_sdl3gpu/VENDORED.md) and shader provenance. These stay with the archived component.

The new browser build uses the actual archived gravity source (SHA-256 d9f064b3bf5af7295941aaeb84efdfe8c52ccf15740e933b6697160e06735e56, Windows line endings preserved). The separate VisiLang pipeline revision is 6caadd8836c5f7023b4ebb05490528a9b4d156d0. No compiler package is bundled. The older web prototype informed the controls and inspector only. No browser studio code, credentials, uploaded assets or model integrations are dependencies.

## Solar data

[Elements](engine/elements.csv) reproduce the numeric inputs used in the earlier Solstice preview from [JPL approximate planetary positions, Table 1](https://ssd.jpl.nasa.gov/planets/approx_pos.html). Alternate lines contain secular rates. The initializer uses the eight initial rows for J2000 and derivatives along those osculating ellipses. It splits the Earth–Moon barycentre using a circular, coplanar 384,400 km separation and shifts the system to its initial barycentre. The radii are rounded for display. Reference values come from [JPL astronomical parameters](https://ssd.jpl.nasa.gov/astro_par.html), [planetary parameters](https://ssd.jpl.nasa.gov/planets/phys_par.html) and [lunar constants](https://descanso.jpl.nasa.gov/monograph/series12/LunarTraj--Overall.pdf#page=404). Outer planet masses include their satellite systems. The approximate lunar phase is a design choice.

Earth uses a one-bit geographic mask from [Natural Earth 1:50m land](https://www.naturalearthdata.com/downloads/50m-physical-vectors/50m-land/), [public domain](https://www.naturalearthdata.com/about/terms-of-use/). The original archive hash is 0b8e670cf80dce9cbebe2a193bc44ba5602758c22e1fa603980553646d7ff162. The Syzygy atlas containing that raster has SHA-256 7a50bca7083542ef9ec714d6af1773855b8c52ca5796745ddfddf2b081931e41. Only the geographic mask was extracted. The file land.b64 stores alternating little-endian uint32 start and exclusive end indices for runs of land on a north-first 3072 by 1536 grid. Other terrain, clouds, stars and ring bands are procedural.

## Distribution status

Apache-2.0 is proposed for the new code, subject to owner review. This file does not grant that licence. Retain existing notices for separately licensed components. Review rights to historical sources and media before publishing the full Git repository. The static demo can be packaged separately from that history.

## Mission data

This version adds four [bounded encounter replays](ENCOUNTERS.md) sourced from the [NASA/JPL Horizons API](https://ssd-api.jpl.nasa.gov/doc/horizons.html). The [input inventory](engine/sources.json) records the source solutions and raw response hashes. The browser uses numerical states only. No NASA application code, imagery, artwork, SDK or external simulation engine is included. The ephemeris is separate from the illustrative J2000 initial conditions. No NASA affiliation or endorsement is implied.

## Artemis II reconstruction

The [experiment](ARTEMIS.md) adds three [JPL Horizons response identities](engine/artemis_sources.json) in the Earth-centred frame. The matching [original encounter](ENCOUNTERS.md) remains intact. The new force source and its generated host and GPU implementations are included. A local build can regenerate them without contacting JPL.

## Travelling camera and live gallery

The browser implementation branches from 4afd343579885cc7831f11dcde4df798cb3389c1. [pilot.js](pilot.js) adds inertial controls, a preview with the same linked gravity programs and Hermite interpolation between adjacent six-hour GPU samples, and a travelling projection using the existing material functions. Guided travel blends a departure arc, eased interplanetary segment and illuminated arrival arc. Travel time is chosen for display. Circular camera orbits use the selected body's current gravitational parameter and radius from its centre. Steering, guidance and reference-sphere clearance run on the host.

[gallery/accretion_disk.frag](gallery/accretion_disk.frag) is the archived Gravity Sandbox shader from src/relativity_visualization/shaders, SHA-256 2a1be231a66d3daf7f0832747fb26d694ae9aafb7c8cb8ee54e0fb8ded4a58ef. The browser uses its colour ramp, temperature gradient, asymmetry and radial falloff in a new inclined disk with moving bands and an illustrative light arc. No ray-traced gravitational lensing or physical temperature calibration is claimed.

The five other original shader inputs in [gallery](gallery) are byte copies from the earlier standalone Relativity Particle Atlas, application/showcase/atlas, verified against its build.json. See [input identities](qualification/release/regeneration.json). The settings and initial distributions in [gallery.js](gallery.js) follow its engine.py. Seeded rules and Particle Lenia use earlier generated compute GLSL, including an Atlas rotation addition to Lenia. The other eight models use the original handwritten dynamics.comp. These inputs have separate histories from the pinned VisiLang SDK. The earlier project credited GeoPatternLab's particle-life catalogue for the scene names and behavioural references.

[tools/gallery.py](tools/gallery.py) adapts storage-buffer reads to texelFetch and three separate writes to WebGL 2 multiple render targets. One update samples the previous position, velocity and auxiliary banks and writes the other three 128-wide RGBA32F textures. Rows past the model size are discarded. Instanced quads sample the new state, accumulate on an RGBA8 target and feed a display pass. Browser seeds, starting ticks, accumulation and compositing differ from the earlier NumPy, SDL and Vulkan implementation. Results here apply only to this port. The release includes no captured video, compiled native modules or remote calls.
