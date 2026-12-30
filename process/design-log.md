# Design log: Siskin 5, a 5-inch FPV drone made with Claude's 3D Builds

Times are local file times on 2026-12-28.
"My estimate" marks a number that I chose from general knowledge of 5-inch drones. No source was looked up for it.
"From memory" marks an entry taken from a summary of my earlier work, not from a tool result that I can still see.

## 1. Loads before shapes (before 20:11, from memory)
- The job: a new, unarmed, full-size 5-inch freestyle FPV quadcopter with an FPV camera. It carries and drops nothing.
- I wrote nine loads first. They are in `source/load-list.md`. All load figures are my estimates.
- The loads set four rules: an arm must swap without taking the electronics out; the lens sits behind the cage line; no screw head or plate edge presses into the battery; the props cannot reach the battery or its lead.

## 2. Placeholder sketch (from memory)
- Saved `project/sketch-1.txt` so that the page showed something. It is in `source/`. Version `1798517487-1092`; the empty artifact was `1798517395-71df`.
- Rough layout: motors at (±80, ±80) mm, so 226 mm motor to motor on the diagonal; battery on top; camera between two cage plates.

## 3. Toolchain (20:11, partly from memory)
- Copied the type's kernel to a work folder. The `$cad` script checks the SHA-256 of `cli.mjs` before it runs it.
- Read the Partdown manual in full. Partdown is the text language that the design files use.

## 4. Design start (20:15)
- `design.start`: title "5-inch FPV drone", units engineering (mm, N, MPa), risk "injury" (fast props, lithium battery).
- Suggested tabs: Try it; Hit gate; Compare batteries; Build it.

## 5. Drawing the parts (20:18 to 20:19)
Every size below is my estimate, or a common hobby standard that I recalled, unless it says otherwise.

| Part | Main sizes | Why |
|---|---|---|
| Arms, 4 separate | 6 mm carbon plate, 17 mm wide at the root, 12.5 mm near the motor | The root bends most in a crash. Two bolts hold each arm, so one arm can swap |
| Bottom, main and top plates | 2 mm carbon each | The bottom and main plates clamp the arm roots |
| Standoffs, 8 | M3 x 25 mm, 5.5 mm diameter | Room for ESC, flight controller and camera |
| Camera cage sides | 2 mm carbon, nose at y = -70 mm | Meant to touch before the lens |
| FPV camera | 19 x 19 mm "micro" size, 9 g | Tilts 0 to 45 degrees; drawn at 30 |
| Motors | 2207, 1750 KV, 33 g each (16 g stator + 17 g bell) | A usual size for a 6S battery. Bell and stator are separate parts so the bell turns |
| Propellers | 129.5 mm diameter, 114.3 mm pitch, 3 blades, 4.4 g | 5.1 x 4.5 x 3. The blade twist is calculated from the pitch |
| Battery | 6S 1200 mAh, 74 x 36 x 46 mm, 205 g | Comes off when the strap is undone |
| ESC and flight controller | 30.5 x 30.5 mm hole pattern; 38 g and 11 g | 38 g includes 24 g for wiring that is not drawn; 11 g includes 3 g for a receiver that is not drawn |
| Video transmitter | 29 mm square, 20 x 20 mm holes, 21 g | |
| Battery plug (XT60) | 20 g | Includes 13 g for a capacitor and lead that are not drawn |
| Arm bumpers, tail mount | TPU, printed | Bumpers are the feet; the tail mount holds the plug and antenna |

- Name and look: "Siskin 5", teal, amber and dark carbon. It does not use the video's name, Kestrel.
- Motor order follows common flight software: 1 rear right, 2 front right, 3 rear left, 4 front left. Motors 1 and 4 turn clockwise from above and carry mirrored props.
- Before the first build I corrected two sketches by reading them again: the motor bell's magnet gaps and the camera's front glass.

## 6. Build 1: failed (20:19)
- 2 errors. Total 528.5 g with 9 parts not weighed: "Carbon fiber" has no known density in the tool.
- Fix: stated the density as 1550 kg/m3 in five part files (my estimate).

