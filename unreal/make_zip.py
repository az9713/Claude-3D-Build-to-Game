"""Makes the ZIP for a GitHub Release from the result of package.bat. Run: python -X utf8 unreal/make_zip.py
Unreal writes the folder of its installation into the program, with the Windows user name in it. The game does not use this text.
This script replaces the name with x characters of the same length, so that nothing in the program moves."""
import getpass, zipfile
from pathlib import Path

here = Path(__file__).parent / "Package"
game = here / "Shipping/Windows"
target = here / "siskin-fpv-simulator-windows.zip"
name = getpass.getuser()

exe = game / "SiskinSim/Binaries/Win64/SiskinSim-Win64-Shipping.exe"
data = exe.read_bytes()
for coding in ("ascii", "utf-16-le"):
    old, new = f"\\Users\\{name}\\".encode(coding), f"\\Users\\{'x' * len(name)}\\".encode(coding)
    print(coding, data.count(old), "places changed")
    data = data.replace(old, new)
exe.write_bytes(data)

with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
    for f in sorted(game.rglob("*")):
        if f.is_file() and not f.name.startswith("Manifest_"): z.write(f, Path("Siskin5") / f.relative_to(game))
print(target.name, round(target.stat().st_size / 1e6), "MB")
