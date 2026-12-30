"""Turns the 3D Builds export into game meshes: siskin5.fbx, and check pictures from the re-imported file.
Usage: set BLENDER_USER_RESOURCES to an empty folder, then: blender.exe -b -P make_fbx.py
Without that setting, the empty start below seems to make Blender remove your add-on libraries from your profile
until its next normal start. The setting is the proposed prevention; it has not been tested.
Meshes: Frame, Battery, Camera, Rotor_1 to Rotor_4.
Blender axes: X forward, Y left, Z up, meters. Unreal then gets X forward, Y right, Z up, centimeters.
Origins: Frame and Battery at the center of gravity; Camera on its tilt axis; each rotor on its motor axis, at propeller height."""
import base64, json, math, pathlib, re
import bpy, numpy as np
from mathutils import Vector

here = pathlib.Path(__file__).resolve().parent
process = here.parent / "process"
d = json.loads((process / "export" / "siskin5.json").read_text(encoding="utf-8"))
mp = json.loads((process / "export" / "mass_properties.json").read_text())
M = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.0]])        # design axes to flight axes
cg = np.array(mp["all"]["cg_mm"])
SPUN = {1: 20, 2: 70, 3: 15, 4: 50}                        # deg: the pose in the export (design-log.md). Set back to zero here.
pivot = {"Frame": cg, "Battery": cg, "Camera": np.array([0, -52, 22.5]),
         **{f"Rotor_{i}": np.array(mp["parts"][f"prop_{i}"]["cg_mm"]) for i in SPUN}}
LOOK = {"Carbon fiber": (0, .45), "Steel": (1, .35), "6061-T6": (1, .35), "7075-T6": (1, .3), "TPU": (0, .7),
        "FR4": (0, .5), "Silicone foam": (0, .9), "Nylon webbing": (0, .9), "Polycarbonate": (0, .3)}   # metallic, roughness


def owner(name):
    m = re.fullmatch(r"(?:bell|prop)_(\d)", name)
    if m: return f"Rotor_{m[1]}"
    m = re.fullmatch(r"prop_nut\[(\d)\]", name)
    if m: return f"Rotor_{int(m[1]) + 1}"
    return {"camera": "Camera", "battery": "Battery"}.get(name, "Frame")


def face_colors(file):                                     # lines such as:  color glass "#3d6fd6"
    text = (process / "source" / "project" / (file + ".txt")).read_text(encoding="utf-8")
    return dict(re.findall(r'^\s*color (\w+)(?:\.\w+)? "(#\w{6})"', text, re.M))


def material(kind, color):
    name = f"M_{re.sub(r'[^A-Za-z0-9]', '', kind)}_{color[1:]}"
    if name in bpy.data.materials: return bpy.data.materials[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    rgb = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    b.inputs["Base Color"].default_value = (*[c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in rgb], 1)
    b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = LOOK.get(kind, (0, .5))
    return m


bpy.ops.wm.read_factory_settings(use_empty=True)
parts = {}
for b in d["bodies"]:
    s, name = d["shapes"][b["shape"]], b["id"].split("#")[1]
    array = lambda k, t: np.frombuffer(base64.b64decode(s[k]), t).reshape(-1, 3)
    A = np.array(b["matrix"], float).reshape(4, 4).T
    R, T, who = A[:3, :3], A[:3, 3], owner(name)
    if who == "Camera": R = np.eye(3)                      # zero tilt
    if who.startswith("Rotor"):
        a = -math.radians(SPUN[int(who[-1])])
        Z = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
        R, T = Z @ R, Z @ (T - pivot[who]) + pivot[who]
    p = (array("positions", "<f4") @ R.T + T - pivot[who]) @ M.T * 1e-3
    n = array("normals", "<f4") @ R.T @ M.T
    t = array("indices", "<u4").astype(int)
    colors, mats = face_colors(b["file"]), np.empty(len(t), object)
    for f, g in zip(s["faces"], b["faces"]):
        c = next((colors[x] for x in g.get("features", []) if x in colors), b["color"])
        mats[f["first"]:f["first"] + f["count"]] = material(b["material"], c).name
    assert all(mats), name
    q = parts.setdefault(who, {"p": [], "n": [], "t": [], "m": [], "count": 0})
    q["p"].append(p); q["n"].append(n); q["t"].append(t + q["count"]); q["m"].append(mats); q["count"] += len(p)
for who, q in parts.items():
    mesh = bpy.data.meshes.new(who); mats = np.concatenate(q["m"]); names = sorted(set(mats))
    mesh.from_pydata(np.concatenate(q["p"]).tolist(), [], np.concatenate(q["t"]).tolist())
    for n in names: mesh.materials.append(bpy.data.materials[n])
    mesh.polygons.foreach_set("material_index", [names.index(m) for m in mats])
    mesh.shade_smooth(); mesh.normals_split_custom_set_from_vertices(np.concatenate(q["n"]).tolist())
    bpy.context.collection.objects.link(bpy.data.objects.new(who, mesh))
fbx = str(here / "siskin5.fbx")
bpy.ops.export_scene.fbx(filepath=fbx, object_types={"MESH"}, mesh_smooth_type="FACE", add_leaf_bones=False, bake_anim=False)

# Check: read the file back, measure it, and draw it assembled.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=fbx)
bpy.context.view_layer.update()
objects = {o.name: o for o in bpy.data.objects}
points = {n: np.array([o.matrix_world @ x.co for x in o.data.vertices]) * 1e3 for n, o in objects.items()}
for n, v in sorted(points.items()):
    print(f"CHECK {n:8} {len(objects[n].data.polygons):6} triangles, size {np.round(np.ptp(v, 0), 2)} mm, from {np.round(v.min(0), 2)}")
v = points["Rotor_1"]
print(f"CHECK propeller diameter {2 * np.hypot(v[:, 0], v[:, 1]).max():.3f} mm, design 129.5")
for n, o in objects.items(): o.location = [x * 1e-3 for x in M @ (pivot[n] - cg)]
print("CHECK motor 1 to motor 2:", round((objects["Rotor_1"].location - objects["Rotor_2"].location).length * 1e3, 3), "mm, design 160.004")
s = bpy.context.scene
s.render.engine = "BLENDER_EEVEE"; s.view_settings.view_transform = "Standard"
s.render.resolution_x, s.render.resolution_y = 960, 640
s.world = bpy.data.worlds.new("W"); s.world.use_nodes = True
s.world.node_tree.nodes["Background"].inputs[0].default_value = (.6, .7, .8, 1)
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sun.data.energy = 3; sun.rotation_euler = (.7, .3, 0)
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); cam.data.clip_start = .01
s.collection.objects.link(sun); s.collection.objects.link(cam); s.camera = cam
for shot, place in {"front": (.38, .28, .24), "rear": (-.38, -.28, .2)}.items():
    cam.location = place; cam.rotation_euler = (-Vector(place)).to_track_quat("-Z", "Y").to_euler()
    s.render.filepath = str(here / f"check-{shot}.png"); bpy.ops.render.render(write_still=True)
print("CHECK done")
