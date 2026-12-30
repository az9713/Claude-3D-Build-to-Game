"""Turns the free scans into FBX files for Unreal: assets/nature/build/*.fbx. Blender only converts; no scan is changed.
Run map/shore.py first. Then, for each job (they can run at the same time):
  set BLENDER_USER_RESOURCES=<an empty folder>
  blender -b --factory-startup -P assets/make_nature.py -- <job>      jobs: see JOBS at the end
Meters, x = east, y = north. The FBX import of Unreal changes the sign of y."""
import random, sys
from pathlib import Path
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).parent / "nature"
SRC, OUT = HERE / "src", HERE / "build"


def load(folder, names):
    """Objects from a Poly Haven file, moved to the origin."""
    with bpy.data.libraries.load(str(SRC / folder / f"{folder}.blend")) as (have, want):
        want.objects = [n for n in have.objects if n in names]
    found = {o.name: o for o in want.objects}
    assert set(names) == set(found), set(names) - set(found)
    for o in found.values():
        bpy.context.scene.collection.objects.link(o)
        o.location = 0, 0, 0
    bpy.context.view_layer.update()
    for o in found.values():
        o.data = o.data.copy(); o.data.transform(o.matrix_world); o.matrix_world = Matrix()
        o.hide_set(False); o.modifiers.clear()
    return [found[n] for n in names]


def fix_uv(o, scale):
    """Some files keep the texture coordinates as a plain attribute. Make real ones. scale: for each material name, a factor.
    UV 1 is a box projection, for the bark on the upper part of the trunks."""
    m = o.data
    n, a = len(m.loops), m.attributes["UVMap"]
    size = 3 if a.data_type == "FLOAT_VECTOR" else 2
    uv = np.empty(n * size, "f4"); a.data.foreach_get("vector", uv); uv = uv.reshape(n, size)[:, :2].copy()
    for name in [x.name for x in m.attributes if x.name.startswith("UVMap")]:
        m.attributes.remove(m.attributes[name])
    which = np.empty(len(m.polygons), "i4"); m.polygons.foreach_get("material_index", which)
    count = np.empty(len(m.polygons), "i4"); m.polygons.foreach_get("loop_total", count)
    which = np.repeat(which, count)
    for i, mat in enumerate(m.materials):
        for word, s in scale.items():
            if mat and word in mat.name: uv[which == i] *= s
    m.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.ravel())
    if any(mat and "trunk_" in mat.name for mat in m.materials):
        p = np.empty(len(m.vertices) * 3, "f4"); m.vertices.foreach_get("co", p); p = p.reshape(-1, 3) * (1.4, 1.4, 0.7)
        v = np.empty(n, "i4"); m.loops.foreach_get("vertex_index", v)
        q = np.empty(len(m.polygons) * 3, "f4"); m.polygons.foreach_get("normal", q); q = np.repeat(np.abs(q.reshape(-1, 3)), count, 0)
        box = np.where((q[:, 0] > q[:, 1])[:, None], p[v][:, [1, 2]], p[v][:, [0, 2]])
        m.uv_layers.new(name="Bark").data.foreach_set("uv", box.astype("f4").ravel())