## 7. Build 2: failed (20:19)
- 638.4 g, 97 bodies, 2 errors, 33 overlaps. Causes and fixes:
  - The right camera cage was at the tail, not the nose. Mirroring flipped the x axis of its joint frame, so the part turned 180 degrees. Fix: point that frame along y, which the mirror leaves alone.
  - A list of frames is not valid in an assembly, so four lock nuts fell to the origin inside the arms.
  - The antenna tube cut 1 mm into the top plate and 0.3 mm into the battery plug. Fix: moved it 4 mm back and 2 mm up.
  - The antenna's cable hole removed nothing, and the antenna leaned forward, away from its tube. Fix: gave both an explicit frame on the tube's end.

## 8. Build 3: failed (20:20)
- 638.8 g, 2 errors, 22 overlaps, all from the lock nuts. `spin(place(...))` is not valid in an assembly either.
- Fix: put the four seats in the flight controller's part file.

## 9. Build 4: clean (20:20)
- 638.8 g, 97 bodies, 0 errors, 0 overlaps. Picture 01.
- The tool's cutter warnings: square corners in the camera cage slots cannot be cut by a round cutter (drawn that way in both plates), and small places beside the arm's motor pad are too tight. The simulator is not affected. A real cut needs relieved corners.
- First save of the real design: version `1798518057-3304`. `sketch-1.txt` was removed from the artifact.

## 10. Motion check (about 20:25): one clash found
- Turned each joint through 13 steps. The four motors: no overlap.
- The camera overlapped the top plate by 0.7 mm at 38.1, 41.5 and 45 degrees of tilt. My mistake.
- Fix: a 14 x 5.8 mm window in the top plate above the lens. Its front bar is 3.9 mm, which I kept to protect the lens.
- I also removed the 0 to 360 degree limit from the motor joints, because a motor turns without a limit and the flight simulation needs that.
- Stated the arm's carbon as 52 GPa stiffness and 450 MPa strength (my estimates for ordinary cross-ply plate; the tool treats it as equally strong in every direction, which real plate is not).

## 11. Build 5: clean
- 638.5 g, 97 bodies, 0 overlaps. Picture 02 (the fourth panel is empty because I asked for three views).
- `no_collisions` with the camera swept 0 to 45 degrees: PASS (estimate). `mass < 700 g`: PASS (estimate).

## 12. Propeller clearance
- One prop angle proves little, so I tested the full circle that each prop tip sweeps: 2,400 points at 5 heights, for straight, unbent blades.
- Smallest gaps: tail mount 3.8 mm; top plate 3.9 mm; camera cage 4.2 mm; standoffs 9.7 mm; battery 13.1 mm; antenna 26.7 mm; arms 27.0 mm; strap 28.5 mm.
- I first wrote that the battery was farther away than all the others. That was wrong: the tool lists only the nearest part for each point, so the battery had not been measured. A review caught it, and I measured the battery and strap alone.
- Gaps between still parts: camera to cage 0.3 mm on each side; camera to front standoff 0.77 mm; camera to top plate 0.77 mm at 30 degrees, before the lens window; battery to strap 0.1 mm; battery to the nearest screw head 3.7 mm (front), 6.0 mm (sides).
- Not tested: blades that bend in hard turns.

## 13. Stress tests on one arm
Limits were chosen before solving. Both bolt holes are held rigidly. Static loads only, equal strength in all directions, 450 MPa assumed.

| Test | Load | Needed | Result |
|---|---|---|---|
| Arm at full throttle | 15 N up, 0.2 N m twist | factor 3, under 1.5 mm bend | Estimated pass: factor 24.4, 0.208 mm |
| Hard flat landing | 250 N up at one motor | factor 1.5 | Estimated pass, 0.03 above the limit: factor 1.53, 3.46 mm, 293 MPa |
| Hit gate | 1500 N sideways at the arm tip | factor 1, set as "may fail" before solving | NOT MET: factor 0.634, 711 MPa at the outer bolt hole. The arm is expected to break near 950 N |

