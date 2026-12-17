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
