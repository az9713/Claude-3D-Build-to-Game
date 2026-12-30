"""Overhead plan of the "Day into Night" map. Run: python -X utf8 map/plan.py  -> prints the checks, writes docs/map-plan.html.

Meters. x = east, y = north, z = height above the lake. The level can use GATES and route() directly.
"""
import math, random
from pathlib import Path

CRUISE = 15                       # m/s, the planned speed
CLIMB, DESCEND = 5, 2             # m/s, height hold in SiskinPawn.cpp today
# name, x, y, z, part, opening (m, width x height), what it is
GATES = [
    ('1', 0, 42, 2.5, 'Cabin', '3 x 2', 'Arch at the end of the porch path'),
    ('2', 3, 80, 1.1, 'Cabin', '5 x 2', 'Under the dock, between its posts'),
    ('3', 14, 126, 0.8, 'Lake', '4 x 2', 'Low arch on the water'),
    ('4', 66, 172, 0.8, 'Lake', '4 x 2', 'Low arch near the forest shore'),
    ('5', 108, 218, 3.0, 'Forest', '3 x 3', 'Between two tall trunks'),
    ('6', 102, 266, 3.0, 'Forest', '3 x 3', 'Between two tall trunks'),
    ('7', 108, 314, 2.0, 'Forest', '5 x 2.5', 'Under a fallen log'),
    ('8', 62, 366, 20, 'Mountain', '4 x 4', 'In the canyon, beside the upper waterfall'),
    ('9', -12, 390, 45, 'Mountain', '6 x 6', 'Rock window on the ridge, view of the whole lake'),
    ('10', -110, 372, 9, 'Cave', '5 x 5', 'Through the lower waterfall, into the cave'),
    ('11', -48, 190, 5, 'Night', '7 x 5', "The creature's back, risen from the island"),
    ('12', -8, 112, 2.0, 'Night', '4 x 2', 'Lit arch, with the porch behind it'),
]
START, LAND = (0, 26, 2.2), (-4, 30, 2.0)                      # porch rail, porch floor
CAVE = [(-152, 340, 6), (-158, 288, 5), (-134, 240, 4)]        # bends that hide the light change; the last one is the exit
ISLAND = (-48, 190)
LAKE = (0, 150, 118, 92)                                       # center and half sizes of an ellipse

def points():
    g = [(q[1], q[2], q[3], 'gate ' + q[0]) for q in GATES]
    return [(*START, 'start')] + g[:10] + [(*c, 'cave') for c in CAVE] + g[10:] + [(*LAND, 'landing')]

def route(step=0.02):
    """Smooth curve through all points (centripetal Catmull-Rom). Yields (x, y, z, leg)."""
    p = [q[:3] for q in points()]
    p = [tuple(2 * a - b for a, b in zip(p[0], p[1]))] + p + [tuple(2 * a - b for a, b in zip(p[-1], p[-2]))]
    mix = lambda a, b, ta, tb, t: tuple(((tb - t) * u + (t - ta) * v) / (tb - ta) for u, v in zip(a, b))
    out = []
    for i in range(1, len(p) - 2):
        a, b, c, d = p[i - 1:i + 3]
        t0 = 0; t1 = t0 + math.dist(a, b) ** 0.5; t2 = t1 + math.dist(b, c) ** 0.5; t3 = t2 + math.dist(c, d) ** 0.5
        for k in range(round(1 / step)):
            t = t1 + (t2 - t1) * k * step
            e, f, g = mix(a, b, t0, t1, t), mix(b, c, t1, t2, t), mix(c, d, t2, t3, t)
            out.append((*mix(mix(e, f, t0, t2, t), mix(f, g, t1, t3, t), t1, t2, t), i - 1))
    return out + [(*p[-2], len(p) - 4)]

R = route()
S = [0.0]
for a, b in zip(R, R[1:]): S.append(S[-1] + math.dist(a[:3], b[:3]))
NAMES = [q[3] for q in points()]

