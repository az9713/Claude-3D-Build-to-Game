# Handoff: FPV drone simulator

Updated December 29, 2026. Read this first in a new session. Then read `JOURNEY-NOTES.md` (plans, reasons, open ideas) and `process/design-log.md` (drone design).

## Goal
A realistic FPV drone simulator in Unreal Engine 5.9. The drone comes from Claude 3D Builds. One model should supply both the picture and the flight physics.

## Finished
- Drone "Siskin 5" designed and saved in a private page. The link is in `.ignore/private.md`, which is only on the development computer.
- Exports in `process/export/`: STEP, JSON meshes, one STL, `mass_properties.json`. Source in `process/source/`.
- Flight model in `flight/`: `SiskinFlight.h` (C++, no Unreal types), tested with `flight\test.bat`: 0 failed. Hover, free fall, angle mode, acro mode, and the same flight at 30, 60 and 120 frames per second. Results and estimates: `JOURNEY-NOTES.md`.
- After a change in the design export, run `python -X utf8 flight/make_params.py`, then `flight\test.bat`.
- Game meshes: `assets/siskin5.fbx`, made by `assets/make_fbx.py` in Blender 5.3. Read back and measured: propeller 129.55 mm, motor 1 to 2 160.004 mm. Before you run it, set `BLENDER_USER_RESOURCES` to an empty folder (reason: script header; not tested).
- Unreal Engine 5.9 is installed: `%USERPROFILE%\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe`.
- Unreal project `unreal/SiskinSim`: flies with the keyboard in a flat field with four gates. Start: `unreal/play.bat`. Keys, build and test commands: `unreal/README.md`. The automatic test flight passes, with the same end position at 30, 60 and 120 frames per second.
- Automatic tour without end (key T) and speed control (+ / -). Paths: `map/tour.py` writes `tour-Shore.txt` and `tour-Field.txt` in `unreal/SiskinSim/Content/Tour`. Run it again after each new map part, and add the new part to the path.
- Game menu, key Esc: continue, back to the start, automatic tour, speed, camera, flight mode, height hold, map, quit, and the key list. Esc again: mouse free for other windows, the game goes on. Esc or a click: back in the game. In `SiskinPawn.cpp`. The automatic test flight checks it.
- iPhone touch sticks: `unreal/phone.bat`, page and program in `phone/`. `phone/test_phone.py` passes in WebKit on this computer. Not tested on a real iPhone.
- Overhead map plan: `docs/map-plan.html`, made by `map/plan.py` (gate coordinates are in it). Approved December 29, 2026.
- Public repository: https://github.com/az9713/Claude-3D-Build-to-Game. Web pages from `docs/`: https://az9713.github.io/Claude-3D-Build-to-Game/ (development journey), `cad-to-game.html` (use of the 3D design in the game, workflow diagram `img/workflow.svg`) and `map-plan.html`. Edit these pages directly. Private details are only in `.ignore/private.md`, which git ignores.
- Windows download: `unreal/package.bat`, then `unreal/make_zip.py`, then a GitHub Release. Release v0.1.0 is online (664 MB). Always test the extracted ZIP by eye.
- Video: `docs/tour.mp4`, made with `-SiskinVideo` (see `unreal/README.md`). The README plays a shorter copy (33 s, 9.4 MB) that is stored by GitHub as an attachment, not in git. GitHub plays a video in a README only from such an address, with a limit of 10 MB.
- The maps and models (`Content`, 524 MB) are not in git, because scripts make them.
- After each new map part: make a new download and release, new pictures in `docs/img/`, and update `README.md` and `docs/index.html`.

## Numbers for the flight model
- Mass 642 g. Center of gravity (0, 4.0, 31.7) mm, 4 mm behind the motor center. Bought-part masses are estimates.
- Inertia, kg m2: pitch 0.002156, roll 0.001815, yaw 0.003174. One rotor: 6.11e-6.
- Motors 1 and 4 turn clockwise from above, 2 and 3 counterclockwise.
- Design axes: Z up, front toward -Y, mm. Unreal: Z up, X forward, cm.
- Do not take thrust from the Try it tab: its air figures can be wrong by a factor of two or more. Use motor and propeller test data.
- One arm is estimated to break near 950 N sideways. Possible crash-damage threshold.

## Hazard check: done, no part changed
Five faults must be corrected before any real build (list in `JOURNEY-NOTES.md`). They do not affect the simulator. The user has not decided on the corrections.

## Decided
Map route "Day into Night": approved by the user on December 28, 2026.

## First part of the map: built December 29, 2026. The user: "realistic enough for now". Sky and shore edge corrected on the same day
Lake shore and start of the forest (gates 4 to 6), map `/Game/Shore`. Start: `unreal/play_shore.bat`. Pictures: `unreal/shots-shore/`. Camera places for pictures and frame rate: `map/shore-stops.txt`, `map/shore-fly.txt`.
- Make it again, in this order: `assets/get_nature.py`, `map/shore.py`, `assets/make_nature.py` (Blender), `unreal/setup_shore.bat`. Commands: `unreal/README.md`.
- Moving camera flight, 1280x720, 4 GB laptop card: 51 to 73 frames per second in different runs. Probable reason: other programs that run at the same time. Graphics memory for the whole computer: 2.9 to 3.4 GB of 4 GB.
- `Field.umap` and `setup_content.py` are not changed. Test flight on Field: PASS at 30, 60 and 120 frames per second.

## Next task
Build the rest of the map with the same method. Not started. Build one part at a time and show pictures of each part.
1. Build the other parts from `map/plan.py` with the same method: extend `map/shore.py` and `setup_shore.py`. North of y = 330 m the hills are placeholders.
2. The dive from gate 9 to gate 10 needs 5.4 m/s down at 15 m/s forward. Height hold descends at 2 m/s (`DescendSpeed` in `SiskinPawn.cpp`).
3. Graphics memory is the tightest limit: 0.6 to 1.1 GB is free. Measure after each part.
- Open questions for the user: the feel of the keyboard flight, and the iPhone test.
- Keep `assets/nature/src` and `build` until the map is complete. Cleanup list: end of `JOURNEY-NOTES.md`.

## Then
1. Display, crash card, sounds.
2. Workbench menu (battery, propellers, colors, as in the video): not started. The user has not asked for it. It needs thrust data for each part.

## Rules
- Ask before any paid service. ElevenLabs: the user offered credits; show the sound list and cost first. Runpod: last resort; show the hourly price and wait for approval.
- No API keys expected. Never ask for a key in chat.
- Record decisions, issues and results in `JOURNEY-NOTES.md` without being asked.
- Graphics card: laptop card with 4 GB. Keep the scene light.
