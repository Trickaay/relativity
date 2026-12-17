# Artemis II · Windows browser qualification

Parent ae062dd44bc2e84f009561ccb7a49cee270968fb. [Interactive replay](results.json) and [file replay](offline.json) reproduced the same results apart from the hosting flag. The original HTML was tested via file and via a loopback HTTP server restricted to /relativity/. No other requests were admitted. This is a local static hosting test. No upload or GitHub settings change was performed.

## Lunar pass comparison

The branch starts at 6 April 2026, 23:02 TDB with the same recorded position and pre-edit velocity. All values below are three-dimensional distances after six simulated hours. Changes act along the Earth-relative velocity.

| Change | Edited vs JPL | Edited vs no burn |
| ---: | ---: | ---: |
| −100 m/s | 2,534.54 km | 2,534.65 km |
| 0 m/s | 0.139 km | 0 km |
| +25 m/s | 624.22 km | 624.11 km |
| +100 m/s | 2,477.57 km | 2,477.47 km |

The no-burn coast missed the recorded position by 139 m in that window. This is one comparison in a simplified gravitational model. These distances do not describe actual mission manoeuvres. Zero change reproduced the control exactly. Replacing a future spacecraft observation in an isolated test left the coast identical. All 6,415 sampled Orion states were available exactly. Conversion to Moon-relative position agreed with the previous 361-sample window within one metre.

## Checks and limits

- The SDK compiled the VisiLang source to typed IR and GLSL. The browser ran the generated acceleration using an RGBA32F target on a GTX 1660 Ti through ANGLE Direct3D 11. [Eleven GPU probes](results.json) had maximum relative vector error 1.563e-6 against independent Python equations. The limit was 1e-4. The judge rejected a zeroed vector.
- The wide host path evaluates the same force functions with JS Number. [Independent comparison](comparison.json) used a 12-second, fifth-order Dormand–Prince calculation against the host's fourth-order, 30-second maximum step. The largest endpoint difference in three six-hour and one 72-hour cases was below one millimetre. This is a solver check with the same input ephemerides and force assumptions, not mission accuracy. No fresh native Metal or Vulkan execution was claimed.
- The first return test assumed an unpowered arc from the last state would hit Earth. It missed the sphere, with a two-body vacuum perigee roughly 50 km above the reference radius. The model now warns of entry below 122 km. The corrected control verifies this vacuum pass and a separate inward change of 500 m/s stops at the sphere. A first artificial grazing fixture still ended inside Earth. The replacement brackets an interior dip with two outside endpoints. Both checks pass.
- A fresh-context same-model source review prompted checks of grazing contact, fractional time reuse, the earlier held lunar interval and the final comparison time. The displayed timestamp rounds to seconds. The independent start slider snaps flagged intervals to samples. See [scope and inputs](../../ARTEMIS.md).
- State and camera control tests covered desktop, a 393 × 852 browser viewport, edit and zero, opposing edits, playback, origin change, the last available sample and restoration of three live gravity banks. The original [gravity](result.json), [lighting](lighting.json) and [four encounters](checks.json) passed again. The 1,461-step energy series, seven web state readbacks and numerical errors were byte-identical to the originals. These checks do not establish physical-device mobile performance.

Run the [build checks](../../BUILD.md). The separate evidence ZIP includes the raw replies. Run `python -B qualification/artemis_data.py /path/to/raw` from the app directory to replay the ingestion checks. [Desktop](branch.png) · [Narrow screen](mobile.png).
