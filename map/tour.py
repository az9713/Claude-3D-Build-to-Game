"""Path of the automatic tour (key T in the game): a closed loop for each map. Run after shore.py: python -X utf8 map/tour.py
Writes tour-Shore.txt and tour-Field.txt: one point (x y z in m, y = north) for each 0.1 s of flight at 100 % speed.
The end joins the start, so the game can repeat it without end."""
import heapq, json
from pathlib import Path
import numpy as np

HERE = Path(__file__).parent


def soft(a, width, step):
    """Smooth a closed line of values. width in the unit of step."""
    n = len(a); f = np.fft.fftfreq(n, step)
    return np.fft.ifft(np.fft.fft(a, axis=0) * np.exp(-2 * (np.pi * f * width) ** 2).reshape((-1,) + (1,) * (a.ndim - 1)), axis=0).real


def even(p, step):
    """Points at equal distances on a closed line."""
    q = np.vstack([p, p[:1]]); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    t = np.linspace(0, s[-1], round(s[-1] / step), endpoint=False)
    return np.stack([np.interp(t, s, q[:, k]) for k in range(3)], 1), s[-1] / len(t)


def fly(name, corners, top, side=4.5, push=2.5, calm=None):
    """top(p) = greatest speed at each point, side and push = greatest sideways and forward acceleration in m/s2,
    calm(p) = 1 where wide bends are possible."""
    p, h = even(np.array(corners, float), 0.1)
    wide = soft(calm(p) * 1.0, 6, h)[:, None] if calm else 0
    p, h = even(soft(p, 3, h) * (1 - wide) + soft(p, 9, h) * wide, 0.1)
    d1, d2 = (np.roll(p, -1, 0) - np.roll(p, 1, 0)) / (2 * h), (np.roll(p, -1, 0) - 2 * p + np.roll(p, 1, 0)) / h ** 2
    bend = soft(np.linalg.norm(np.cross(d1, d2), axis=1), 0.5, h)
    v = np.minimum(top(p), np.sqrt(side / np.maximum(bend, 1e-6)))
    for order in (range(2 * len(v)), range(2 * len(v), 0, -1)):          # speed up and slow down gently, two laps
        last = None
        for i in order:
            i %= len(v)
            if last is not None: v[i] = min(v[i], (last ** 2 + 2 * push * h) ** 0.5)
            last = v[i]
    v = soft(np.min([np.roll(v, k) for k in range(-30, 31, 5)], axis=0), 1.5, h)      # slow 3 m before and after a tight bend
    t = np.r_[0, np.cumsum(h / v)]; n = round(t[-1] * 10)
    q = np.vstack([p, p[:1]]); at = np.linspace(0, t[-1], n, endpoint=False)
    out = np.stack([np.interp(at, t, q[:, k]) for k in range(3)], 1)
    a = (np.roll(out, -1, 0) - 2 * out + np.roll(out, 1, 0)) * 100
    print(f"{name}: {h * len(p):.0f} m, {n / 10:.1f} s, {v.min() * 3.6:.0f} to {v.max() * 3.6:.0f} km/h, greatest acceleration {np.linalg.norm(a, axis=1).max():.1f} m/s2")
    (HERE.parent / f"unreal/SiskinSim/Content/Tour/tour-{name}.txt").write_text("\n".join("%.3f %.3f %.3f" % tuple(r) for r in out) + "\n")
    return out


def way_out(trunks, start, goal, room):
    """Shortest way between the trees on a 0.5 m grid that stays away from them (A*)."""
    x0, y0, n, m = 20, 210, 220, 240
    X, Y = np.meshgrid(x0 + np.arange(n) / 2, y0 + np.arange(m) / 2, indexing="ij")
    free = np.full(X.shape, 99.0)
    for t in trunks: free = np.minimum(free, np.hypot(X - t[0], Y - t[1]))
    cost = 1 + 6 * np.clip((room + 1.5 - free) / 1.5, 0, 1) ** 2
    cell = lambda p: (round((p[0] - x0) * 2), round((p[1] - y0) * 2))
    a, b = cell(start), cell(goal); best, back, heap = {a: 0}, {}, [(0, a)]
    while heap:
        _, c = heapq.heappop(heap)
        if c == b: break
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                e = c[0] + i, c[1] + j
                if e == c or not (0 <= e[0] < n and 0 <= e[1] < m) or free[e] < room: continue
                w = best[c] + np.hypot(i, j) * cost[e]
                if w < best.get(e, 1e9): best[e] = w; back[e] = c; heapq.heappush(heap, (w + np.hypot(e[0] - b[0], e[1] - b[1]), e))
    way = [b]
    while way[-1] != a: way.append(back[way[-1]])
    return [(x0 + i / 2, y0 + j / 2) for i, j in way[::-1]]


def shore_map():
    import shore
    data = json.loads((shore.OUT / "place.json").read_text())
    route, items = np.array(data["route"]), data["items"]
    trees = np.array([q[:2] for n in items if n.startswith(("Fir_", "FirMid_")) for q in items[n]])
    near = trees[(trees[:, 0] > 15) & (trees[:, 0] < 135) & (trees[:, 1] > 205) & (trees[:, 1] < 335)]
    a = np.argmin(np.hypot(*(route[:, :2] - (10.9, 119.9)).T)); b = np.argmin(np.hypot(*(route[:, :2] - (104, 288)).T))
    turn = 68, 290                                                    # behind gate 6: a wide left turn back to the lake
    out = way_out(near, route[b], turn, 1.7) + way_out(near, turn, (36, 236), 1.7)[1:]
    lake = [(14, 229, 2.2), (-14, 224, 1.3), (-45, 219, 1.2), (-74, 206, 2), (-84, 180, 4), (-80, 150, 7), (-62, 122, 8), (-38, 104, 5), (-14, 101, 2), (2, 108, 1.0)]
    p = [tuple(q) for q in route[a:b]] + [(x, y, 3.0) for x, y in out] + lake
    f = fly("Shore", p, lambda p: np.where(shore.shore(p[:, 0], p[:, 1]) > 0, 8.0, 12.0), calm=lambda p: (p[:, 0] < 25) & (shore.shore(p[:, 0], p[:, 1]) < -4) & (p[:, 1] < 232) & (np.hypot(p[:, 0] - 10.9, p[:, 1] - 119.9) > 12))
    gap = np.hypot(f[:, None, 0] - trees[None, :, 0], f[:, None, 1] - trees[None, :, 1]).min(1)
    low = f[:, 2] - np.maximum(shore.ground(f[:, 0], f[:, 1]), 0)
    print("nearest tree %.2f m at %s, lowest height above ground or water %.2f m at %s" % (gap.min(), f[gap.argmin()].round(1), low.min(), f[low.argmin()].round(1)))
    for g in "gate 4", "gate 5", "gate 6":
        at = route[50 * shore.plan.NAMES.index(g)]
        print(g, "%.2f m from the middle" % np.linalg.norm(f - at, axis=1).min())
    assert gap.min() > 1.2 and low.min() > 0.4


def field_map():
    """The four gates stand on a circle: middle (15, -15), radius 15 m."""
    t = np.linspace(0, 2 * np.pi, 400, endpoint=False)
    fly("Field", np.stack([15 + 15 * np.sin(t), -15 + 15 * np.cos(t), 1.25 + 0 * t], 1), lambda p: np.full(len(p), 8.0))


if __name__ == "__main__":
    field_map()
    shore_map()