def legs():
    rows = []
    for i in range(len(NAMES) - 1):
        k = [j for j, q in enumerate(R) if q[3] == i] + [min(len(R) - 1, 50 * (i + 1))]
        flat = sum(math.dist(R[a][:2], R[b][:2]) for a, b in zip(k, k[1:]))
        radius = 1e9
        for j in k:
            if 2 <= j < len(R) - 2:                                # circle through three points of the ground track
                a, b, c = R[j - 2][:2], R[j][:2], R[j + 2][:2]
                area = abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / 2
                if area > 1e-6: radius = min(radius, math.dist(a, b) * math.dist(b, c) * math.dist(a, c) / (4 * area))
        rise = R[k[-1]][2] - R[k[0]][2]
        rows.append((NAMES[i], NAMES[i + 1], S[k[-1]] - S[k[0]], rise, rise / (flat / CRUISE), radius))
    return rows

def island_view():
    """Smallest angle between the flight direction and the island, on the way from gate 2 to gate 3."""
    best = 180
    for a, b in zip(R, R[1:]):
        if NAMES[a[3]] == 'gate 2':
            h = math.atan2(b[1] - a[1], b[0] - a[0]) - math.atan2(ISLAND[1] - a[1], ISLAND[0] - a[0])
            best = min(best, abs(math.degrees(math.atan2(math.sin(h), math.cos(h)))))
    return best

def in_lake(x, y): return ((x - LAKE[0]) / LAKE[2]) ** 2 + ((y - LAKE[1]) / LAKE[3]) ** 2 < 1

