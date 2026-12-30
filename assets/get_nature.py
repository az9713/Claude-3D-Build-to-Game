"""Downloads the free scans for the map into assets/nature/src. Run: python -X utf8 assets/get_nature.py
Models, textures and sky: Poly Haven, CC0 (public domain), https://polyhaven.com/license
Mountains: real heights around Grand Teton, Wyoming (USGS data in the open "Terrain Tiles" set on AWS)."""
import hashlib, json, math, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

MODELS = """fir_tree_01 fir_sapling_medium fir_sapling fern_02 shrub_03 grass_medium_01 grass_medium_02 dead_tree_trunk dead_tree_trunk_02
tree_stump_01 dry_branches_medium_01 bark_debris_01 pine_roots rock_moss_set_01 rock_moss_set_02 boulder_01""".split()
TEXTURES = "forest_ground_04 forrest_ground_01 forest_leaves_02 ganges_river_pebbles river_small_rocks aerial_rocks_02 mossy_rock".split()
SKY = "table_mountain_2_puresky"
SRC = Path(__file__).parent / "nature" / "src"


def fetch(url):
    for i in range(5):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "asset-downloader/1.0"}), timeout=120).read()
        except OSError:
            if i == 4: raise
            time.sleep(2 * i + 1)


def save(job):
    url, path, md5 = job
    if path.exists() and hashlib.md5(path.read_bytes()).hexdigest() == md5: return
    data = fetch(url)
    assert hashlib.md5(data).hexdigest() == md5, path
    path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)


def poly_haven():
    info = lambda name: json.loads(fetch("https://api.polyhaven.com/files/" + name))
    for name in MODELS:
        x = info(name)["blend"]["2k"]["blend"]
        yield x["url"], SRC / name / f"{name}.blend", x["md5"]
        for n, i in x["include"].items():
            assert ".." not in n; yield i["url"], SRC / name / n, i["md5"]
    for name in TEXTURES:
        f = info(name)
        for kind, end in ("Diffuse", "jpg"), ("nor_dx", "png"), ("arm", "png"), ("Displacement", "png"):
            x = f[kind]["2k"][end]; yield x["url"], SRC / name / f"{name}_{kind}.{end}", x["md5"]
    x = info(SKY)["hdri"]["4k"]["hdr"]; yield x["url"], SRC / SKY / f"{SKY}.hdr", x["md5"]


def mountains(lat=43.757, lon=-110.722, z=12):                          # east shore of Jenny Lake
    import io
    import numpy as np
    from PIL import Image
    n = 2 ** z; X = (lon + 180) / 360 * n; Y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    x0, y0, H = int(X) - 2, int(Y) - 2, np.zeros((1280, 1280), "f4")
    for i in range(5):
        for j in range(5):
            p = np.asarray(Image.open(io.BytesIO(fetch(f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x0 + i}/{y0 + j}.png"))).convert("RGB")).astype(float)
            H[j * 256:j * 256 + 256, i * 256:i * 256 + 256] = p[..., 0] * 256 + p[..., 1] + p[..., 2] / 256 - 32768
    np.savez(SRC / "teton.npz", H=H, px=40075016.7 * math.cos(math.radians(lat)) / n / 256, cx=(X - x0) * 256, cy=(Y - y0) * 256)


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as e: list(e.map(save, poly_haven()))
    if not (SRC / "teton.npz").exists(): mountains()
    print("ready:", SRC)
