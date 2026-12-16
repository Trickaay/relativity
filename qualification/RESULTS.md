# Qualification record

## Offline simulator on Windows

Edge 159.0.4402.55 used ANGLE on the NVIDIA GeForce GTX 1660 Ti through Direct3D 11. The [browser receipt](result.json) identifies the tested HTML by SHA-256. No external requests, JavaScript exceptions or final WebGL errors were observed. The automated interaction covered all ten objects, a map pick, play, pause, a six-hour step, reset, camera drag and zoom, the source inspector and a narrow viewport. Setting the Sun to 0.25 solar masses preserved positions and velocities, updated accelerations and advanced the simulation. The [Saturn view](saturn.png) was captured from the running page.

The browser compared all 40 active lanes of each bank at initial force, half kick, drift, force refresh and completed steps 1, 8 and 64. [Readbacks](states.json) and [errors](error.json) use a [double precision reference](cpu.json) starting with F32 inputs. The browser allocates only the active rows. The native run also checks padding through row 63.

| Bank | Absolute bound | WebGL maximum at step 64 | Native Vulkan maximum at step 64 |
| --- | ---: | ---: | ---: |
| Position and mass | 5e-5 | 1.495850e-5 | 1.495850e-5 |
| Velocity and identity | 5e-6 | 3.047836e-7 | 3.029209e-7 |
| Acceleration and potential | 2e-6 | 7.539585e-8 | 7.322761e-8 |

All seven checkpoints passed for each path. In a separate [1,461 step run](year.json) the maximum sampled relative energy drift was 2.182e-6, about 0.000218%. The harness sampled every 24 steps and at the end. Earth–Sun separation stayed between 0.95 and 1.05 AU at those samples and Earth–Moon between 0.002 and 0.0032 AU. This checks one configuration over 365.25 simulated days. Ephemeris accuracy and longer-term stability remain open. An early interaction test read the heading before the animation updated. The repeat waits for the selected name.

## Native path and prior application

The [Vulkan receipt](vulkan.json) is from SDL3 GPU on the same GTX 1660 Ti, driver 610.88. Three mapped compute SPIR-V modules matched the archived modules exactly. Initial host attempts encountered SDL library discovery and metadata setup errors. The working binding warned about SDL 3.4.20 versus expected 3.4.16. The separate Relativity-Metal-Gravity-v1 package contains the raw inputs, Vulkan outputs, CPU reference, binding contract and Metal runner. Metal execution is pending. The native comparison covers gravity only.

After relocation the archived application passed 53 targeted Windows checks with GPU enabled. The standard headless suite passed 63 and skipped 30. These suites overlap. Forcing all GPU tests on Windows produced 25 failures and 68 passes on both original and relocated trees, with identical failed test names. Eighteen depended on Metal availability and seven on legacy glslangValidator lookup. The separate Vulkan checks used glslang.exe. The archived code and prior receipts were left intact.

Run [verify.py](verify.py) to check the source hashes and recompute browser errors. It checks the stored native summary only. Replaying the binary native comparison requires the separate gravity package.