- My mistake in the first run: the force was spread over the whole arm face, so its middle was 67 mm out, not 113 mm. That gave false factors of 51.5 (throttle) and 3.4 (landing). I moved the load to the four motor screw holes and ran both again. The table has the second results.
- That rerun first gave NO ANSWER, because the tool saw that the load had moved. I checked the new places and ran it again with `checked`.
- The 250 N landing load is my estimate. My load list says 700 N for each arm (2800 N shared by four). I used less because the bolt heads under the body are 1.35 mm above the ground when it stands on its feet, so the body should touch down and take the rest. At 700 N on one arm, the same result scales to a factor of about 0.55: a landing on one arm can break it.
- I did not thicken the arm. It is meant to be the cheap part that breaks, and two bolts free it.

## 14. Try it: flight simulation
- Run 1, failed: the landing pad overlapped the drone's feet by up to 7 mm, and the scene was too slow to play. The flight itself worked.
- Run 2: flew, but took 192% of real time, and the camera swung from 30 to 0 degrees because nothing held it. A motor-speed slider changed nothing (12,000 to 34,000 rpm gave the same flight), so I removed it.
- One run also stopped on a wrong input name: `main.mass` does not exist, `all.mass` does.
- Fixes: made the pad a drawing only; gave parts simple contact shapes; gave the camera hinge 0.15 N m of grip (my estimate).
- Run 3: both scenes met their stated ends. "Fly the gate" takes off to 1.2 m, passes a gate 3 m ahead, and lands upright at 4.6 m. It took 65% of real time. "Swap battery" slides the pack out through the strap.
- Highest speeds: 8,931 to 9,405 rpm, 1.9 to 2.1 N and 20 to 24 W for each motor. Run 2 leaned by up to 13.7 degrees. The two rear motors ran faster because the center of gravity is 4 mm behind the motors' center.
- The tool's guide says its air figures can be off by a factor of two or more. Do not tune the game's thrust from them.
- Picture 03. The tool's picture draws scenery roughly; the page draws it better.

## 15. Final build and save
- 642.3 g (the TPU parts became heavier when I stated 3 walls and 40% infill), 97 bodies, 0 overlaps. Picture 04. `design.finish` reported no errors.
- Saved version: `1798518639-4a10`.
- `no_collisions()` with all joints turning: UNKNOWN. The tool could look through only 19% of the travel of two props. By hand: motors are 160 mm apart and props are 129.5 mm across, so the discs stay 30.5 mm apart. Section 12 covers props against the frame.

## 16. Export and mass properties
- `model.export` wrote STEP, JSON and one STL. It gives masses but no center of gravity or inertia, so I calculated those from its meshes with `source/mass_properties.py`.
- The first total was 646.4 g, 4.1 g over the tool's figure: the export lists printed parts as solid. I put in the tool's 3.3 g and 7.0 g for them, which gives 642.1 g.
- Checks: each mesh volume is within 3% of the tool's volume. The battery's inertia is 1.286e-4, 5.78e-5 and 1.142e-4 kg m2, against 1.297e-4, 5.83e-5 and 1.157e-4 for a plain box of its size and mass.
- The final files, tests included, were already saved in version `1798518639-4a10`. The export changed nothing in the design.

## 17. Not done
- The battery lead is not drawn. Its way from the pack to the plug passes between the rear props, so it must be tied down.
- The strap is not simulated in "Swap battery"; the pack passes through it.
- The square cage slots and the tight notch beside each motor pad are not fixed for cutting.
- The type's own safety check (only the main agent may start it).
- Build it tab, battery comparison, drawings, wiring, vibration, repeated load, screw loosening, and a crash simulation that moves.
- Nothing here has been built or flown.

# For the game

