"""Makes all Unreal content of SiskinSim: the drone meshes, three materials and the map /Game/Field.
Run it again after a change of siskin5.fbx. README.md has the command.
It needs the full editor (-ExecutePythonScript). In a commandlet, Unreal 5.9 does not spawn actors."""
import os
import unreal

FBX = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "siskin5.fbx"))
PARTS = ["Frame", "Battery", "Camera", "Rotor_1", "Rotor_2", "Rotor_3", "Rotor_4"]
assets, edit = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()


def import_drone():
    pipeline = unreal.InterchangeGenericAssetsPipeline()
    pipeline.mesh_pipeline.set_editor_property("build_nanite", False)
    pipeline.mesh_pipeline.set_editor_property("collision", False)     # the pawn has one simple box
    stack = unreal.InterchangePipelineStackOverride()
    stack.add_pipeline(pipeline)
    task = unreal.AssetImportTask()
    for name, value in dict(filename=FBX, destination_path="/Game/Drone", automated=True, replace_existing=True,
                            save=True, async_=False, options=stack).items():
        task.set_editor_property(name, value)
    tools.import_asset_tasks([task])
    unreal.log("CHECK imported: " + ", ".join(sorted(str(p) for p in task.get_editor_property("imported_object_paths"))))
    for part in PARTS:
        mesh = unreal.load_asset(f"/Game/Drone/{part}")
        box = mesh.get_bounding_box()
        unreal.log("CHECK {:8} X {:8.3f} {:8.3f}  Y {:8.3f} {:8.3f}  Z {:8.3f} {:8.3f} cm, {} triangles, {} materials".format(
            part, box.min.x, box.max.x, box.min.y, box.max.y, box.min.z, box.max.z,
            mesh.get_num_triangles(0), len(mesh.static_materials)))
    shape = unreal.load_asset("/Game/Drone/Rotor_1").get_static_mesh_description(0)
    points = [shape.get_vertex_position(unreal.VertexID(i)) for i in range(shape.get_vertex_count())]
    unreal.log(f"CHECK propeller radius {max((p.x ** 2 + p.y ** 2) ** 0.5 for p in points):.4f} cm, design 6.475")


def material(name, color, custom=None):
    if assets.does_asset_exist(f"/Game/{name}"):
        assets.delete_asset(f"/Game/{name}")
    m = tools.create_asset(name, "/Game", unreal.Material, unreal.MaterialFactoryNew())
    if custom:                                                          # a line pattern from the world position
        node = edit.create_material_expression(m, unreal.MaterialExpressionCustom, -300, 0)
        node.set_editor_property("code", custom)
        node.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", "P")
        node.set_editor_property("inputs", [pin])
        where = edit.create_material_expression(m, unreal.MaterialExpressionWorldPosition, -600, 0)
        edit.connect_material_expressions(where, "", node, "P")
    else:
        node = edit.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -300, 0)
        node.set_editor_property("constant", unreal.LinearColor(*color))
    edit.connect_material_property(node, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = edit.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 200)
    rough.set_editor_property("r", 0.9)
    edit.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    edit.recompile_material(m)
    assets.save_loaded_asset(m)
    return m


# Lines every 1 m (thin) and every 10 m (bright). A line is never narrower than one pixel. Far away it fades out.
GRID = """
float2 p = P.xy / 100;
float2 w = max(fwidth(p), 0.0001);
float2 a = abs(frac(p + 0.5) - 0.5);
float2 b = abs(frac(p / 10 + 0.5) - 0.5) * 10;
float2 thin = saturate((0.01 + w * 0.5 - a) / w) * saturate(1 - w * 4);
float2 wide = saturate((0.05 + w * 0.5 - b) / w) * saturate(1 - w * 0.4);
float3 c = lerp(float3(0.10, 0.16, 0.08), float3(0.16, 0.22, 0.13), max(thin.x, thin.y));
return lerp(c, float3(0.75, 0.75, 0.70), max(wide.x, wide.y));
"""


def build_map():
    grid = material("M_Grid", None, GRID)
    gate = material("M_Gate", (0.9, 0.18, 0.02))
    pad = material("M_Pad", (0.05, 0.12, 0.35))
    world = unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    cube, cylinder = (unreal.load_asset(f"/Engine/BasicShapes/{n}") for n in ("Cube", "Cylinder"))

    def spawn(cls, at=(0, 0, 0), pitch=0, yaw=0):                       # cm, deg
        return actors.spawn_actor_from_class(cls, unreal.Vector(*at), unreal.Rotator(roll=0, pitch=pitch, yaw=yaw))

    def shape(label, mesh, mat, at, size, yaw=0):
        a = spawn(unreal.StaticMeshActor, at, 0, yaw)
        a.set_actor_scale3d(unreal.Vector(*[s / 100 for s in size]))
        a.static_mesh_component.set_editor_property("static_mesh", mesh)
        a.static_mesh_component.set_material(0, mat)
        a.set_actor_label(label)

    shape("Ground", cube, grid, (0, 0, -50), (2000000, 2000000, 100))
    shape("StartPad", cylinder, pad, (0, 0, 1), (150, 150, 2))
    # A right-hand loop. Each opening is 2 m wide and 2 m high.
    for i, (x, y, yaw) in enumerate([(1500, 0, 0), (3000, 1500, 90), (1500, 3000, 180), (0, 1500, 270)], 1):
        side = unreal.MathLibrary.get_right_vector(unreal.Rotator(roll=0, pitch=0, yaw=yaw))
        for s in (-1, 1):
            shape(f"Gate{i}_Post", cube, gate, (x + side.x * 105 * s, y + side.y * 105 * s, 105), (10, 10, 210), yaw)
        shape(f"Gate{i}_Top", cube, gate, (x, y, 205), (10, 200, 10), yaw)

    spawn(unreal.PlayerStart, (0, 0, 10))
    sun = spawn(unreal.DirectionalLight, (0, 0, 1000), -40, 35).light_component
    sun.set_mobility(unreal.ComponentMobility.MOVABLE)
    sun.set_editor_property("intensity", 4.0)
    sun.set_editor_property("atmosphere_sun_light", True)
    sun.set_editor_property("forward_shading_priority", 1)              # the main light. Else Unreal shows a warning in the game.
    sun.set_editor_property("dynamic_shadow_distance_movable_light", 6000.0)
    # Weak light from the ground. Without it, undersides are black. The lower hemisphere color of the sky light did not change that.
    ground = spawn(unreal.DirectionalLight, (0, 0, 1000), 90).light_component
    ground.set_mobility(unreal.ComponentMobility.MOVABLE)
    ground.set_editor_property("intensity", 0.5)
    ground.set_editor_property("light_color", unreal.Color(r=225, g=230, b=215, a=255))
    ground.set_editor_property("cast_shadows", False)
    ground.set_editor_property("atmosphere_sun_light", False)
    spawn(unreal.SkyAtmosphere)
    sky = spawn(unreal.SkyLight, (0, 0, 1000)).light_component
    sky.set_mobility(unreal.ComponentMobility.MOVABLE)
    count = len(actors.get_all_level_actors())
    unreal.log(f"CHECK map saved: {unreal.EditorLoadingAndSavingUtils.save_map(world, '/Game/Field')}, {count} actors")


import_drone()
build_map()
unreal.log("CHECK done")
