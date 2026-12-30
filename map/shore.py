"""Lake shore and start of the forest (gates 4 to 6). Run: python -X utf8 map/shore.py  -> writes assets/nature/build:
textures (T_*.png), the ground and the mountains (*.npz) and where each scan stands (place.json).
Meters, as in plan.py: x = east, y = north, z = height above the lake."""
import json, math, os, sys
from pathlib import Path
os.environ["OPENCV_IO_ENABLE_OPENEXR"] = "1"
import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import plan
NATURE = Path(__file__).parents[1] / "assets" / "nature"
SRC, OUT = NATURE / "src", NATURE / "build"
rng = np.random.default_rng(7)
ROUTE = np.array([q[:3] for q in plan.R])
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def noise(x, y, size, seed, octaves=4):
    """Soft random values, about -1 to 1. size = width of the largest bumps in m."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    total, amp = np.zeros(np.broadcast(x, y).shape), 1
    for o in range(octaves):
        g = np.random.default_rng(seed + o).uniform(-1, 1, (256, 256))
        u, v = x / size * 2 ** o, y / size * 2 ** o
        i, j = np.floor(u).astype(int), np.floor(v).astype(int)
        f, h = u - i, v - j
        f, h = f * f * (3 - 2 * f), h * h * (3 - 2 * h)
        at = lambda a, b: g[a % 256, b % 256]
        total += amp * ((at(i, j) * (1 - f) + at(i + 1, j) * f) * (1 - h) + (at(i, j + 1) * (1 - f) + at(i + 1, j + 1) * f) * h)
        amp /= 2
    return total


def shore(x, y):
    """Distance from the water line in m, about. Positive = land."""
    cx, cy, a, b = plan.LAKE
    dx, dy = (x - cx) / a, (y - cy) / b
    e = np.hypot(dx, dy) + 1e-9
    return (e - 1) * e / (np.hypot(dx / a, dy / b) + 1e-9) + 5 * noise(x, y, 45, 11, 2) + 1.6 * noise(x, y, 9, 21, 3)


def to_route(x, y):
    p = np.stack([np.ravel(x), np.ravel(y)], 1)
    best = np.full(len(p), 1e9)
    for q in ROUTE[::3, :2]:
        best = np.minimum(best, np.hypot(*(p - q).T))
    return best.reshape(np.shape(x))


DEM = np.load(SRC / "teton.npz")
TURN = math.radians(111)               # turn the real mountains, so that Grand Teton stands in the north


def dem(x, y):
    """Real height at a map point, above the real lake."""
    e, n = x * math.cos(TURN) - y * math.sin(TURN), x * math.sin(TURN) + y * math.cos(TURN)
    u, v = np.clip(DEM["cx"] + e / DEM["px"], 0, 1278), np.clip(DEM["cy"] - n / DEM["px"], 0, 1278)
    i, j = u.astype(int), v.astype(int)
    f, h, H = u - i, v - j, DEM_H
    return (H[j, i] * (1 - f) + H[j, i + 1] * f) * (1 - h) + (H[j + 1, i] * (1 - f) + H[j + 1, i + 1] * f) * h - 2067


DEM_H = DEM["H"]


def ground(x, y):
    d, near = shore(x, y), smooth(30, 6, to_route(x, y))
    z = np.where(d < 0, np.maximum(0.10 * d, -5), 0.055 * np.clip(d, 0, 6) + 0.35 * smooth(5, 14, d))
    land = smooth(4, 16, d)
    z = z + land * (0.28 * noise(x, y, 14, 31, 3) * (1 - 0.5 * near) + 0.05 * noise(x, y, 1.6, 41, 2))
    z = z + (1 - near) * land * (0.5 + 0.7 * noise(x, y, 30, 51, 2)) + 0.05 * np.maximum(x - 165, 0) * smooth(165, 260, x)
    # Placeholder hills where the canyon, the ridge and the cave come later.
    for hx, hy, r, h in ((-10, 440, 75, 42), (-150, 350, 70, 34), (110, 480, 90, 26)):
        z = z + (h * np.exp(-((x - hx) ** 2 + (y - hy) ** 2) / r ** 2) * (1 + 0.35 * noise(x, y, 60, 61, 4))
                 * smooth(10, 60, d) * smooth(330, 375, np.where(x > 40, y, 400)))
    ix, iy = plan.ISLAND
    z = np.maximum(z, 2.4 * np.exp(-((x - ix) / 11) ** 2 - ((y - iy) / 6) ** 2) - 0.9 + 0.15 * noise(x, y, 5, 71, 3)
                   - 5 * smooth(14, 45, np.hypot(x - ix, y - iy)))
    far = smooth(450, 680, np.hypot(x, y - 150))
    return z * (1 - far) + (dem(x, y) + 2) * far


def axis(lo, hi, step, a, b):
    """Grid lines: every `step` m between lo and hi, wider and wider outside, to a and b."""
    out, s = list(np.arange(lo, hi, step)), step
    while out[-1] < b:
        s = min(s * 1.05, 8); out.append(out[-1] + s)
    s = step
    while out[0] > a:
        s = min(s * 1.05, 8); out.insert(0, out[0] - s)
    return np.array(out)


def grid_mesh(name, x, y, z, color, keep=None):
    n, m = x.shape
    i = np.arange(n * m).reshape(n, m)
    q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
    if keep is not None:
        q = q[keep.ravel()[q].any(1)]
    used, q = np.unique(q, return_inverse=True)
    np.savez(OUT / f"{name}.npz", p=np.stack([x, y, z], -1).reshape(-1, 3)[used].astype("f4"), q=q.reshape(-1, 4),
             c=color.reshape(-1, 4)[used].astype("f4"))
    print(name, len(q.reshape(-1, 4)), "squares")


def terrain():
    """Vertex colors. Ground: pebbles, moss, trodden path. Mountains: forest, snow."""
    x, y = np.meshgrid(axis(45, 165, 0.45, -700, 700), axis(150, 330, 0.45, -550, 850), indexing="ij")
    z, d = ground(x, y), shore(x, y)
    pebble = smooth(8, 3, d + 2.5 * noise(x, y, 5, 81))
    moss = smooth(-0.25, 0.5, noise(x, y, 11, 91)) * (1 - pebble)
    path = smooth(3.2, 0.8, to_route(x, y) + 0.8 * noise(x, y, 3, 95)) * (1 - pebble)
    grid_mesh("Ground", x, y, z, np.stack([pebble, moss, path, np.ones_like(z)], -1))
    s = np.arange(-13000, 13001, 30.0)
    x, y = np.meshgrid(s, s, indexing="ij")
    far, z = np.hypot(x, y - 150), dem(x, y)
    gx, gy = np.gradient(z, 30.0)
    slope, n = np.hypot(gx, gy), noise(x, y, 900, 101, 5)
    forest = smooth(1050, 750, z + 220 * n) * smooth(1.15, 0.75, slope)
    snow = smooth(1050, 1500, z + 250 * n + 160 * gy) * smooth(1.35, 0.8, slope)
    grid_mesh("Mountains", x, y, z - 6 * smooth(760, 600, far), np.stack([forest, snow, np.zeros_like(z), np.ones_like(z)], -1),
              (far > 620) & (far < 13000) & (y > -4500))


def scatter(count, box, gap, ok, near=None, room=None):
    """Random points in box (x0, x1, y0, y1), at least gap m apart and room m from `near`. ok(x, y) gives the chance from 0 to 1."""
    x0, x1, y0, y1 = box
    p = np.stack([rng.uniform(x0, x1, count), rng.uniform(y0, y1, count)], 1)
    p = p[rng.random(count) < ok(*p.T)]
    taken, out = {}, []
    cell = lambda a: (int(a[0] // gap), int(a[1] // gap))
    if room: p = p[(np.hypot(p[:, None, 0] - near[None, :, 0], p[:, None, 1] - near[None, :, 1]) > room).all(1)]
    elif near is not None:
        for a in near: taken.setdefault(cell(a), []).append(a)
    for a in p:
        i, j = cell(a)
        if all(math.dist(a, b) >= gap for u in (-1, 0, 1) for v in (-1, 0, 1) for b in taken.get((i + u, j + v), [])):
            taken.setdefault((i, j), []).append(a); out.append(a)
    return np.array(out).reshape(-1, 2)


def place():
    items = {}

    def put(names, p, size=(0.8, 1.2), sink=0.0, tilt=3.0, chance=None):
        """One line for each scan: x, y, z, yaw, pitch, roll, size."""
        z, s, who = ground(p[:, 0], p[:, 1]), rng.uniform(*size, len(p)), rng.choice(names, len(p), p=chance)
        for (x, y), h, k, n in zip(p, z, s, who):
            items.setdefault(str(n), []).append([round(float(v), 3) for v in (x, y, h - sink * k, rng.uniform(0, 360), *rng.normal(0, tilt, 2), k)])

    def frame(gate):
        k = 50 * plan.NAMES.index(gate)
        t = ROUTE[k + 1] - ROUTE[k - 1]
        return ROUTE[k], np.array([-t[1], t[0]]) / math.hypot(*t[:2])

    box = (30, 185, 170, 350)
    # Gates 5 and 6: two tall trunks, about 3 m of free space between them.
    gates = np.array([at[:2] + side * k for at, side in map(frame, ("gate 5", "gate 6")) for k in (1.8, -1.8)])
    put(["Fir_a"], gates, (0.98, 1.05), 0.08, 0.3)
    tall = scatter(9000, box, 3.1, lambda x, y: (shore(x, y) > 9) * (to_route(x, y) > 2.9) * (0.08 + 0.92 * smooth(-0.35, 0.15, noise(x, y, 22, 111))), gates)
    put(["Fir_a", "Fir_b", "Fir_c"], tall, (0.8, 1.25), 0.1, 1.2, [0.45, 0.35, 0.2])
    trunks = np.concatenate([gates, tall])
    put(["FirMid_a", "FirMid_b", "FirMid_c"], scatter(4200, box, 2.4, lambda x, y: (shore(x, y) > 6) * (to_route(x, y) > 5.5)
        * np.maximum(smooth(28, 8, shore(x, y)), 0.22), trunks), (0.55, 1.1), 0.05, 2)
    put(["FirSmall_a", "FirSmall_b", "FirSmall_c"], scatter(2200, box, 0.9, lambda x, y: (shore(x, y) > 5) * smooth(1.2, 3, to_route(x, y))
        * smooth(0.0, 0.5, noise(x, y, 9, 121)), trunks), (0.6, 1.5), 0.02)
    # Around the lake and on the hills.
    outside = lambda x, y: ~((x > box[0]) & (x < box[1]) & (y > box[2]) & (y < box[3]))
    put(["Fir_a", "Fir_b", "FirMid_a", "FirMid_b"], scatter(30000, (-420, 440, -200, 620), 4.2, lambda x, y: outside(x, y) * (shore(x, y) > 8)
        * (to_route(x, y) > 6) * smooth(520, 380, np.hypot(x, y - 150)) * smooth(-0.9, 0.2, noise(x, y, 40, 131))), (0.8, 1.35), 0.15, 1.5, [0.4, 0.3, 0.2, 0.1])
    # Forest floor.
    land = lambda x, y: (shore(x, y) > 7) * 1.0
    put(["Fern_a", "Fern_b", "Fern_c", "Fern_d"], scatter(34000, box, 0.5, lambda x, y: land(x, y) * smooth(-0.25, 0.4, noise(x, y, 8, 141))
        * smooth(0, 3, to_route(x, y))), (0.7, 1.5), 0.02, 6)
    put(["Shrub_a", "Shrub_b", "Shrub_c", "Shrub_d"], scatter(30000, box, 0.3, lambda x, y: land(x, y) * smooth(-0.1, 0.5, noise(x, y, 6, 151))
        * smooth(0.6, 2, to_route(x, y))), (0.7, 1.3), 0.01, 6)
    put(["Grass_a", "Grass_b", "Grass_c"], scatter(26000, box, 0.7, lambda x, y: smooth(4.5, 7, shore(x, y))
        * (smooth(26, 9, shore(x, y)) + 0.55 * smooth(-0.1, 0.5, noise(x, y, 10, 161)))), (0.8, 1.25), 0.02, 3)
    put(["Branch_a", "Branch_b", "Branch_c"], scatter(5000, box, 0.5, lambda x, y: 0.6 * (shore(x, y) > 2.5)), (0.6, 1.4), 0.0, 4)
    put(["Bark_a", "Bark_b", "Bark_c"], scatter(2500, box, 0.5, lambda x, y: 0.5 * land(x, y)), (0.7, 1.3), 0.0, 5)
    put(["Roots_a", "Roots_b"], trunks[rng.random(len(trunks)) < 0.35], (0.7, 1.1), 0.03, 2)
    put(["Stump"], scatter(120, box, 9, lambda x, y: land(x, y) * (to_route(x, y) > 2.5) * 0.7, trunks, 1.0), (0.6, 1.0), 0.05, 3)
    put(["Log_a", "Log_b"], scatter(260, box, 5, lambda x, y: (shore(x, y) > 1) * (to_route(x, y) > 3) * 0.7, trunks, 0.8), (0.8, 1.5), 0.03, 3)
    rocks = [f"Rock_{i:02}" for i in range(1, 14)] + ["Boulder"]
    put(rocks, scatter(700, box, 2.0, lambda x, y: ((np.abs(shore(x, y)) < 5) * 0.55 + 0.10 * land(x, y)) * (to_route(x, y) > 2.5), trunks, 0.8), (0.25, 0.85), 0.12, 12)
    put(rocks[6:], scatter(5200, box, 0.35, lambda x, y: smooth(-4, -1, shore(x, y)) * smooth(9, 4, shore(x, y))), (0.05, 0.22), 0.1, 25)
    put(rocks, plan.ISLAND + rng.normal(0, 1, (26, 2)) * (7, 4), (0.3, 0.8), 0.15, 12)
    put(["FirMid_c", "FirMid_a"], plan.ISLAND + rng.normal(0, 1, (4, 2)) * (3, 1.5), (0.4, 0.6), 0.1, 3)
    # Gate 4: driftwood arch in the shallow water, 4 m wide and 2 m high. setup_shore.py builds it.
    at, side = frame("gate 4")
    trees = np.array([q[:2] for n in items if n.startswith("Fir_") for q in items[n]])
    free = to_route(*trees.T).min()
    print("nearest trunk to the route: %.2f m" % free); assert free > 1.7
    low = min(q[2] - max(0, float(ground(q[0], q[1]))) for q in ROUTE if 180 < q[1] < 330 and q[0] > 60)
    print("lowest route height above the ground: %.2f m" % low); assert low > 0.4
    (OUT / "place.json").write_text(json.dumps(dict(items=items, arch=dict(at=at.tolist(), side=side.tolist()), route=ROUTE.round(3).tolist())))
    # For the contact check in the game (README.md in unreal): through each of 120 trunks, then down to the ground, then up and away.
    steps = [f"{x + a:.3f} {y:.3f} {z + b:.3f} 0 0" for n in "abc" for x, y, z, *_ in items["Fir_" + n][:40] for a, b in ((-2, 1.5), (2, 1.5), (2, -1.5), (2, 40), (-2, 40))]
    (OUT / "contact.txt").write_text("\n".join(steps))
    print({n: len(v) for n, v in sorted(items.items())}, sum(map(len, items.values())))


def textures():
    """Two files for each surface. T_x_D: color, with roughness or leaf shape in alpha. T_x_N: normal map, Unreal direction."""
    def read(path):                    # any format to 8 bits, RGB
        a = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
        a = np.clip(a * {"uint8": 1, "uint16": 1 / 257, "float32": 255}[a.dtype.name] + 0.5, 0, 255).astype("u1")
        return np.repeat(a[..., None], 3, 2) if a.ndim == 2 else a[..., 2::-1]

    def pair(out, color, alpha, normal, flip):
        Image.fromarray(np.dstack([read(color), read(alpha)[..., 1]])).save(OUT / f"T_{out}_D.png", compress_level=1)
        n = read(normal).copy()
        if flip: n[..., 1] = 255 - n[..., 1]
        Image.fromarray(n).save(OUT / f"T_{out}_N.png", compress_level=1)

    for folder, part, out, leaf in SCANS:
        f = lambda kind: next((SRC / folder / "textures").glob(f"{part}_{kind}_2k.*"))
        pair(out, f("diff"), f("alpha" if leaf else "rough"), f("nor_gl"), True)
    for name, out in GROUNDS:
        d = SRC / name
        pair(out, d / f"{name}_Diffuse.jpg", d / f"{name}_arm.png", d / f"{name}_nor_dx.png", False)


def water():
    """T_Water_N.png: small wind waves that repeat without a seam. The scans have no water."""
    n = 1024; k = np.fft.fftfreq(n, 1 / n); u, v = np.meshgrid(k, k, indexing="ij"); r = np.hypot(u, v) + 1e-9
    power = r ** -2.6 * np.exp(-(4 / r) ** 2 - (r / 170) ** 2) * (0.25 + (u / r) ** 2)            # most waves run along u
    h = np.fft.ifft2(np.sqrt(power) * np.exp(2j * np.pi * np.random.default_rng(3).random((n, n)))).real
    a, b = np.roll(h, -1, 0) - np.roll(h, 1, 0), np.roll(h, -1, 1) - np.roll(h, 1, 1)
    f = 0.25 / a.std(); m = np.dstack([-a * f, -b * f, np.ones_like(a)]); m /= np.linalg.norm(m, axis=2)[..., None]
    Image.fromarray(((m * 0.5 + 0.5) * 255 + 0.5).astype("u1")).save(OUT / "T_Water_N.png")


SCANS = [("fir_tree_01", "fir_tree_01_twig", "FirTwig", 1), ("fir_tree_01", "fir_tree_01_bark", "FirBark", 0),
    *[("fir_tree_01", f"fir_tree_01_trunk_{c}", f"FirTrunk{c}", 0) for c in "abc"],
    ("fir_sapling_medium", "fir_sapling_medium_twigs", "FirMidTwig", 1),
    ("fir_sapling", "fir_sapling_twigs", "FirSmallTwig", 1),
    ("fern_02", "fern_02", "Fern", 1), ("shrub_03", "shrub_03", "Shrub", 1),
    ("grass_medium_01", "grass_medium_01", "Grass", 1), ("grass_medium_02", "grass_medium_02", "Grass2", 1),
    ("dead_tree_trunk", "dead_tree_trunk", "LogA", 0), ("dead_tree_trunk_02", "dead_tree_trunk_02", "LogB", 0), ("tree_stump_01", "tree_stump_01", "Stump", 0),
    ("dry_branches_medium_01", "dry_branches_medium_01", "Branch", 0), ("bark_debris_01", "bark_debris_01", "Bark", 0),
    ("pine_roots", "pine_roots_a", "RootsA", 0), ("pine_roots", "pine_roots_b", "RootsB", 0),
    ("rock_moss_set_01", "rock_moss_set_01", "RockA", 0), ("rock_moss_set_02", "rock_moss_set_02", "RockB", 0), ("boulder_01", "boulder_01", "Boulder", 0)]
GROUNDS = [("forrest_ground_01", "Litter"), ("forest_leaves_02", "Moss"), ("forest_ground_04", "Soil"), ("ganges_river_pebbles", "Pebble"),
    ("river_small_rocks", "Shingle"), ("aerial_rocks_02", "Cliff")]

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for job in sys.argv[1:] or ["textures", "water", "terrain", "place"]:
        globals()[job]()
