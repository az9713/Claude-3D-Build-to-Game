"""Makes the map /Game/Shore: lake shore and start of the forest. README.md has the command.
Run map/shore.py and assets/make_nature.py first. Needs the full editor (-ExecutePythonScript), like setup_content.py.
The variable SHORE_STEPS chooses the parts, for example "materials level". Default: all."""
import json, math, os
import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.normpath(os.path.join(HERE, "..", "assets", "nature", "build"))
SKY = os.path.normpath(os.path.join(HERE, "..", "assets", "nature", "src", "table_mountain_2_puresky", "table_mountain_2_puresky.hdr"))
STEPS = os.environ.get("SHORE_STEPS", "textures meshes materials level").split()
assets, edit = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
MP = unreal.MaterialProperty
SUN_YAW, SUN_HEIGHT = 200.0, 23.0       # where the sun stands: deg from east, counterclockwise (200 = west-southwest), and deg up
LEAVES = "Fir_ FirMid_ FirSmall_ Fern_ Shrub_ Grass_".split()


def run(tasks):
    tools.import_asset_tasks(tasks)
    for t in tasks:
        if not t.get_editor_property("imported_object_paths"): unreal.log_error("CHECK import failed: " + t.get_editor_property("filename"))


def job(path, folder, **more):
    t = unreal.AssetImportTask()
    for k, v in dict(filename=path, destination_path=folder, automated=True, replace_existing=True, save=False, async_=False, **more).items():
        t.set_editor_property(k, v)
    return t


# ---------------------------------------------------------------- textures and meshes
def textures():
    files = [f for f in sorted(os.listdir(BUILD)) if f.startswith("T_") and f.endswith(".png")]
    run([job(os.path.join(BUILD, f), "/Game/Nature/T") for f in files] + [job(SKY, "/Game/Nature/T", destination_name="T_Sky")])
    for f in files:
        t = unreal.load_asset("/Game/Nature/T/" + f[:-4])
        if f.endswith("_N.png"):
            t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            t.set_editor_property("srgb", False)
            t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
        elif any(w in f for w in ("Twig", "Fern", "Shrub", "Grass")):    # keep thin leaves visible in the small versions of the picture
            t.set_editor_property("do_scale_mips_for_alpha_coverage", True)
            t.set_editor_property("alpha_coverage_thresholds", unreal.Vector4(0, 0, 0, 0.4))
        assets.save_loaded_asset(t)
    assets.save_asset("/Game/Nature/T/T_Sky")


def meshes():
    names = [f[:-4] for f in sorted(os.listdir(BUILD)) if f.endswith(".fbx")]
    only = os.environ.get("SHORE_MESHES", "").split()
    names = [n for n in names if not only or n in only]
    tasks = []
    for n in names:
        p = unreal.InterchangeGenericAssetsPipeline()
        p.mesh_pipeline.set_editor_property("build_nanite", False)       # set below, together with the other Nanite settings
        p.mesh_pipeline.set_editor_property("collision", True)
        p.mesh_pipeline.set_editor_property("import_collision_according_to_mesh_name", True)
        p.material_pipeline.set_editor_property("import_materials", False)
        p.common_meshes_properties.set_editor_property("vertex_color_import_option", unreal.InterchangeVertexColorImportOption.IVCIO_REPLACE)
        stack = unreal.InterchangePipelineStackOverride(); stack.add_pipeline(p)
        tasks.append(job(os.path.join(BUILD, n + ".fbx"), "/Game/Nature/M", options=stack))
    run(tasks)
    for n in names:
        m = unreal.load_asset("/Game/Nature/M/" + n)
        leafy = any(n.startswith(w) for w in LEAVES)
        s = m.get_editor_property("nanite_settings")
        s.set_editor_property("enabled", True)
        if leafy: s.set_editor_property("shape_preservation", unreal.NaniteShapePreservation.VOXELIZE)
        if n == "Ground":                                                # the drone must touch the ground that the pilot sees
            s.set_editor_property("fallback_target", unreal.NaniteFallbackTarget.PERCENT_TRIANGLES)
            s.set_editor_property("fallback_percent_triangles", 1.0)
        m.set_editor_property("nanite_settings", s)
        body = m.get_editor_property("body_setup")
        if body and n == "Ground": body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        assets.save_loaded_asset(m)
        b = m.get_bounding_box()
        unreal.log("CHECK mesh {:12} {:9.0f} {:9.0f} {:9.0f} cm, slots {}, contact shapes {}".format(n, *(getattr(b.max, a) - getattr(b.min, a) for a in "xyz"),
            [str(x.material_slot_name) for x in m.static_materials], unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).get_convex_collision_count(m)))