def html():
    X = lambda x: round((x + 235) * 2, 1)
    Y = lambda y: round((450 - y) * 2, 1)
    path = lambda q: 'M' + ' L'.join(f'{X(a[0])} {Y(a[1])}' for a in q)
    night = next(j for j, q in enumerate(R) if NAMES[q[3]] == 'cave')
    out = max(j for j, q in enumerate(R) if NAMES[q[3]] == 'gate 10' or (NAMES[q[3]] == 'cave' and NAMES[q[3] + 1] == 'cave')) + 1
    inn = next(j for j, q in enumerate(R) if NAMES[q[3]] == 'gate 10')
    rnd = random.Random(5); trees = ''
    while trees.count('<circle') < 330:
        x, y = rnd.uniform(62, 182), rnd.uniform(195, 350)
        if in_lake(x, y) or ((x - 122) / 62) ** 2 + ((y - 272) / 80) ** 2 > 1 or min(math.dist((x, y), q[:2]) for q in R[::4]) < 5: continue
        trees += f'<circle cx="{X(x)}" cy="{Y(y)}" r="{rnd.uniform(4, 8):.1f}" fill="{rnd.choice(["#2f6b4a", "#38795a", "#285c40"])}"/>'
    hill = lambda pts, c: f'<path d="{smooth([(X(a), Y(b)) for a, b in pts])}" fill="{c}"/>'
    rock = (hill([(-215, 300), (-225, 400), (-150, 438), (-30, 445), (70, 430), (95, 395), (45, 352), (-20, 340), (-75, 322), (-110, 262), (-165, 215), (-205, 235)], '#46505f')
            + hill([(-85, 400), (-60, 428), (0, 434), (52, 418), (48, 398), (20, 372), (-20, 362), (-62, 372)], '#5d6878')
            + hill([(-45, 400), (-20, 418), (18, 416), (22, 396), (-8, 380), (-35, 384)], '#7d899a')
            + hill([(-185, 330), (-180, 390), (-138, 408), (-126, 368), (-136, 310), (-165, 285)], '#5d6878'))
    gates = ''
    for n, x, y, *_ in GATES:
        c = '#8fb7ff' if int(n) > 10 else '#ffc94d'
        gates += f'<circle cx="{X(x)}" cy="{Y(y)}" r="14" fill="{c}" stroke="#0f172a" stroke-width="3"/><text x="{X(x)}" y="{Y(y) + 6}" text-anchor="middle" fill="#0f172a" font-size="16" font-weight="700">{n}</text>'
    arrows = ''
    for d in range(30, int(S[-1]), 65):
        j = next(k for k, s in enumerate(S) if s > d)
        if inn < j < out: continue
        a = math.degrees(math.atan2(Y(R[j + 1][1]) - Y(R[j][1]), X(R[j + 1][0]) - X(R[j][0])))
        arrows += f'<path d="M-7 -7 L6 0 L-7 7" fill="none" stroke="#fff" stroke-width="3" transform="translate({X(R[j][0])} {Y(R[j][1])}) rotate({a:.0f})"/>'
    label = lambda x, y, t, a='start': f'<text x="{X(x)}" y="{Y(y)}" text-anchor="{a}" class="lab">{t}</text>'
    lx, ly, lw, lh = LAKE
    svg = f'''<svg viewBox="0 0 860 880" role="img" aria-label="Overhead map of the route">
<rect width="860" height="880" fill="#3c5a45"/>{rock}
<ellipse cx="{X(lx)}" cy="{Y(ly)}" rx="{2 * lw + 8}" ry="{2 * lh + 8}" fill="#b9a878"/><ellipse cx="{X(lx)}" cy="{Y(ly)}" rx="{2 * lw}" ry="{2 * lh}" fill="#2a6f97"/>
<path d="M{X(-111)} {Y(368)} C{X(-106)} {Y(328)} {X(-70)} {Y(300)} {X(-62)} {Y(228)}" stroke="#2a6f97" stroke-width="12" fill="none"/>
<path d="M{X(70)} {Y(392)} L{X(66)} {Y(376)}" stroke="#e8f6ff" stroke-width="12"/><path d="M{X(-114)} {Y(382)} L{X(-112)} {Y(362)}" stroke="#e8f6ff" stroke-width="14"/>
{trees}
<ellipse cx="{X(-48)}" cy="{Y(190)}" rx="30" ry="17" fill="#6d8a4f" stroke="#b9a878" stroke-width="4"/>
<path d="M{X(14)} {Y(48)} V{Y(80)} M{X(-2)} {Y(80)} H{X(18)}" stroke="#a77b4f" stroke-width="11"/>
<rect x="{X(-14)}" y="{Y(24)}" width="56" height="34" fill="#8a4f35"/><rect x="{X(-14)}" y="{Y(30)}" width="56" height="12" fill="#c79a6b"/>
<path d="{path(R[:inn + 1])}" class="r" stroke="#ffc94d"/><path d="{path(R[inn:out + 1])}" class="r" stroke="#d9c8ff" stroke-dasharray="3 11"/><path d="{path(R[out:])}" class="r" stroke="#8fb7ff"/>
{arrows}{gates}
{label(20, 14, 'Cabin, porch: start and landing')}{label(22, 78, 'Dock')}{label(8, 152, 'Lake')}{label(-48, 206, 'Island = creature', 'middle')}
{label(150, 338, 'Forest', 'middle')}{label(80, 380, 'Canyon')}{label(80, 390, 'Upper waterfall')}{label(-12, 406, 'Ridge, 45 m', 'middle')}
{label(-108, 388, 'Lower waterfall', 'middle')}{label(-166, 318, 'Cave:', 'end')}{label(-166, 308, 'day to night', 'end')}{label(-140, 226, 'Cave exit', 'end')}
<path d="M640 846 h100" stroke="#fff" stroke-width="4"/><text x="690" y="836" text-anchor="middle" class="lab">50 m</text>
<path d="M812 850 V800 M800 814 L812 798 L824 814" stroke="#fff" stroke-width="4" fill="none"/><text x="812" y="790" text-anchor="middle" class="lab">N</text></svg>'''
    # height along the route
    W, H = 860, 200; px = lambda s: 40 + s / S[-1] * (W - 60); pz = lambda z: H - 30 - z * 3
    line = lambda a, b: 'M' + ' L'.join(f'{px(S[j]):.1f} {pz(R[j][2]):.1f}' for j in range(a, b))
    ticks = ''.join(f'<path d="M36 {pz(z)} H{W - 20}" stroke="#334155"/><text x="30" y="{pz(z) + 5}" text-anchor="end" class="ax">{z}</text>' for z in (0, 20, 40))
    marks = ''.join(f'<circle cx="{px(S[j]):.1f}" cy="{pz(R[j][2]):.1f}" r="4" fill="#e2e8f0"/><text x="{px(S[j]):.1f}" y="{pz(R[j][2]) - 10:.1f}" text-anchor="middle" class="ax">{NAMES[q][5:]}</text>'
                    for q in range(len(NAMES)) if NAMES[q].startswith('gate') for j in [50 * q])
    profile = f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Height along the route">{ticks}<path d="{line(0, inn + 1)}" class="h" stroke="#ffc94d"/><path d="{line(inn, out + 1)}" class="h" stroke="#d9c8ff"/><path d="{line(out, len(R))}" class="h" stroke="#8fb7ff"/>{marks}<text x="{W - 20}" y="{H - 6}" text-anchor="end" class="ax">{S[-1]:.0f} m along the route</text></svg>'
    rows = ''.join(f'<tr><td>{n}<td>{part}<td>{what}<td>{size} m<td>{z:g} m' for n, x, y, z, part, size, what in GATES)
    return f'''<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Map plan: Day into Night</title>
<meta name="viewport" content="width=device-width"><meta name="color-scheme" content="dark"><style>
*{{box-sizing:border-box}}body{{margin:0;background:#0f172a;color:#e2e8f0;font:16px/1.5 system-ui,sans-serif}}main{{max-width:1360px;margin:auto;padding:24px 16px;display:grid;grid-template-columns:minmax(0,1.05fr) minmax(0,1fr);gap:28px}}
h1{{font-size:32px;line-height:1.1;margin:0 0 8px}}h2{{font-size:20px;margin:24px 0 8px}}p{{margin:0 0 12px;color:#cbd5e1}}svg{{width:100%;height:auto;display:block;border-radius:12px}}
.r{{fill:none;stroke-width:6;stroke-linecap:round;stroke-linejoin:round}}.h{{fill:none;stroke-width:4}}.lab{{font-size:16px;font-weight:600;fill:#fff;paint-order:stroke;stroke:#0f172a;stroke-width:4px}}.ax{{font-size:14px;fill:#94a3b8}}
div.t{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;font-size:14px}}td,th{{text-align:left;padding:5px 8px;border-bottom:1px solid #334155}}li{{margin-bottom:6px;color:#cbd5e1}}@media(max-width:900px){{main{{grid-template-columns:minmax(0,1fr)}}}}</style>
<main><section>{svg}</section><section><h1>Day into Night: overhead plan</h1>
<p>{S[-1]:.0f} m, 12 gates, about {S[-1] / CRUISE:.0f} seconds at {CRUISE} m/s. Yellow: day. Dotted: cave. Blue: night. Built until now: gates 4 to 6.</p>
<h2>Height above the lake, in meters</h2>{profile}
<h2>Gates</h2><div class="t"><table><tr><th>Gate<th>Part<th>What it is<th>Opening<th>Height</tr>{rows}</table></div>
<h2>Status</h2><p>The route is approved. The lake shore and the start of the forest (gates 4 to 6) are built. The rest is not built yet.</p>
</section></main></html>'''

