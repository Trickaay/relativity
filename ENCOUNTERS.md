# Four encounters

Open **Missions**. Each window starts at the stored sample with the smallest centre distance. Gold shows elapsed travel and blue shows the remaining trajectory. Drag the chart to inspect its geometry. **Ride along** places the camera at the spacecraft position and aims toward the illuminated limb. **Show path** returns to the chart.

| Mission | Centre | Start and stop in TDB | Spacecraft samples | Closest sample in TDB | Range from centre |
| --- | --- | --- | ---: | --- | ---: |
| [Artemis II](https://www.nasa.gov/missions/artemis/artemis-2/track-nasas-artemis-ii-mission-in-real-time/) | Moon | 6 Apr 2026 17:00 to 7 Apr 05:00 | 361 | 6 Apr 23:02 | 8,282 km |
| [Juno](https://science.nasa.gov/mission/juno/) | Jupiter | 27 Aug 2016 10:00 to 14:00 | 121 | 27 Aug 12:52 | 75,633 km |
| [Cassini](https://science.nasa.gov/mission/cassini/) | Saturn | 1 Jul 2004 00:00 to 08:00 | 241 | 1 Jul 02:40 | 80,230 km |
| [Voyager 2](https://science.nasa.gov/mission/voyager/voyager-2/) | Neptune | 24 Aug 1989 23:00 to 25 Aug 09:00 | 301 | 25 Aug 03:56 | 29,248 km |

For Artemis II, Cassini and Voyager 2 choose **Eclipse** to visit the first stored time of total geometric occultation, then **Half light** to place the limb across the centre of the Sun. The diagram magnifies the Sun and orients the blocking limb toward the bottom. It uses the same computed angular separation and radii as the classification. Juno has no such event in this window.

## How to interpret the view

- [Horizons API](https://ssd-api.jpl.nasa.gov/doc/horizons.html) geometric vectors are relative to each body centre in the J2000 ecliptic frame. Stored units are kilometres and kilometres per second. The time axis is barycentric dynamical time (TDB). UTC comparison requires conversion. The [query record](engine/sources.json) lists exact URLs, source labels, sample counts and SHA-256 for each raw reply. The simulator contains only the [processed states](engine/encounters.json).
- The 1,024 spacecraft states are two minutes apart. A separate 72 Sun states are spaced at 30 minutes. Playback uses cubic Hermite position and the derivative for velocity. We use the Sun relative to the same centre and frame. Planetary ephemeris solutions can differ by query, particularly for Jupiter and Neptune. The returned Horizons states can include reconstructed and predicted segments.
- The Artemis II data sheet in the response switches trajectories at 17:35 TDB on 6 April. During the open 17:36 to 17:38 sample interval, the position is held at 17:36 and the chart leaves a break. That is where testing showed a discontinuity in this particular vector series. The hold is a display decision. The data sheet alone cannot identify the cause of the jump.
- For each interior sample, interpolate using only its neighbours four minutes apart. Worst position differences from the withheld sample are 6.140 km for Artemis II, 0.2512 km for Juno, 0.1091 km for Cassini and 0.1384 km for Voyager 2. The two large Artemis residuals straddle the held interval. The largest remaining Artemis residual is 0.000041 km. These are interpolation checks against the same source. They do not measure absolute trajectory error.
- The time slider interpolates inside one encounter only. Choosing the closest stored sample avoids implying precise periapsis timing. Mission controls never advance the live ten-body integrator. A spacecraft is a viewing position and trace, with no force on the system.
- We assume spherical reference radii, simplified axes and rotations. Occultation uses the apparent solar disc and the selected planet or moon. Rings, other bodies, refraction, light time and actual instrument attitude are excluded from the event classification. The chart masks the path behind the sphere. The procedural terrain, atmosphere and spacecraft viewpoint are visual interpretations. This is an educational display, unsuitable for navigation or mission timing.