# ---------------------------------------------------------------- materials
class Node:
    """One value in a material graph. Lets the formulas below look like formulas."""
    def __init__(self, mat, exp, out=""): self.mat, self.exp, self.out = mat, exp, out
    def pick(self, out): return Node(self.mat, self.exp, out)
    def _two(self, cls, other, flip=False):
        a, b = (value(self.mat, other), self) if flip else (self, value(self.mat, other))
        n = make(self.mat, cls); link(a, n, "A"); link(b, n, "B"); return n
    def __mul__(self, o): return self._two(unreal.MaterialExpressionMultiply, o)
    def __add__(self, o): return self._two(unreal.MaterialExpressionAdd, o)
    def __sub__(self, o): return self._two(unreal.MaterialExpressionSubtract, o)
    def __rsub__(self, o): return self._two(unreal.MaterialExpressionSubtract, o, True)
    def __truediv__(self, o): return self._two(unreal.MaterialExpressionDivide, o)
    __rmul__, __radd__ = __mul__, __add__


def make(mat, cls, **props):
    e = edit.create_material_expression(mat, cls)
    for k, v in props.items(): e.set_editor_property(k, v)
    return Node(mat, e)


def link(a, b, pin=""):
    if not edit.connect_material_expressions(a.exp, a.out, b.exp, pin): unreal.log_error(f"CHECK no link {a.exp.get_name()}.{a.out} -> {b.exp.get_name()}.{pin}")


def value(mat, v):
    if isinstance(v, Node): return v
    if isinstance(v, (int, float)): return make(mat, unreal.MaterialExpressionConstant, r=float(v))
    if len(v) == 2: return make(mat, unreal.MaterialExpressionConstant2Vector, r=v[0], g=v[1])
    return make(mat, unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(*v))


def func(mat, cls, **pins):
    n = make(mat, cls)
    for k, v in pins.items(): link(value(mat, v), n, k)
    return n


def code(mat, text, kind, **pins):
    n = make(mat, unreal.MaterialExpressionCustom, code=text, output_type=getattr(unreal.CustomMaterialOutputType, f"CMOT_FLOAT{kind}"))
    inputs = []
    for k in pins:
        i = unreal.CustomInput(); i.set_editor_property("input_name", k); inputs.append(i)
    n.exp.set_editor_property("inputs", inputs)
    for k, v in pins.items(): link(value(mat, v), n, k)
    return n


def number(mat, name, v): return make(mat, unreal.MaterialExpressionScalarParameter, parameter_name=name, default_value=v)
def color(mat, name, v): return make(mat, unreal.MaterialExpressionVectorParameter, parameter_name=name, default_value=unreal.LinearColor(*v))
def lerp(mat, a, b, t): return func(mat, unreal.MaterialExpressionLinearInterpolate, A=a, B=b, Alpha=t)


