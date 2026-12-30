# Siskin 5 simulator in Unreal Engine 5.9

This page is for work on the game. To play it only, use the download in the [main README](../README.md).

Two maps: a flat test field with four gates, and the first part of the real map (lake shore and start of the forest).

## Start

- Lake and forest: double-click `play_shore.bat`.
- Test field: double-click `play.bat`.

Close the window to stop.

## Keys

| Key | Function |
|---|---|
| W / S | Height hold on: climb / descend. Height hold off: throttle up / down. The throttle stays where you leave it. |
| A / D | Turn left / right |
| Arrow keys | Lean forward, back, left, right |
| M | Change between angle mode and acro mode |
| H | Height hold on / off |
| C | Change between the FPV camera and the chase camera |
| R | Go back to the start pad |
| T | Automatic tour on / off |
| + / - | Faster / slower, in steps of 25 % |
| Esc | In turn: menu, mouse free for other windows, back in the game |

The menu has: continue, back to the start, automatic tour, speed, camera, flight mode, height hold, map, quit. It also shows the keys. Use the mouse, or the up and down arrow keys and Enter. On the speed row, the left and right arrow keys also work.
The flight stands still while the menu is open. A change of the map starts the flight again with the standard settings.

When the mouse is free, the game goes on and shows "Mouse is free. Click here to fly". Work in other windows, then click in the picture (or press Esc) to go back.

## Automatic tour

Press T. The drone flies a closed path again and again until you stop it: 73 s for one lap of the lake and forest, 12 s for the test field.
Press W, S, A, D or an arrow key to take control at that place. T or R also stops the tour.
Speed: 25 to 200 % for the tour. In your own flight in angle mode, a speed below 100 % makes the arrow keys lean the drone less, so it flies slower. Above 100 % changes only the tour.
The paths are in `SiskinSim/Content/Tour`. After a change of the map, run `python -X utf8 map/tour.py` in the folder `drone-sim`. No build is necessary.

With height hold on, release W and S to keep the height. In angle mode, release the arrow keys to level the drone.
The motors stop when the drone is on the ground with low throttle. Press W to take off.
Height hold off: press W for about 0.5 s to start to climb.
In acro mode, set height hold to off before you roll upside down.

## Fly with the iPhone

The picture stays on the computer screen. The phone shows two sticks and four buttons.

1. Double-click `phone.bat`. A window shows one or more addresses. Keep the window open.
2. If Windows asks about network access for Node.js, allow it.
3. Double-click `play.bat`.
4. Connect the iPhone to the same Wi-Fi as the computer.
5. Open the Wi-Fi address in Safari, for example `http://<computer address>:8123`.
6. Turn the iPhone sideways. Wait until the page shows `Connected`.

| Stick | Function |
|---|---|
| Left, up / down | Height hold on: climb / descend, and the stick returns to the middle. Height hold off: throttle, and the stick stays. |
| Left, sideways | Turn |
| Right | Lean forward, back, left, right |

While the phone is connected, it replaces the keyboard sticks. The keys M, H, C and R continue to work.
If the link is lost for 0.5 s, the drone levels itself and holds its height. Then the keyboard has control.
In acro mode, a full phone stick gives 670 deg/s. The keyboard gives 185 deg/s.
Any device on the same network can open the page and take control of the drone. Close the `phone.bat` window when you do not use it.

Test without a phone: `python -X utf8 ../phone/test_phone.py`. It needs Playwright with WebKit.

## Build

Do this after each change in `SiskinSim/Source` or in `../flight`. Close the game first. In PowerShell, in this folder:

```
& "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Build\BatchFiles\Build.bat" SiskinSimEditor Win64 Development -Project="$PWD\SiskinSim\SiskinSim.uproject" -MaxParallelActions=6
```

## Make the Windows download

```
.\package.bat
```