def hull(o, name, keep=None):
    """A simple shape for contact: the convex hull of the points, or of a part of them."""
    p = np.empty(len(o.data.vertices) * 3, "f4"); o.data.vertices.foreach_get("co", p); p = p.reshape(-1, 3)
    if keep: p = keep(p)
    b = bmesh.new()
    for v in p[:: max(1, len(p) // 1500)]: b.verts.new(v)
    r = bmesh.ops.convex_hull(b, input=b.verts)
    bmesh.ops.delete(b, geom=[v for v in b.verts if not v.link_faces], context="VERTS")
    bmesh.ops.dissolve_limit(b, angle_limit=0.25, verts=b.verts, edges=b.edges)
    m = bpy.data.meshes.new(name); b.to_mesh(m); b.free()
    u = bpy.data.objects.new(name, m); bpy.context.scene.collection.objects.link(u)
    if len(m.vertices) > 60:
        d = u.modifiers.new("d", "DECIMATE"); d.ratio = 60 / len(m.vertices)
    return u


def trunk(p):
    """Points of the lowest 7 m of the trunk: a prism with 8 sides around the axis, following the lean of the tree."""
    out = []
    for z in (0.3, 7.0):
        ring = p[np.abs(p[:, 2] - z) < 0.12]
        near = ring[np.hypot(*(ring[:, :2] - np.median(ring[:, :2], 0)).T) < 0.35]
        c, r = np.median(near[:, :2], 0), np.percentile(np.hypot(*(near[:, :2] - np.median(near[:, :2], 0)).T), 80)
        for k in range(8): out.append((c[0] + r * np.cos(k * np.pi / 4), c[1] + r * np.sin(k * np.pi / 4), 0 if z < 1 else z))
    return np.array(out)


def write(name, *objects):
    bpy.ops.object.select_all(action="DESELECT")
    objects[0].name = objects[0].data.name = name
    for i, o in enumerate(objects):
        if i: o.name = f"UCX_{name}_{i:02}"
        o.select_set(True)
    o = objects[0]
    print("CHECK", name, sum(len(p.vertices) - 2 for p in o.data.polygons), "triangles", [round(v, 2) for v in o.dimensions], [m.name for m in o.data.materials if m])
    bpy.ops.export_scene.fbx(filepath=str(OUT / f"{name}.fbx"), use_selection=True, object_types={"MESH"}, mesh_smooth_type="FACE",
                             colors_type="LINEAR", add_leaf_bones=False, bake_anim=False)


def fir():
    for o, c in zip(load("fir_tree_01", [f"fir_tree_01_{c}_LOD1" for c in "abc"]), "abc"):
        fix_uv(o, {"bark": (1.2, 0.1)}); write(f"Fir_{c}", o, hull(o, "u", trunk))


def saplings():
    for o, c in zip(load("fir_sapling_medium", [f"fir_sapling_medium_{c}_LOD1" for c in "abc"]), "abc"):
        fix_uv(o, {"branches_dead": (0.8, 0.8), "branches": (1.2, 0.1)}); write(f"FirMid_{c}", o)
    for o, c in zip(load("fir_sapling", [f"fir_sapling_{c}" for c in "abc"]), "abc"):
        fix_uv(o, {}); write(f"FirSmall_{c}", o)


def plants():
    for folder, name, end in ("fern_02", "Fern", ""), ("shrub_03", "Shrub", "_LOD1"):
        for o, c in zip(load(folder, [f"{folder}_{c}{end}" for c in "abcd"]), "abcd"):
            fix_uv(o, {}); write(f"{name}_{c}", o)
    # Patches of grass, about 1.3 m wide, from the single scanned tufts.
    tufts = load("grass_medium_01", [f"grass_medium_01_{n}_LOD1" for n in ("large_a", "large_b", "large_c", "mid_a", "mid_b", "mid_c", "small_a", "small_b", "tall_a", "tall_b", "tall_c")])
    wild = load("grass_medium_02", [f"grass_medium_02_{c}" for c in "abcde"])
    for o in tufts + wild: fix_uv(o, {})
    for k, c in enumerate("abc"):
        r, parts = random.Random(k), []
        for i in range(26):
            s = r.choice(tufts if i % 4 else wild); o = s.copy(); o.data = s.data.copy()
            a, d = r.uniform(0, 6.283), 0.65 * r.random() ** 0.6
            o.data.transform(Matrix.Translation((d * np.cos(a), d * np.sin(a), 0)) @ Matrix.Rotation(r.uniform(0, 6.283), 4, "Z") @ Matrix.Scale(r.uniform(0.9, 1.5), 4))
            bpy.context.scene.collection.objects.link(o); parts.append(o)
        bpy.ops.object.select_all(action="DESELECT")
        for o in parts: o.select_set(True)
        bpy.context.view_layer.objects.active = parts[0]; bpy.ops.object.join()
        write(f"Grass_{c}", parts[0])


def solids():
    def many(folder, names, outs, contact=True):
        for o, n in zip(load(folder, names), outs):
            fix_uv(o, {})
            low = min(v.co.z for v in o.data.vertices)                  # some scans float above their origin
            o.data.transform(Matrix.Translation((0, 0, -low)))
            write(n, o, *([hull(o, "u")] if contact else []))
    many("rock_moss_set_01", [f"rock_moss_set_01_rock{i:02}" for i in range(1, 7)], [f"Rock_{i:02}" for i in range(1, 7)])
    many("rock_moss_set_02", [f"rock_moss_set_02_rock{i:02}" for i in range(7, 14)], [f"Rock_{i:02}" for i in range(7, 14)])
    many("boulder_01", ["boulder_01_LOD1"], ["Boulder"])
    many("dead_tree_trunk", ["dead_tree_trunk"], ["Log_a"]); many("dead_tree_trunk_02", ["dead_tree_trunk_02_LOD1"], ["Log_b"])
    many("tree_stump_01", ["tree_stump_01"], ["Stump"])
    many("dry_branches_medium_01", [f"dry_branches_medium_01_{c}" for c in "abc"], [f"Branch_{c}" for c in "abc"], False)
    many("bark_debris_01", [f"bark_debris_01_{c}_LOD3" for c in "abc"], [f"Bark_{c}" for c in "abc"], False)
    many("pine_roots", ["pine_roots_a", "pine_roots_b"], ["Roots_a", "Roots_b"], False)


def land():
    for name in "Ground", "Mountains":
        d = np.load(OUT / f"{name}.npz"); p, q = d["p"], d["q"]
        m = bpy.data.meshes.new(name); m.vertices.add(len(p)); m.vertices.foreach_set("co", p.ravel())
        m.loops.add(q.size); m.loops.foreach_set("vertex_index", q.ravel().astype("i4"))
        m.polygons.add(len(q)); m.polygons.foreach_set("loop_start", np.arange(0, q.size, 4, "i4"))
        m.update(calc_edges=True); assert not m.validate()
        m.color_attributes.new("Col", "BYTE_COLOR", "POINT").data.foreach_set("color", d["c"].ravel())
        m.uv_layers.new(name="UVMap").data.foreach_set("uv", (p[q.ravel()][:, :2] / 10).ravel())
        m.shade_smooth(); m.materials.append(bpy.data.materials.new(name))
        o = bpy.data.objects.new(name, m); bpy.context.scene.collection.objects.link(o); write(name, o)


JOBS = dict(fir=fir, saplings=saplings, plants=plants, solids=solids, land=land)
bpy.ops.wm.read_factory_settings(use_empty=True)
for job in sys.argv[sys.argv.index("--") + 1:]:
    JOBS[job]()
print("CHECK done")