**Files.** `export/siskin5.step` (exact shapes, assembled), `export/siskin5.json` (a triangle mesh for each shape, plus each part's name, color, mass and placement matrix), `export/mass_properties.json` (mass, center, inertia for each part and rotor). `source/mass_properties.py` makes the last one.

**Export formats.** Tried and written: STEP, JSON, and STL of one part (`prop_2`, in its own axes). The help also lists 3MF, STL, PDF, SVG and DXF from the Build it tab; not tried. It lists no FBX, glTF/GLB, OBJ or USD. So Unreal needs either STEP through its Datasmith CAD import, or a converter from the JSON. Neither route has been tried. Have someone qualified check the design before anybody builds from these files.

**Axes and units.** Millimeters, right-handed. Z up, nose toward -Y, the drone's left is +X. Origin: middle of the frame, on the underside of the bottom plate; the feet reach z = -3 mm. Unreal uses centimeters, left-handed, X forward, Z up. My conversion, not tested in Unreal: `X_ue = -y/10`, `Y_ue = -x/10`, `Z_ue = z/10`. This changes handedness, so triangle winding must be reversed.

**Pose in the exported files.** Motors 1 to 4 are at 20, 70, 15 and 50 degrees, and the camera is at 30. Set each part to zero with its axis before you animate it.

**Whole drone** (each part taken as uniform inside; bought-part masses are my estimates)

| | Mass | Center of gravity (mm) | Ixx pitch | Iyy roll | Izz yaw |
|---|---|---|---|---|---|
| Ready to fly | 642.1 g | (0.0, 4.0, 31.7) | 0.002156 kg m² | 0.001815 kg m² | 0.003174 kg m² |
| Battery out, strap on | 437.1 g | (0.0, 5.8, 17.0) | 0.001727 kg m² | 0.001460 kg m² | 0.003056 kg m² |

Inertia is about the center of gravity. The largest other term is Iyz: 4.2e-6 ready to fly, -3.2e-5 without the battery. The sum is 0.2 g below the tool's 642.3 g because the printed masses are rounded.

**Parts that spin.** Joints `motor_1` to `motor_4` turn about vertical axes through these points. Positive is counterclockwise from above.

| Motor | Place | Axis (x, y) mm | Direction from above | Parts that turn |
|---|---|---|---|---|
| 1 | rear right | (-80, 80) | clockwise | `bell_1`, `prop_1`, `prop_nut[0]` |
| 2 | front right | (-80, -80) | counterclockwise | `bell_2`, `prop_2`, `prop_nut[1]` |
| 3 | rear left | (80, 80) | counterclockwise | `bell_3`, `prop_3`, `prop_nut[2]` |
| 4 | front left | (80, -80) | clockwise | `bell_4`, `prop_4`, `prop_nut[3]` |

Each rotor: 22.0 g, 6.11e-6 kg m² about its axis, center at z = 23.8 mm. The prop seat is at z = 27.5 mm and the blades sweep z = 27.3 to 36.2 mm, radius 64.75 mm. The origin of each bell and prop file lies on the axis.

**Other parts that move.** `camera`: joint `camera_angle`, 0 to 45 degrees up, drawn at 30, about the axis (-1, 0, 0) through (0, -52, 22.5); its file origin is on that axis. The lens front is about 13 mm ahead of it. `battery`: comes off; file origin at the middle of its underside, (0, 0, 40) in the drone; slides out toward -Y.

**Masses, each**

| Part | g | Part | g |
|---|---|---|---|
| `battery` | 205 | `arm[0..3]` | 18.6 |
| `stator[0..3]` | 16 | `mid_plate` | 13.6 |
| `bell_1..4` | 17 | `top_plate` | 12.3 |
| `prop_1..4` | 4.4 | `bottom_plate` | 6.5 |
| `esc` (with wiring) | 38 | `bumper[0..3]` | 3.3 |
| `video_tx` | 21 | `tail_mount` | 7.0 |
| `battery_plug` (with capacitor) | 20 | `cage_left`, `cage_right` | 1.5 |
| `flight_controller` (with receiver) | 11 | `strap` | 3.5 |
| `camera` | 9 | `battery_pad` | 2.3 |
| `antenna` | 6 | standoffs, 8 | 1.0 |

Screws and nuts are the rest; each is in `mass_properties.json`. `stator[0]` is under motor 3, `[1]` under 1, `[2]` under 2, `[3]` under 4.

**Bridge to the game.** The four rotor axes, spin directions, masses and inertia are the inputs that a flight model needs. Thrust and drag against speed are missing; take them from a published test of a 5.1 x 4.5 x 3 prop.

# Missing from this record
- Pictures of Try it runs 1 and 2, for the same reason as the next line.
- Pictures of builds 1 to 3. Each build wrote over the same file. Sections 6 to 8 give their errors from the tool's output.
- Any picture of the placeholder sketch, and the tool output from before 20:15.