This makes a program that runs without Unreal, in `Package/Shipping/Windows`. It takes 5 to 10 minutes. It is a final version: it writes no log. For a version with a log, use `.\package.bat Development`.
For a GitHub Release, run `python -X utf8 make_zip.py`. It removes the Windows user name from the program and makes `Package/siskin-fpv-simulator-windows.zip`.
Always start the program from the extracted ZIP and look at the picture: the first version had black shade, and the build reported no error.
The settings are in `SiskinSim/Config/DefaultGame.ini`. The first map of the program is `Shore` (`DefaultEngine.ini`). The window size at the first start is in `DefaultGameUserSettings.ini`.

## Make the drone meshes and the map again

Do this after a change in `../assets/siskin5.fbx`.
Warning: this replaces the map `Field`. Changes that you made to it in the editor are lost.

```
& "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$PWD\SiskinSim\SiskinSim.uproject" "-ExecutePythonScript=$PWD\setup_content.py" -RenderOffscreen -unattended
```

The measured sizes are in `SiskinSim/Saved/Logs/SiskinSim.log`, in the lines with `CHECK`.

## Make the lake and forest again

In PowerShell, in the folder `drone-sim`:

```
python -X utf8 assets/get_nature.py
python -X utf8 map/shore.py
$env:BLENDER_USER_RESOURCES = (New-Item -ItemType Directory -Force "$env:TEMP\blender-empty").FullName
"fir","saplings","plants","solids","land" | ForEach-Object { & "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup -P assets/make_nature.py -- $_ }
unreal\setup_shore.bat
```

The last step took about 12 minutes the first time. For one part only: `unreal\setup_shore.bat level`.
Results are in `SiskinSim/Saved/Logs/SiskinSim.log`, in the lines with `CHECK`.

Pictures and frame rate: `play_shore.bat -SiskinTour=<file> -TourShots=<folder> -TourHold=40`. `SiskinTour.h` explains the file. Ready files: `../map/shore-stops.txt` (24 pictures; use `-TourHold=90`, because the finest detail loads for some frames after a jump) and `../map/shore-fly.txt` (moving camera, use `-TourHold=1`).

Contact check: `play_shore.bat -SiskinTour=<full path>\assets\nature\build\contact.txt`. It moves a box as large as the drone through 120 trunks and down to the ground.
The log lines with `tour contact` must show at least 120 stops at `Fir_a`, `Fir_b` and `Fir_c` together, and stops at `Ground`.

## Automatic test flight

```
.\play.bat -SiskinAutoTest
```

The test presses the keys itself, checks the numbers and closes the game. It takes about one minute.
The results are in `SiskinSim/Saved/Logs/SiskinSim.log`, in the lines with `SISKIN`. The last one says `PASS` or `FAIL`.

- For new pictures, add `-SiskinShots=<full path of a folder>`.
- For a test without a window or graphics card, at exactly 30 frames per second, add `-nullrhi -benchmark -fps=30`.

## Make the video

```
.\play_shore.bat -SiskinVideo=<full path of an empty folder> -benchmark -fps=30 -RenderOffscreen
```

This writes 1,651 pictures (55 s): the menu, then the tour. Then, with ffmpeg: `ffmpeg -framerate 30 -i %05d.png -pix_fmt yuv420p -c:v libx264 -preset slow -crf 28 -movflags +faststart tour.mp4`.

## Files

- `package.bat`: makes the Windows download.
- `SiskinSim/Content/Tour/`: the paths of the automatic tour, made by `../map/tour.py`.
- `SiskinSim/Source/SiskinSim/SiskinPawn.cpp`: keys, height hold, ground contact, cameras, screen text. The menu is there too. The keyboard settings are at the top.
- `SiskinSim/Source/SiskinSim/SiskinAutoTest.cpp`: the test flight.
- `SiskinSim/Source/SiskinSim/SiskinTour.cpp`: camera tour for pictures and frame rate.
- `setup_shore.py`: imports the scans, and makes the materials and the map `Shore`.
- `setup_content.py`: imports the drone and makes the map.
- `../flight/SiskinFlight.h`: the flight model. The build reads it from there. There is no copy.
