# Siskin 5: FPV drone simulator

Fly a small racing drone over a mountain lake and between the trees of a fir forest. The game runs on Windows, with the keyboard.

https://github.com/user-attachments/assets/66655d50-f685-4e14-8db5-1d13a3476119

The video shows the menu, then the automatic tour (33 seconds, no sound). If it does not play here, open the [55-second version](https://az9713.github.io/Claude-3D-Build-to-Game/tour.mp4).

**[Download the game for Windows](https://github.com/az9713/Claude-3D-Build-to-Game/releases/latest)** · **[Read the development journey](https://az9713.github.io/Claude-3D-Build-to-Game/)** · [See the map plan](https://az9713.github.io/Claude-3D-Build-to-Game/map-plan.html)

This project was inspired by the video **["GPT-Ada | Building an FPV Drone Flight Simulator"](https://www.youtube.com/watch?v=CO84menYJfw) by fal**. The drone, the code and the maps here are separate work. No file from the video is used.

One idea is different: Claude designed the drone as a CAD model (a computer design with real sizes and materials). The same file gives the game the shape of the drone, its mass and its balance. **[See how the CAD file becomes the game](https://az9713.github.io/Claude-3D-Build-to-Game/cad-to-game.html)**, with links to the code.

## Play the game

1. Open the [latest release](https://github.com/az9713/Claude-3D-Build-to-Game/releases/latest) and download `siskin-fpv-simulator-windows.zip` (664 MB).
2. Right-click the ZIP file and select **Extract All**.
3. Open the new folder and double-click `SiskinSim.exe`. The game opens in a window. At the first start, trees and light need up to one minute to load completely.
4. If Windows shows "Windows protected your PC", the reason is that the program has no paid signature. Select **More info**, then **Run anyway**, if you trust this source.
5. Click in the game picture. Hold **W** to take off.
6. To watch without flying, press **T**. The drone flies a tour that does not end.

You do not need Unreal Engine or an account.

**Your computer:** Windows 10 or 11 (64-bit), and a graphics card with DirectX 12 and at least 4 GB of memory. The game was tested on one computer only: a Windows 11 laptop with a 4 GB NVIDIA card. The lake map ran there at 51 to 73 frames per second at 1280 x 720.

If Windows says that a component is missing, start `Engine\Extras\Redist\en-us\vc_redist.x64.exe` in the game folder.

## All keys

| Key | Function |
|---|---|
| W / S | Climb / descend. Release both to keep the height. |
| A / D | Turn left / right |
| Arrow keys | Lean and fly forward, back, left, right. Release them to level the drone. |
| T | Automatic tour on / off |
| + / - | Faster / slower, 25 % for each press, from 25 % to 200 % |
| C | Change between the camera on the drone and the camera behind it |
| M | Change between angle mode (easy) and acro mode (difficult) |
| H | Height hold on / off |
| R | Back to the start |
| Esc | In turn: menu, free mouse, back in the game |
| Alt + Enter | Full screen on / off |

## The menu

![The game menu](docs/img/menu.jpg)

Press **Esc** to open it. The flight stands still while it is open. Use the mouse, or the up and down arrow keys and Enter.

| Row | Function |
|---|---|
| Continue | Closes the menu |
| Back to the start | Puts the drone back at its start place |
| Automatic tour | On / off |
| Speed | 25 % to 200 %. The left and right arrow keys also change it. |
| Camera | On the drone / behind the drone |
| Flight mode | Angle (easy) / acro |
| Height hold | On / off |
| Map | Lake and forest / test field. A change starts the flight again. |
| Quit the game | Closes the game |

**To work in other windows while the game continues:** press Esc two times. The menu closes and the mouse is free. To go back, click in the game picture or press Esc again.

## Flight tips

- **Start easy.** Keep angle mode and height hold on. Set the speed to 50 % with the **-** key. The arrow keys then lean the drone less.
- **Speed above 100 %** changes only the tour, not your own flight.
- **Take control in the tour.** Press W, S, A, D or an arrow key. You fly from that place.
- **Height hold off:** W and S change the throttle, and it stays where you leave it. Press W for about 0.5 s to start to climb.
- **Acro mode:** the drone keeps its lean when you release the keys. Set height hold to off before you roll upside down.
- **On the ground**, the motors stop at low throttle. Press W to take off again.

## What the CAD design does in your flight

The design is not only a picture. When you fly, the game calculates each movement with it:

- **Mass (0.642 kg):** how quickly the drone climbs.
- **Balance point and propeller positions:** how much each motor must push. The rear motors turn about 5 % faster in hover.
- **Resistance to rotation:** how quickly the drone leans and turns.
- **Area from the front, side and top:** how strongly the air slows it.
- **Outer size:** when it touches the ground or a tree.

The automatic tour uses only the shape, because it follows a fixed path. The strength of the motors comes from a published motor test, not from the design. [All details, with links to the code](https://az9713.github.io/Claude-3D-Build-to-Game/cad-to-game.html#play).

## From the 3D design to the game

[![Diagram of the workflow. Claude Code directs all steps. Claude 3D Builds designs the drone. Python takes the numbers for the C++ flight model, and Blender takes the shapes for Unreal Engine. Python and Blender also prepare free scans for the maps. Unreal Engine makes the game and the Windows program.](docs/img/workflow.svg)](https://az9713.github.io/Claude-3D-Build-to-Game/cad-to-game.html#flow)

The small text on the arrows names the files. [Read about each step](https://az9713.github.io/Claude-3D-Build-to-Game/cad-to-game.html#steps).

## The views

![View from the drone over the lake](docs/img/lake.jpg)

| | |
|---|---|
| ![Forest path](docs/img/forest.jpg) The start of the forest, camera on the drone | ![Drone from behind](docs/img/chase.jpg) The automatic tour, camera behind the drone |
| ![Shore](docs/img/shore.jpg) Clear water at the shore | ![Gate](docs/img/gate.jpg) Gate 4, an arch of driftwood |
| ![Test field](docs/img/field.jpg) The test field with four gates | ![Drone model](docs/img/drone.jpg) The drone in the CAD tool |

## Fly with an iPhone (optional)

The picture stays on the computer. The phone shows two touch sticks and four buttons. This was tested in Safari's engine on a computer, not on a real iPhone.

1. Install [Node.js](https://nodejs.org) on the computer.
2. Download the code of this page (**Code**, then **Download ZIP**) and extract it.
3. Double-click `unreal\phone.bat`. A window shows one or more addresses. Keep it open.
4. If Windows asks about network access for Node.js, allow it.
5. Start the game.
6. Connect the iPhone to the same Wi-Fi as the computer.
7. Open the address in Safari and turn the phone sideways.

Any device on the same network can open the page and control the drone. Close the `phone.bat` window when you do not use it.

## What is finished

The map will become a loop with 12 gates, from a cabin through a forest and a cave into the night ([plan](https://az9713.github.io/Claude-3D-Build-to-Game/map-plan.html)). The lake shore and the start of the forest are finished, with gates 4 to 6.

Not in the game yet: the other parts of the map, sounds, damage after a crash, and wind in the trees. The drone lands on the water as on a floor.

**Do not build the real drone from the files in `process/`.** A check found five faults, and one of them can cause a battery fire. They are listed in [JOURNEY-NOTES.md](JOURNEY-NOTES.md). They do not affect the game.

## Build it from the code

You need Windows, Unreal Engine 5.9, Visual Studio Build Tools 2022 with C++, Blender 5.3 and Python 3 with NumPy, Pillow and OpenCV. The maps and models are not in this repository, because scripts make them. All commands are in [unreal/README.md](unreal/README.md).

| Folder | Content |
|---|---|
| `flight/` | Flight model in C++, with its own test (`flight\test.bat`) |
| `unreal/` | The game, the scripts that make the maps, and the script for the Windows download |
| `map/` | Map layout, route check and tour path |
| `assets/` | Scripts that get and prepare the free scans, and the drone as FBX |
| `phone/` | Touch sticks for the iPhone |
| `process/` | The CAD design of the drone, its exports and the design log |
| `docs/` | The web pages: development journey, from CAD file to game, and map plan |

## Credits

- Inspiration: [fal](https://www.youtube.com/watch?v=CO84menYJfw), "GPT-Ada | Building an FPV Drone Flight Simulator", December 28, 2026.
- Trees, plants, rocks, ground pictures and sky: [Poly Haven](https://polyhaven.com), license CC0.
- Mountain heights: U.S. Geological Survey, through [AWS Terrain Tiles](https://registry.opendata.aws/terrain-tiles/).
- Made with Unreal Engine. Unreal is a trademark or registered trademark of Epic Games, Inc.
- Design, code and documents: made with Claude (Claude Code and Claude 3D Builds).