def smooth(p):
    """Closed soft outline through the middles of the sides."""
    m = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(p, p[1:] + p[:1])]
    return f'M{m[-1][0]} {m[-1][1]}' + ''.join(f' Q{a[0]} {a[1]} {b[0]} {b[1]}' for a, b in zip(p, m)) + 'Z'

if __name__ == '__main__':
    print(f'length {S[-1]:.0f} m, {S[-1] / CRUISE:.0f} s at {CRUISE} m/s')
    print(f'{"from":8} {"to":8} {"m":>5} {"rise m":>7} {"m/s up":>7} {"radius m":>9}')
    for a, b, d, rise, v, r in legs():
        lean = math.degrees(math.atan(CRUISE ** 2 / 9.81 / r))
        print(f'{a:8} {b:8} {d:5.0f} {rise:7.1f} {v:7.1f} {r:9.0f}   lean {lean:2.0f} deg' + ('  FASTER THAN HEIGHT HOLD' if v > CLIMB or v < -DESCEND else ''))
    print(f'island: {island_view():.0f} deg from the flight direction between gates 2 and 3 (camera sees 55 to each side)')
    for n in (2, 3, 10, 11): assert in_lake(*GATES[n][1:3]), n
    assert not in_lake(*CAVE[-1][:2]) and island_view() < 45 and all(l[5] > 13.2 for l in legs()), 'turn, island or cave exit'
    (Path(__file__).parent.parent / 'docs/map-plan.html').write_text(html(), encoding='utf8')
