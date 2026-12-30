"""Mass, centre of gravity and inertia from a `model.export` .json. Usage: python mass_properties.py siskin5.json out.json
Assumes each part has uniform density (its stated or calculated mass spread through its shape)."""
import sys, json, base64
import numpy as np
d = json.load(open(sys.argv[1], encoding="utf-8"))
C0 = (np.ones((3, 3)) + np.eye(3)) / 120  # second moment of the unit tetrahedron
def solid(s):
    p = np.frombuffer(base64.b64decode(s["positions"]), "<f4").reshape(-1, 3).astype(float)
    t = p[np.frombuffer(base64.b64decode(s["indices"]), "<u4").reshape(-1, 3)]
    det = np.linalg.det(t); v = det.sum() / 6
    c = (det[:, None] * t.sum(1)).sum(0) / 24 / v
    S = np.einsum("n,nki,kl,nlj->ij", det, t, C0, t)
    return v, c, S - v * np.outer(c, c)          # mm3, mm, mm5 about the centroid
cache = {k: solid(s) for k, s in d["shapes"].items()}
PRINTED = {"bumper": 3.3, "tail_mount": 7.0}  # grams with 40% infill, from model.build; the export lists them as solid
rows = []
for b in d["bodies"]:
    v, c, S = cache[b["shape"]]; assert abs(v / d["shapes"][b["shape"]]["volume"] - 1) < .03, (b["id"], v)
    M = np.array(b["matrix"], float).reshape(4, 4)
    if np.any(M[:3, 3]) or not np.any(M[3, :3]): R, T = M[:3, :3], M[:3, 3]
    else: R, T = M[:3, :3].T, M[3, :3]
    m = PRINTED.get(b["id"].split("#")[1].split("[")[0], b["grams"]); S = R @ S @ R.T * (m / v); S = np.trace(S) * np.eye(3) - S
    rows.append((b["id"].split("#")[1], m, R @ c + T, S, T))
def group(rs):
    m = sum(r[1] for r in rs); c = sum(r[1] * r[2] for r in rs) / m
    I = sum(r[3] + r[1] * ((r[2]-c) @ (r[2]-c) * np.eye(3) - np.outer(r[2]-c, r[2]-c)) for r in rs)
    return m, c, I
f = lambda a, n=3: np.round(a, n).tolist()
def out(rs):
    m, c, I = group(rs); return {"mass_g": f(m), "cg_mm": f(c), "inertia_g_mm2": f(I, 1), "inertia_kg_m2": [[float(f"{x*1e-9:.4g}") for x in r] for r in I]}
nob = [r for r in rows if not r[0].startswith("battery") or r[0].startswith(("battery_pad", "battery_plug"))]
res = {"all": out(rows), "without_battery": out(nob),
       "rotors": {i: out([r for r in rows if r[0] in (f"bell_{i}", f"prop_{i}", f"prop_nut[{int(i)-1}]")]) for i in "1234"},
       "parts": {r[0]: {**out([r]), "origin_mm": f(r[4])} for r in rows}}
json.dump(res, open(sys.argv[2], "w"), indent=1)
for k in ("all", "without_battery"): print(k, res[k]["mass_g"], res[k]["cg_mm"], res[k]["inertia_kg_m2"])
for k, v in res["rotors"].items(): print("rotor", k, v["mass_g"], v["cg_mm"], "Izz", v["inertia_kg_m2"][2][2])
for k, v in res["parts"].items():
    if "screw" not in k and "bolt" not in k and "nut" not in k: print(k, v["mass_g"], v["origin_mm"], v["cg_mm"])