def tex(mat, name, uv=None, param=None):
    normal = name.endswith("_N")
    props = dict(texture=unreal.load_asset("/Game/Nature/T/" + name), sampler_source=unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS,
                 sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL if normal else unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    if param: props["parameter_name"] = param
    n = make(mat, unreal.MaterialExpressionTextureSampleParameter2D if param else unreal.MaterialExpressionTextureSample, **props)
    if uv is not None: link(uv, n, "UVs")
    return n.pick("RGB")


def material(name, build, **props):
    path = "/Game/Nature/" + name
    m = unreal.load_asset(path) if assets.does_asset_exist(path) else tools.create_asset(name, "/Game/Nature", unreal.Material, unreal.MaterialFactoryNew())
    edit.delete_all_material_expressions(m)
    graph = build(m)
    for k, v in props.items(): m.set_editor_property(k, v)               # after the graph: the water type does not compile without its nodes
    for prop, node in graph.items():
        node = value(m, node)
        if not edit.connect_material_property(node.exp, node.out, getattr(MP, "MP_" + prop)): unreal.log_error(f"CHECK {name}: no link to {prop}")
    if name not in ("M_Sky", "M_Water"):
        for use in ("NANITE", "INSTANCED_STATIC_MESHES", "VOXELS"): edit.set_material_usage(m, getattr(unreal.MaterialUsage, "MATUSAGE_" + use))
    for e in edit.recompile_material(m) or []: unreal.log_error(f"CHECK {name}: {e}")
    assets.save_loaded_asset(m)
    return m


def world_uv(m, meters):
    p = make(m, unreal.MaterialExpressionWorldPosition)
    xy = make(m, unreal.MaterialExpressionComponentMask, r=True, g=True, b=False, a=False); link(p, xy)
    return xy / (100.0 * meters)


def m_scan(m):                                                           # rocks, logs, bark: the scan as it is
    d = tex(m, "T_RockA_D", param="D")
    return dict(BASE_COLOR=d * color(m, "Tint", (1, 1, 1)), ROUGHNESS=d.pick("A"), NORMAL=tex(m, "T_RockA_N", param="N"), SPECULAR=number(m, "Specular", 0.35))


def m_trunk(m):                                                          # the scanned foot of the trunk goes over into bark
    up = make(m, unreal.MaterialExpressionTextureCoordinate, coordinate_index=1)
    d, b = tex(m, "T_FirTrunka_D", param="D"), tex(m, "T_FirBark_D", up)
    t = make(m, unreal.MaterialExpressionVertexColor).pick("R")
    return dict(BASE_COLOR=lerp(m, d, b, t), ROUGHNESS=lerp(m, d.pick("A"), b.pick("A"), t), NORMAL=lerp(m, tex(m, "T_FirTrunka_N", param="N"), tex(m, "T_FirBark_N", up), t), SPECULAR=0.3)


def m_leaf(m):
    """Foliage. Darkest: the light that a leaf shows in full shadow, so that the inside of the forest does not go black.
    Glow: sunlight that comes through the leaf. Hue: each plant has its own small color difference."""
    d = tex(m, "T_FirTwig_D", param="D")
    rnd = make(m, unreal.MaterialExpressionPerInstanceRandom)
    c = d * lerp(m, color(m, "HueA", (0.62, 0.74, 0.66)), color(m, "HueB", (0.98, 0.94, 0.72)), rnd) * number(m, "Bright", 1.0)
    return dict(BASE_COLOR=c, OPACITY_MASK=d.pick("A"), NORMAL=tex(m, "T_FirTwig_N", param="N"), ROUGHNESS=number(m, "Rough", 0.62), SPECULAR=0.25,
                SUBSURFACE_COLOR=c * color(m, "Glow", (0.55, 0.62, 0.22)), EMISSIVE_COLOR=c * color(m, "Darkest", (0.010, 0.012, 0.014)))


def m_ground(m):
    """Vertex color: R pebbles, G moss, B path. The edges follow the small light and dark parts of the pictures."""
    v = make(m, unreal.MaterialExpressionVertexColor)
    p = make(m, unreal.MaterialExpressionWorldPosition)
    layers = [("Litter", 2.0), ("Moss", 2.7), ("Soil", 3.15), ("Pebble", 2.16)]
    D, R, N = {}, {}, {}
    for n, size in layers:
        uv = world_uv(m, size); D[n], R[n], N[n] = tex(m, f"T_{n}_D", uv), None, tex(m, f"T_{n}_N", uv); R[n] = D[n].pick("A")
    tint = dict(Litter=(0.50, 0.56, 0.40), Moss=(0.62, 0.70, 0.60), Soil=(0.80, 0.80, 0.80), Pebble=(0.80, 0.82, 0.85))   # forest colors
    for n in D: D[n] = Node(m, (D[n] * tint[n]).exp)
    far = tex(m, "T_Moss_D", world_uv(m, 37.0))
    big = code(m, "return lerp(0.75, 1.3, saturate(dot(F, 0.333) * 4));", 1, F=far)
    edge = "float h = dot(T, 0.333); return saturate((W * 1.6 - 0.3 + (h - 0.12) * 1.5 - 0.5) * 3 + 0.5);"
    a = code(m, edge, 1, W=v.pick("G"), T=D["Moss"]); b = code(m, edge, 1, W=v.pick("B") * 0.8, T=D["Soil"]); c = code(m, edge, 1, W=v.pick("R"), T=D["Pebble"])
    mix = lambda f: lerp(m, lerp(m, lerp(m, f("Litter"), f("Moss"), a), f("Soil"), b), f("Pebble"), c)
    wet = code(m, "return smoothstep(0, 1, (24 + (dot(F, 0.333) - 0.12) * 60 + (dot(S, 0.333) - 0.2) * 25 - P.z) / 16);", 1, P=p, F=tex(m, "T_Moss_D", world_uv(m, 9.0)), S=D["Pebble"])   # cm above the lake
    base = mix(lambda n: D[n]) * big
    return dict(BASE_COLOR=lerp(m, base, base * (0.42, 0.42, 0.40), wet), ROUGHNESS=lerp(m, mix(lambda n: R[n]), 0.38, wet),
                NORMAL=mix(lambda n: N[n]), SPECULAR=lerp(m, 0.3, 0.5, wet) * code(m, "return saturate(P.z / 4 + 1);", 1, P=p))   # stones under water do not shine


def m_mountain(m):
    v = make(m, unreal.MaterialExpressionVertexColor)
    p = make(m, unreal.MaterialExpressionWorldPosition); n = make(m, unreal.MaterialExpressionVertexNormalWS)
    t = lambda size, axes: tex(m, "T_Cliff_D", code(m, f"return P.{axes} / {size * 100.0};", 2, P=p))
    side = code(m, "float3 w = pow(abs(N), 4); w /= w.x + w.y + w.z; return A * w.x + B * w.y + C * w.z;", 3, N=n, A=t(310, "yz"), B=t(310, "xz"), C=t(310, "xy"))
    wide = t(1700, "xy")
    c = code(m, """float d = dot(W, 0.333), e = dot(S, 0.333);
float3 rock = S * lerp(0.7, 1.7, saturate(d * 3)) * float3(1.05, 1.0, 0.97);
float3 wood = lerp(float3(0.012, 0.022, 0.012), float3(0.035, 0.05, 0.022), saturate(e * 4 - 0.2));
float f = saturate((V.r - 0.5 + (e - 0.16) * 2.5) * 3 + 0.5), s = saturate((V.g - 0.55 + (d - 0.16) * 2 + (0.16 - e) * 1.5) * 4 + 0.5);
return lerp(lerp(rock, wood, f), float3(0.75, 0.78, 0.82), s);""", 3, W=wide, S=side, V=v)
    return dict(BASE_COLOR=c, ROUGHNESS=0.9, SPECULAR=0.2)


def m_sky(m):
    """The photographed sky. TURN brings its sun to the direction of our sun."""
    s = make(m, unreal.MaterialExpressionTextureSample, texture=unreal.load_asset("/Game/Nature/T/T_Sky"),
             sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, sampler_source=unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
    p = make(m, unreal.MaterialExpressionWorldPosition); cam = make(m, unreal.MaterialExpressionCameraPositionWS)
    link(code(m, "float3 d = normalize(P - C); d.z = max(d.z, 0.004); float a = radians(T); return float3(d.x * cos(a) - d.y * sin(a), d.x * sin(a) + d.y * cos(a), d.z);",
              3, P=p, C=cam, T=number(m, "Turn", 0.0)), s, "UVs")
    # The photo is up to 100 times too bright near its sun for the screen. Above 0.4, press the light together, so that the clouds stay visible. Keep the small sun.
    return dict(EMISSIVE_COLOR=code(m, "float l = max(dot(C, float3(0.21, 0.72, 0.07)), 1e-4), k = 0.4, top = 1.1; "
                "return C * B * ((l < k ? l : k + (top - k) * (1 - exp(-(l - k) / (top - k)))) / l + 6 * saturate(l / 3000 - 0.2) / l);", 3, C=s.pick("RGB"), B=number(m, "Bright", 1.3)))


def m_water(m):
    t = make(m, unreal.MaterialExpressionTime)
    layer = lambda size, u, v: tex(m, "T_Water_N", code(m, f"return P.xy / {size * 100.0} + T * float2({u}, {v});", 2, P=make(m, unreal.MaterialExpressionWorldPosition), T=t))
    near = make(m, unreal.MaterialExpressionPixelDepth)
    # Depth of the water under this point, in cm. At the shore the waves and the mirror image go away slowly, and a thin broken line of foam moves.
    deep = code(m, "return max(B / D - 1, 0) * abs(C.z - P.z);", 1, B=make(m, unreal.MaterialExpressionSceneDepthWithoutWater), D=near,
                C=make(m, unreal.MaterialExpressionCameraPositionWS), P=make(m, unreal.MaterialExpressionWorldPosition))
    edge = code(m, "return smoothstep(0, 1, H / 5);", 1, H=deep)
    foam = code(m, "float s = N.x * 3 + M.y * 3; return saturate(1 - abs(H - 1.6 - sin(T * 0.8 + s * 2)) / 0.9) * saturate(0.4 + s) * 0.6;", 1,
                H=deep, T=t, N=layer(1.3, 0.01, 0.006), M=layer(6.0, -0.004, 0.003))
    n = code(m, "float k = K * lerp(0.35, 1, E) / (1 + D / 9000); return normalize(float3((A.xy + B.xy * 0.8 + C.xy * 0.5) * k, 1));", 3,
             A=layer(9.0, 0.012, 0.004), B=layer(3.7, -0.02, 0.017), C=layer(31.0, 0.003, -0.002), D=near, E=edge, K=number(m, "Waves", 0.16))
    w = make(m, unreal.MaterialExpressionSingleLayerWaterMaterialOutput)
    link(color(m, "Scatter", (0.00005, 0.00014, 0.00016)), w, "ScatteringCoefficients")      # per cm
    link(color(m, "Absorb", (0.0042, 0.0013, 0.0016)), w, "AbsorptionCoefficients")
    link(value(m, 0.2), w, "PhaseG")
    return dict(BASE_COLOR=(0.6, 0.62, 0.62), OPACITY=foam, ROUGHNESS=lerp(m, 0.03, 0.6, foam), SPECULAR=edge * 0.255, NORMAL=n)   # opacity = foam on top of the water


# Which picture belongs to which slot of the scans. The first word that fits wins.
SLOTS = [("fir_tree_01_twig", "Leaf", "FirTwig"), ("fir_sapling_medium_twigs", "Leaf", "FirMidTwig"), ("fir_sapling_twigs", "Leaf", "FirSmallTwig"),
         ("fir_tree_01_trunk_a", "Trunk", "FirTrunka"), ("fir_tree_01_trunk_b", "Trunk", "FirTrunkb"), ("fir_tree_01_trunk_c", "Trunk", "FirTrunkc"), ("fir_", "Scan", "FirBark"),
         ("fern_02", "Leaf", "Fern"), ("shrub_03", "Leaf", "Shrub"), ("grass_medium_01", "Leaf", "Grass"), ("grass_medium_02", "Leaf", "Grass2"),
         ("dead_tree_trunk_02", "Scan", "LogB"), ("dead_tree_trunk", "Scan", "LogA"), ("tree_stump_01", "Scan", "Stump"), ("dry_branches", "Scan", "Branch"), ("bark_debris", "Scan", "Bark"),
         ("pine_roots_a", "Scan", "RootsA"), ("pine_roots_b", "Scan", "RootsB"), ("rock_moss_set_01", "Scan", "RockA"), ("rock_moss_set_02", "Scan", "RockB"), ("boulder_01", "Scan", "Boulder")]


def materials():
    leaf = dict(blend_mode=unreal.BlendMode.BLEND_MASKED, two_sided=True, shading_model=unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE, opacity_mask_clip_value=0.4)
    base = dict(Scan=material("M_Scan", m_scan), Trunk=material("M_Trunk", m_trunk), Leaf=material("M_Leaf", m_leaf, **leaf))
    single = dict(Ground=material("M_Ground", m_ground), Mountains=material("M_Mountain", m_mountain))
    material("M_Sky", m_sky, shading_model=unreal.MaterialShadingModel.MSM_UNLIT, two_sided=True, is_sky=True)
    material("M_Water", m_water, shading_model=unreal.MaterialShadingModel.MSM_SINGLE_LAYER_WATER)
    made = {}
    for _, kind, pic in SLOTS:
        path = f"/Game/Nature/MI_{pic}"
        i = unreal.load_asset(path) if assets.does_asset_exist(path) else tools.create_asset(f"MI_{pic}", "/Game/Nature", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        edit.set_material_instance_parent(i, base[kind])
        for x in "DN": edit.set_material_instance_texture_parameter_value(i, x, unreal.load_asset(f"/Game/Nature/T/T_{pic}_{x}"))
        if pic in ("Fern", "Shrub", "Grass", "Grass2"): edit.set_material_instance_scalar_parameter_value(i, "Bright", 1.7)
        edit.update_material_instance(i); assets.save_loaded_asset(i); made[pic] = i
    for path in assets.list_assets("/Game/Nature/M", recursive=False):
        m = unreal.load_asset(path)
        if not isinstance(m, unreal.StaticMesh): continue
        for k, s in enumerate(m.static_materials):
            name = str(s.material_slot_name)
            m.set_material(k, single[m.get_name()] if m.get_name() in single else next(made[pic] for word, _, pic in SLOTS if name.startswith(word)))
        assets.save_loaded_asset(m)


# ---------------------------------------------------------------- the map
def level():
    data = json.load(open(os.path.join(BUILD, "place.json")))
    world = unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    mesh = lambda n: unreal.load_asset("/Game/Nature/M/" + n)

    def spawn(cls, at=(0, 0, 0), pitch=0, yaw=0):                         # m and deg of map/plan.py
        return actors.spawn_actor_from_class(cls, unreal.Vector(at[0] * 100, -at[1] * 100, at[2] * 100), unreal.Rotator(roll=0, pitch=pitch, yaw=-yaw))

    def solid(label, m, at, yaw=0, pitch=0, roll=0, size=1.0):
        a = spawn(unreal.StaticMeshActor, at)
        a.set_actor_rotation(unreal.Rotator(roll=roll, pitch=pitch, yaw=-yaw), False)
        a.set_actor_scale3d(unreal.Vector(size, size, size) if isinstance(size, (int, float)) else unreal.Vector(*size))
        a.static_mesh_component.set_editor_property("static_mesh", m); a.set_actor_label(label); return a

    ground = solid("Ground", mesh("Ground"), (0, 0, 0))
    far = solid("Mountains", mesh("Mountains"), (0, 0, 0)).static_mesh_component
    far.set_editor_property("cast_shadow", False); far.set_collision_profile_name("NoCollision")   # its contact shape covers the full map
    water = solid("Lake", unreal.load_asset("/Engine/BasicShapes/Plane"), (0, 150, 0), size=(320, 260, 1))
    water.static_mesh_component.set_material(0, unreal.load_asset("/Game/Nature/M_Water")); water.static_mesh_component.set_editor_property("cast_shadow", False)

    for a in ground, water: a.static_mesh_component.set_editor_property("affect_distance_field_lighting", False)   # too large: they make all ambient light black

    for name, places in data["items"].items():
        path = f"/Game/Nature/F/F_{name}"
        f = unreal.load_asset(path) if assets.does_asset_exist(path) else tools.create_asset(f"F_{name}", "/Game/Nature/F", unreal.FoliageType_InstancedStaticMesh, unreal.FoliageType_InstancedStaticMeshFactory())
        f.set_editor_property("mesh", mesh(name))
        contact = name.startswith(("Fir_", "Rock", "Boulder", "Log", "Stump"))
        b = f.get_editor_property("body_instance"); b.set_editor_property("collision_profile_name", "BlockAll" if contact else "NoCollision"); f.set_editor_property("body_instance", b)
        small = name.startswith(("Bark", "Branch", "Shrub", "Roots"))
        f.set_editor_property("cast_shadow", not small)
        if small or name.startswith(("Grass", "Fern")):
            c = unreal.Int32Interval(); c.set_editor_property("min", 5000); c.set_editor_property("max", 7000); f.set_editor_property("cull_distance", c)
        assets.save_loaded_asset(f)
        unreal.InstancedFoliageActor.add_instances_and_wait(world, f, [unreal.Transform(unreal.Vector(x * 100, -y * 100, z * 100), unreal.Rotator(roll=r, pitch=p, yaw=w), unreal.Vector(s, s, s))
                                                                      for x, y, z, w, p, r, s in places])

    # Gate 4: an arch of driftwood, 4 m wide and 1.8 m high above the water.
    (ax, ay, _), (sx, sy) = data["arch"]["at"], data["arch"]["side"]; along = math.degrees(math.atan2(sy, sx)); log = mesh("Log_a")
    big = mesh("Log_b")
    for k, turn in (2.75, 20), (-2.75, 200): solid("Gate4_Post", big, (ax + sx * k, ay + sy * k, 1.0), along + turn, 82, size=1.05)
    solid("Gate4_Top", big, (ax, ay, 2.68), along, -10, size=1.65)
    # A raft of logs near gate 3: the start, only for this first part of the map.
    start = min(range(len(data["route"])), key=lambda i: math.dist(data["route"][i][:2], (13.0, 121.0))); a, b = data["route"][start], data["route"][start + 3]
    go = math.atan2(b[1] - a[1], b[0] - a[0])
    for i in range(6): d = (i - 2.5) * 0.27; solid("Raft", log, (a[0] - math.sin(go) * d, a[1] + math.cos(go) * d, -0.12), math.degrees(go) + (180 if i % 2 else 0) + i % 3 - 1)
    spawn(unreal.PlayerStart, (a[0], a[1], 0.6), 0, math.degrees(go))

    sun = spawn(unreal.DirectionalLight, (0, 0, 50), -SUN_HEIGHT, SUN_YAW + 180).light_component
    sky = spawn(unreal.SkyLight, (0, 150, 40)).light_component
    for c in (sun, sky): c.set_mobility(unreal.ComponentMobility.MOVABLE)
    for k, v in dict(intensity=7.0, light_color=unreal.Color(r=255, g=214, b=165, a=255), atmosphere_sun_light=False, dynamic_shadow_distance_movable_light=16000.0,
                     dynamic_shadow_cascades=4, cascade_distribution_exponent=2.5, light_source_angle=0.6, volumetric_scattering_intensity=1.6,
                     cast_volumetric_shadow=True, forward_shading_priority=1).items(): sun.set_editor_property(k, v)
    for k, v in dict(source_type=unreal.SkyLightSourceType.SLS_CAPTURED_SCENE, sky_distance_threshold=60000.0, intensity=1.3, lower_hemisphere_is_black=False,
                     lower_hemisphere_color=unreal.LinearColor(0.05, 0.055, 0.035)).items(): sky.set_editor_property(k, v)
    dome = solid("Sky", unreal.load_asset("/Engine/BasicShapes/Sphere"), (0, 0, 0), size=36000.0).static_mesh_component
    dome.set_editor_property("cast_shadow", False); dome.set_collision_profile_name("NoCollision")
    dome.set_material(0, unreal.load_asset("/Game/Nature/M_Sky"))
    fog = spawn(unreal.ExponentialHeightFog, (0, 150, 0)).get_component_by_class(unreal.ExponentialHeightFogComponent)
    for k, v in dict(fog_density=0.0012, fog_height_falloff=0.002, fog_inscattering_luminance=unreal.LinearColor(0.20, 0.27, 0.36), directional_inscattering_luminance=unreal.LinearColor(0.5, 0.36, 0.2),
                     directional_inscattering_exponent=6.0, fog_cutoff_distance=1500000.0,   # cm: behind the mountains, in front of the sky ball. Without it the fog hides the clouds
                     enable_volumetric_fog=True, volumetric_fog_distance=12000.0, volumetric_fog_extinction_scale=8.0,
                     volumetric_fog_scattering_distribution=0.55).items(): fog.set_editor_property(k, v)
    look = spawn(unreal.PostProcessVolume); look.set_editor_property("unbound", True); s = look.get_editor_property("settings")
    for k, v in dict(auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL, auto_exposure_bias=0.6, auto_exposure_apply_physical_camera_exposure=False, bloom_intensity=0.4,
                     vignette_intensity=0.25, ambient_occlusion_intensity=0.7, ambient_occlusion_radius=120.0, film_grain_intensity=0.0).items():
        s.set_editor_property("override_" + k, True); s.set_editor_property(k, v)
    look.set_editor_property("settings", s)
    unreal.log(f"CHECK map saved: {unreal.EditorLoadingAndSavingUtils.save_map(world, '/Game/Shore')}, {sum(map(len, data['items'].values()))} scans placed")


for step in STEPS: globals()[step]()
unreal.log("CHECK done")
