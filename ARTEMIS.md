# Take control of Artemis II

Choose **Missions → Artemis II → Take control**. On a narrow screen select **Edit**. The camera keeps its own controls. Drag the trajectory chart to rotate it, scroll to zoom and choose **Fit** to recenter. **Back to replay** restores the recorded view. **Exit replay** restores free exploration and the earlier gravity clock. From a world, drag to orbit, scroll to change height, select **Descend** and use WASD to fly over terrain. Interplanetary transitions pass through the system map.

## A first experiment

Start at the lunar pass, 6 April 2026 at 23:02 TDB. Run the six-hour default with **+25 m/s** along the direction of motion. Try **Zero**, then **+100 m/s**. Scrub the lower timeline to compare positions at the same time. The upper slider chooses a new start. A pending edit takes effect when you select **Run comparison**.

- **JPL record** in gold comes from the independent Earth-centred spacecraft history. The lead-in shows up to six hours of preceding motion.
- **No burn** in dashed white starts with the original position and velocity and coasts. Its distance to the record measures how far this model departs from the supplied history.
- **Your path** in cyan begins at that same position with your instantaneous velocity change. Its distance from the no-burn path isolates the edit within this model. The two paths coincide at zero change.

The three fields use a local Earth-relative velocity basis. Along motion follows the velocity. Orbit normal follows position crossed with velocity. Outward in plane completes the perpendicular basis toward the outward radial half-plane. Each field accepts −500 to +500 m/s. The selected chart centre changes the display. A Moon chart subtracts the Moon’s own position at each time. The camera projection and the Moon’s visible size can hide close tracks. The numerical separations use the full three-dimensional vectors.

## Coverage and limitations

[Horizons](https://ssd-api.jpl.nasa.gov/doc/horizons.html) supplied 6,415 Orion states at two-minute intervals from 2 April 02:02 through 10 April 23:50 TDB. The available window starts after launch and stops before atmospheric entry. The timestamp is barycentric dynamical time. Positions, velocities and the underlying frame are geometric, Earth-centred, J2000 ecliptic, in km and km/s. The two perturbing bodies each have 1,100 states at 12-minute intervals through 11 April 05:50. See [source requests and raw hashes](engine/artemis_sources.json), [processed states](engine/artemis.json) and the [JPL mission record](https://ssd.jpl.nasa.gov/horizons/news.html).

Between samples the display uses cubic Hermite interpolation. For Orion, the trapezoidal estimate of displacement differs from the position change by more than 1 km in 54 intervals. The display leaves a break and selects the nearer endpoint for a new start inside these intervals. These flags can also identify real rapid motion. They do not diagnose the source. From the original replay's held lunar transition the branch uses the held position's epoch. All stored samples are selectable. The UI rounds time labels to seconds.

**To end** runs to the final recorded sample. At that final sample the available experiment is a six-hour forecast. Other durations stop at the last body ephemeris if necessary. A dash indicates a missing comparator, a gap or an ended trajectory. The numerical model omits subsequent spacecraft burns, oblateness, radiation pressure, atmospheric drag, terrain and recovery. Below 122 km above the Earth reference sphere, treat a continuing vacuum arc as illustrative. Surface contact ends that model path. The reference radii are 6,378.137 km for Earth and 1,737.4 km for the Moon.

## Calculation

The [VisiLang force source](engine/orion.rfrk) adds central Earth gravity and differential Moon and Sun gravity, subtracting the acceleration of Earth's centre. Gravitational parameters in km³/s² are 398600.435507, 4902.800118 and 132712440041.279419 from [JPL astronomical parameters](https://ssd.jpl.nasa.gov/astro_par.html). The spacecraft has no effect on other bodies.

The SDK emits [typed IR](engine/generated/orion.ir) and [GLSL](engine/generated/flight_force.glsl). A WebGL 2 adapter binds four vec3 uniforms, draws to a floating-point texture and reads one RGBA32F pixel for the current acceleration display. A narrow [host adapter](tools/flight_host.py) translates these three pure IR functions into [JavaScript](engine/generated/force.js) at build time. JS Number widens scalar operations for the two coasts. This is an application adapter, not a general browser compiler backend or a claim of F32 equivalence. The [host](transfer.js) performs fourth-order Runge–Kutta steps of at most 30 seconds, checks surface crossings and interpolates between output epochs. No later spacecraft sample supplies force or corrects a forecast.

See [measured results](qualification/reconstruction/RESULTS.md). The model is for an educational experiment. It is unsuitable for spacecraft navigation or mission planning.
