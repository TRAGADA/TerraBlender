import math
import os
import sys
import time
import bpy
from mathutils import Vector

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def eval_object_depsgraph(obj):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    return obj.evaluated_get(depsgraph)


def assert_no_nans_mesh(mesh, label):
    for v in mesh.vertices:
        for c in v.co:
            assert math.isfinite(c), f"[{label}] Non-finite vertex coordinate: {v.co}"


def make_gn_object(name):
    mesh = bpy.data.meshes.new(name + "_BaseMesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mod = obj.modifiers.new(name="GN", type='NODES')
    ng = bpy.data.node_groups.new(name + "_Tree", 'GeometryNodeTree')
    ng.interface.new_socket(name="Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    mod.node_group = ng
    out_node = ng.nodes.new('NodeGroupOutput')
    out_node.location = (900, 0)
    return obj, ng, out_node


def set_input(node, name, value):
    sock = node.inputs.get(name)
    assert sock is not None, f"Socket '{name}' not found on {node.bl_idname}. Available: {[s.name for s in node.inputs]}"
    sock.default_value = value


def count_evaluated_geometry(obj):
    """Returns (realized_verts, realized_faces, num_instances) for evaluated object."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    mesh_verts = 0
    mesh_faces = 0
    inst_count = 0
    if eval_obj.type == 'MESH' and eval_obj.data:
        mesh_verts = len(eval_obj.data.vertices)
        mesh_faces = len(eval_obj.data.polygons)
        assert_no_nans_mesh(eval_obj.data, obj.name)
    for inst in depsgraph.object_instances:
        if inst.is_instance and inst.parent == eval_obj:
            inst_count += 1
    return mesh_verts, mesh_faces, inst_count


def get_mesh_bbox_size(obj):
    eval_obj = eval_object_depsgraph(obj)
    mesh = eval_obj.data
    xs = [v.co.x for v in mesh.vertices]
    ys = [v.co.y for v in mesh.vertices]
    zs = [v.co.z for v in mesh.vertices]
    return Vector((max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)))


def test_1_node_registration_and_scale_factor_sockets():
    print("\n=== TEST 1: All 11 Flora/Ecology Nodes + Universal 'Scale Factor' Socket Audit ===")
    all_scale_nodes = [
        # 11 new Flora & Ecology nodes
        "GeometryNodeTerraFloraStem",
        "GeometryNodeTerraFloraBranch",
        "GeometryNodeTerraFloraSpaceColonizer",
        "GeometryNodeTerraFloraPhysics",
        "GeometryNodeTerraFloraMesher",
        "GeometryNodeTerraFloraLeaf",
        "GeometryNodeTerraFloraFoliage",
        "GeometryNodeTerraFloraWind",
        "GeometryNodeTerraFloraPlant",
        "GeometryNodeTerraEcology",
        "GeometryNodeTerraEcoScatter",
        # 16 dimensional Terra terrain / tiling / scatter nodes
        "GeometryNodeTerraMountain",
        "GeometryNodeTerraPlates",
        "GeometryNodeTerraDunes",
        "GeometryNodeTerraCanyon",
        "GeometryNodeTerraCrater",
        "GeometryNodeTerraVolcano",
        "GeometryNodeTerraIsland",
        "GeometryNodeTerraVoronoi",
        "GeometryNodeTerraFBM",
        "GeometryNodeTerraHorizonExtend",
        "GeometryNodeTerraRockGenerator",
        "GeometryNodeTerraTreeGenerator",
        "GeometryNodeTerraBushGenerator",
        "GeometryNodeTerraTerrainScatter",
        "GeometryNodeTerraMicroDetails",
        "GeometryNodeTerraCanopyDisplace",
    ]
    ng = bpy.data.node_groups.new("RegTest", 'GeometryNodeTree')
    for bl_id in all_scale_nodes:
        n = ng.nodes.new(bl_id)
        assert n is not None, f"Failed to instantiate {bl_id}"
        sf_sock = n.inputs.get("Scale Factor")
        assert sf_sock is not None, f"Missing 'Scale Factor' socket on {bl_id}!"
        assert abs(sf_sock.default_value - 1.0) < 1e-5, f"Default Scale Factor != 1.0 on {bl_id}"
    bpy.data.node_groups.remove(ng)

    assert hasattr(bpy.types, "NODE_MT_category_GEO_TERRA_FLORA"), "Missing Terra Flora add menu!"
    assert hasattr(bpy.types, "NODE_MT_category_GEO_TERRA_ECOLOGY"), "Missing Terra Ecology add menu!"
    print(f"  [OK] Verified universal 'Scale Factor' (default=1.0) on all {len(all_scale_nodes)} Terra/Flora/Ecology nodes.")


def test_2_modular_broadleaf_pipeline():
    print("\n=== TEST 2: Modular 1:1 Broadleaf Oak Pipeline (7-Node Composition + Pipe Model) ===")
    clear_scene()
    obj, ng, out_node = make_gn_object("ModularOak")

    n_stem = ng.nodes.new("GeometryNodeTerraFloraStem")
    set_input(n_stem, "Height", 12.0)
    set_input(n_stem, "Base Radius", 0.48)
    set_input(n_stem, "Segments", 14)

    n_b1 = ng.nodes.new("GeometryNodeTerraFloraBranch")
    set_input(n_b1, "Phyllotaxis", 'Spiral (Golden 137.5°)')
    set_input(n_b1, "Crown Shape", 'Hemispherical')
    set_input(n_b1, "Density", 0.9)
    set_input(n_b1, "Max Children", 9)
    set_input(n_b1, "Length Ratio", 0.65)

    n_b2 = ng.nodes.new("GeometryNodeTerraFloraBranch")
    set_input(n_b2, "Phyllotaxis", 'Sympodial (Forking)')
    set_input(n_b2, "Density", 0.7)
    set_input(n_b2, "Max Children", 5)
    set_input(n_b2, "Length Ratio", 0.55)

    n_sc = ng.nodes.new("GeometryNodeTerraFloraSpaceColonizer")
    set_input(n_sc, "Mode", 'Crown Volume')
    set_input(n_sc, "Attractor Count", 450)
    set_input(n_sc, "Crown Center", (0.0, 0.0, 10.5))
    set_input(n_sc, "Crown Radii", (6.5, 6.5, 5.0))
    set_input(n_sc, "Influence Radius", 4.0)
    set_input(n_sc, "Kill Radius", 0.8)
    set_input(n_sc, "Step Length", 0.55)
    set_input(n_sc, "Iterations", 24)

    n_phys = ng.nodes.new("GeometryNodeTerraFloraPhysics")
    set_input(n_phys, "Apply Pipe Model", True)
    set_input(n_phys, "Pipe Exponent", 2.2)
    set_input(n_phys, "Tip Radius", 0.012)
    set_input(n_phys, "Root Flare", 0.45)
    set_input(n_phys, "Gravity Sag", 0.14)
    set_input(n_phys, "Prune Light Threshold", 0.05)

    n_mesh = ng.nodes.new("GeometryNodeTerraFloraMesher")
    set_input(n_mesh, "Radial Segments", 14)
    set_input(n_mesh, "Bark Depth", 0.035)
    set_input(n_mesh, "Collar Blend", 0.75)

    n_leaf = ng.nodes.new("GeometryNodeTerraFloraLeaf")
    set_input(n_leaf, "Organ Type", 'Lobed Leaf (Oak)')
    set_input(n_leaf, "Length", 0.24)
    set_input(n_leaf, "Width", 0.15)

    n_fol = ng.nodes.new("GeometryNodeTerraFloraFoliage")
    set_input(n_fol, "Min Order", 2)
    set_input(n_fol, "Density", 7.0)
    set_input(n_fol, "Phototropism", 0.65)

    n_join = ng.nodes.new("GeometryNodeJoinGeometry")

    ng.links.new(n_stem.outputs["Skeleton"], n_b1.inputs["Skeleton"])
    ng.links.new(n_b1.outputs["Skeleton"], n_b2.inputs["Skeleton"])
    ng.links.new(n_b2.outputs["Skeleton"], n_sc.inputs["Skeleton"])
    ng.links.new(n_sc.outputs["Skeleton"], n_phys.inputs["Skeleton"])
    ng.links.new(n_phys.outputs["Skeleton"], n_mesh.inputs["Skeleton"])
    ng.links.new(n_phys.outputs["Skeleton"], n_fol.inputs["Skeleton"])
    ng.links.new(n_leaf.outputs["Organ Mesh"], n_fol.inputs["Organ Geometry"])
    ng.links.new(n_mesh.outputs["Mesh"], n_join.inputs["Geometry"])
    ng.links.new(n_fol.outputs["Foliage"], n_join.inputs["Geometry"])
    ng.links.new(n_join.outputs["Geometry"], out_node.inputs["Geometry"])

    t0 = time.perf_counter()
    verts, faces, insts = count_evaluated_geometry(obj)
    dt = (time.perf_counter() - t0) * 1000.0
    print(f"  Modular 1:1 Oak evaluated in {dt:.1f} ms: {verts} wood verts, {faces} faces, {insts} leaf instances")
    assert verts > 2000 and faces > 1500 and insts > 200

    eval_mesh = eval_object_depsgraph(obj).data
    radii = [d.value for d in eval_mesh.attributes["flora_radius"].data]
    orders = [d.value for d in eval_mesh.attributes["flora_order"].data]
    trunk_max_r = max(r for r, o in zip(radii, orders) if o < 0.5)
    twig_min_r = min(r for r, o in zip(radii, orders) if o >= 1.5)
    print(f"  Pipe Model check: trunk max radius = {trunk_max_r:.4f} m, twig min radius = {twig_min_r:.4f} m")
    assert trunk_max_r > twig_min_r * 3.0
    print("  [OK] Modular 1:1 Broadleaf Oak pipeline passed!")


def test_3_all_18_species_and_scale_invariance():
    print("\n=== TEST 3: All 18 Botanical Species (Auto 1:1 Real Heights) + Wind + Scale Factor Invariance ===")
    clear_scene()

    species_list = [
        'Oak (Quercus — 18m)',
        'European Beech (Fagus sylvatica — 24m)',
        'Sycamore Maple (Acer — 19m)',
        'Alpine Spruce (Picea abies — 26m)',
        'Silver Fir (Abies alba — 28m)',
        'European Larch (Larix decidua — 22m)',
        'Scots Pine (Pinus sylvestris — 18m)',
        'Swiss Stone Pine (Pinus cembra — 14m)',
        'Krummholz Dwarf Pine (Pinus mugo — 2.2m)',
        'Weeping Birch (Betula pendula — 15m)',
        'Weeping Willow (Salix babylonica — 14m)',
        'Lombardy Poplar / Cypress (22m)',
        'Feather Palm (Arecaceae — 12m)',
        'Alpine Shrub (Rhododendron / Box — 1.4m)',
        'Woodland Fern (0.95m)',
        'Meadow Grass Tuft (Carex — 0.55m)',
        'Alpine Cushion Plant (Silene acaulis — 0.18m)',
        'Climbing Ivy (Hedera — 5m)',
    ]

    for sp in species_list:
        obj_p, ng_p, out_p = make_gn_object(f"Sp_{sp[:10]}")
        n_plant = ng_p.nodes.new("GeometryNodeTerraFloraPlant")
        set_input(n_plant, "Species", sp)
        # Height = 0.0 -> Auto true 1:1 botanical species height!
        set_input(n_plant, "Height", 0.0)
        set_input(n_plant, "LOD Factor", 0.25)
        ng_p.links.new(n_plant.outputs["Geometry"], out_p.inputs["Geometry"])
        vp, fp, ip = count_evaluated_geometry(obj_p)
        bbox = get_mesh_bbox_size(obj_p)
        print(f"  {sp:46s} | H={bbox.z:5.2f}m | {vp:6d} verts | {ip:5d} organs")
        assert vp > 40 and bbox.z > 0.05, f"Species {sp} produced invalid geometry!"

    # Test Global Shared Value Node -> Scale Factor Exact Similarity (1.0 vs 0.05)
    clear_scene()
    obj_s, ng_s, out_s = make_gn_object("ScaleInvarianceTest")
    val_sf = ng_s.nodes.new("ShaderNodeValue")
    val_sf.outputs[0].default_value = 1.0

    n_mtn = ng_s.nodes.new("GeometryNodeTerraMountain")
    set_input(n_mtn, "Resolution X", 64)
    set_input(n_mtn, "Resolution Y", 64)
    n_eco = ng_s.nodes.new("GeometryNodeTerraEcology")
    set_input(n_eco, "Base Temperature", 11.0)
    set_input(n_eco, "Rock Type", 'Granite & Gneiss (Acidic)')

    ng_s.links.new(val_sf.outputs[0], n_mtn.inputs["Scale Factor"])
    ng_s.links.new(val_sf.outputs[0], n_eco.inputs["Scale Factor"])
    ng_s.links.new(n_mtn.outputs["Geometry"], n_eco.inputs["Geometry"])
    ng_s.links.new(n_eco.outputs["Geometry"], out_s.inputs["Geometry"])

    bb_1 = get_mesh_bbox_size(obj_s)
    m1 = eval_object_depsgraph(obj_s).data
    twi_1 = [d.value for d in m1.attributes["terra_twi"].data]
    temp_1 = [d.value for d in m1.attributes["terra_temp"].data]

    val_sf.outputs[0].default_value = 0.05
    bb_05 = get_mesh_bbox_size(obj_s)
    m05 = eval_object_depsgraph(obj_s).data
    twi_05 = [d.value for d in m05.attributes["terra_twi"].data]
    temp_05 = [d.value for d in m05.attributes["terra_temp"].data]

    ratio_x = bb_05.x / bb_1.x
    ratio_z = bb_05.z / bb_1.z
    max_twi_diff = max(abs(a - b) for a, b in zip(twi_1, twi_05))
    max_temp_diff = max(abs(a - b) for a, b in zip(temp_1, temp_05))
    print(f"  1:1 Terrain Size = ({bb_1.x:.1f}m, {bb_1.y:.1f}m, H={bb_1.z:.1f}m)")
    print(f"  Scale Factor=0.05 Terrain Size = ({bb_05.x:.2f}m, {bb_05.y:.2f}m, H={bb_05.z:.2f}m)")
    print(f"  Ratio check: X={ratio_x:.5f}, Z={ratio_z:.5f}; Ecology invariance: dTWI={max_twi_diff:.2e}, dTemp={max_temp_diff:.2e}")
    assert abs(bb_1.x - 500.0) < 0.1, f"Expected 500m default 1:1 terrain, got {bb_1.x}"
    assert abs(ratio_x - 0.05) < 1e-4 and abs(ratio_z - 0.05) < 1e-4
    assert max_twi_diff < 1e-2 and max_temp_diff < 1e-2, "Ecology fields were not Scale Factor invariant!"

    # Plant Scale Factor invariance check
    obj_pt, ng_pt, out_pt = make_gn_object("PlantScaleTest")
    val_p = ng_pt.nodes.new("ShaderNodeValue")
    val_p.outputs[0].default_value = 1.0
    n_p = ng_pt.nodes.new("GeometryNodeTerraFloraPlant")
    set_input(n_p, "Species", 'European Beech (Fagus sylvatica — 24m)')
    set_input(n_p, "LOD Factor", 0.3)
    ng_pt.links.new(val_p.outputs[0], n_p.inputs["Scale Factor"])
    ng_pt.links.new(n_p.outputs["Wood Mesh"], out_pt.inputs["Geometry"])
    h1 = get_mesh_bbox_size(obj_pt).z
    val_p.outputs[0].default_value = 0.05
    h05 = get_mesh_bbox_size(obj_pt).z
    print(f"  Beech Height: SF=1.0 -> {h1:.2f}m, SF=0.05 -> {h05:.3f}m (ratio={h05/h1:.5f})")
    assert abs((h05 / h1) - 0.05) < 1e-4, "Plant Scale Factor scaling inaccurate!"

    # Hierarchical Wind Solver at 1:1 scale
    obj_w, ng_w, out_w = make_gn_object("WindTest1to1")
    n_pw = ng_w.nodes.new("GeometryNodeTerraFloraPlant")
    set_input(n_pw, "Species", 'Alpine Spruce (Picea abies — 26m)')
    set_input(n_pw, "LOD Factor", 0.35)
    n_wind = ng_w.nodes.new("GeometryNodeTerraFloraWind")
    set_input(n_wind, "Wind Speed", 6.0)
    set_input(n_wind, "Time", 0.0)
    ng_w.links.new(n_pw.outputs["Wood Mesh"], n_wind.inputs["Geometry"])
    ng_w.links.new(n_wind.outputs["Geometry"], out_w.inputs["Geometry"])
    pos_t0 = [v.co.copy() for v in eval_object_depsgraph(obj_w).data.vertices]
    set_input(n_wind, "Time", 2.35)
    pos_t1 = [v.co.copy() for v in eval_object_depsgraph(obj_w).data.vertices]
    base_d = [(a - b).length for a, b in zip(pos_t0, pos_t1) if a.z < 1.0]
    top_d = [(a - b).length for a, b in zip(pos_t0, pos_t1) if a.z > 16.0]
    mb = sum(base_d) / max(1, len(base_d))
    mt = sum(top_d) / max(1, len(top_d))
    print(f"  1:1 Wind (26m Spruce): base={mb:.4f}m, crown={mt:.4f}m")
    assert mt > mb * 5.0 and mt > 0.1
    print("  [OK] All 18 species, 1:1 Scale Factor invariance, and Wind passed!")


def test_4_ecology_map_and_beer_lambert_1to1():
    print("\n=== TEST 4: 1:1 Scale Ecology Map (500m Mountain) & Multi-Strata Beer-Lambert Scatter ===")
    clear_scene()
    obj, ng, out_node = make_gn_object("EcoMountain1to1")

    n_mtn = ng.nodes.new("GeometryNodeTerraMountain")
    set_input(n_mtn, "Resolution X", 96)
    set_input(n_mtn, "Resolution Y", 96)
    # Default 500m x 500m x 140m 1:1 scale!

    n_ero = ng.nodes.new("GeometryNodeTerraErosion")
    set_input(n_ero, "Iterations", 24)

    n_eco = ng.nodes.new("GeometryNodeTerraEcology")
    set_input(n_eco, "Base Temperature", 12.0)
    set_input(n_eco, "Elevation Span (m)", 1800.0)
    set_input(n_eco, "Annual Precipitation", 1200.0)
    set_input(n_eco, "Rock Type", 'Limestone & Dolomite (Alkaline)')

    n_cube = ng.nodes.new("GeometryNodeMeshIcoSphere")
    set_input(n_cube, "Radius", 2.5)

    n_sc_canopy = ng.nodes.new("GeometryNodeTerraEcoScatter")
    set_input(n_sc_canopy, "Density", 350.0)
    set_input(n_sc_canopy, "Min Spacing", 12.0)
    set_input(n_sc_canopy, "Optimal Temp (°C)", 9.0)
    set_input(n_sc_canopy, "Temp Tolerance", 6.0)
    set_input(n_sc_canopy, "Optimal pH", 7.5)
    set_input(n_sc_canopy, "pH Tolerance", 2.5)
    set_input(n_sc_canopy, "Own Crown Radius", 18.0)
    set_input(n_sc_canopy, "Join with Terrain", False)

    n_sc_fern = ng.nodes.new("GeometryNodeTerraEcoScatter")
    set_input(n_sc_fern, "Density", 450.0)
    set_input(n_sc_fern, "Min Spacing", 4.0)
    set_input(n_sc_fern, "Optimal Temp (°C)", 9.0)
    set_input(n_sc_fern, "Temp Tolerance", 8.0)
    set_input(n_sc_fern, "Optimal pH", 7.5)
    set_input(n_sc_fern, "pH Tolerance", 3.5)
    set_input(n_sc_fern, "Respect Treeline", False)
    set_input(n_sc_fern, "Min Light (LCP)", 0.01)
    set_input(n_sc_fern, "Max Light", 0.55)
    set_input(n_sc_fern, "Canopy Extinction k", 0.78)
    set_input(n_sc_fern, "Overstory LAI", 4.0)
    set_input(n_sc_fern, "Join with Terrain", True)

    ng.links.new(n_mtn.outputs["Geometry"], n_ero.inputs["Geometry"])
    ng.links.new(n_ero.outputs["Geometry"], n_eco.inputs["Geometry"])
    ng.links.new(n_eco.outputs["Geometry"], n_sc_canopy.inputs["Terrain"])
    ng.links.new(n_cube.outputs["Mesh"], n_sc_canopy.inputs["Plant Geometry"])
    ng.links.new(n_eco.outputs["Geometry"], n_sc_fern.inputs["Terrain"])
    ng.links.new(n_cube.outputs["Mesh"], n_sc_fern.inputs["Plant Geometry"])
    ng.links.new(n_sc_canopy.outputs["Canopy Points"], n_sc_fern.inputs["Overstory Canopy"])
    ng.links.new(n_sc_fern.outputs["Geometry"], out_node.inputs["Geometry"])

    _, _, fern_insts = count_evaluated_geometry(obj)
    eval_m = eval_object_depsgraph(obj).data
    lights = [d.value for d in eval_m.attributes["terra_eco_light"].data]
    twis = [d.value for d in eval_m.attributes["terra_twi"].data]
    phs = [d.value for d in eval_m.attributes["terra_soil_ph"].data]
    print(f"  1:1 500m Erosion+Ecology: TWI=[{min(twis):.2f}, {max(twis):.2f}], Limestone pH={sum(phs)/len(phs):.2f}")
    print(f"  1:1 Beer-Lambert Light=[{min(lights):.3f}, {max(lights):.3f}], Understory ferns={fern_insts}")
    assert min(lights) < 0.35 and max(lights) > 0.95 and fern_insts > 25
    print("  [OK] 1:1 Scale Ecology Map & Beer-Lambert Scatter passed!")


def make_material(name, base_color, roughness=0.65, crevice_attr=None, dark_color=None, sss=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = roughness
    if sss > 0.0 and "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = sss
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if crevice_attr and dark_color:
        attr = nt.nodes.new("ShaderNodeAttribute")
        attr.attribute_name = crevice_attr
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = 'RGBA'
        mix.inputs["A"].default_value = (*base_color, 1.0)
        mix.inputs["B"].default_value = (*dark_color, 1.0)
        nt.links.new(attr.outputs["Fac"], mix.inputs["Factor"])
        nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    return mat


def setup_render_engine(scene, width=1280, height=720, samples=28):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.image_settings.file_format = 'PNG'

    world = bpy.data.worlds.new("SkyWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = 'MULTIPLE_SCATTERING'
    sky.sun_elevation = math.radians(24.0)
    sky.sun_rotation = math.radians(125.0)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.14
    wout = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], wout.inputs["Surface"])


def add_camera(loc, target, lens=42.0, clip_end=3000.0):
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = lens
    cam_data.clip_end = clip_end
    cam = bpy.data.objects.new("Cam", cam_data)
    bpy.context.collection.objects.link(cam)
    cam.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = cam
    return cam


def render_5_new_species_1to1_gallery():
    print("\n=== RENDER 1: True 1:1 Botanical Species Gallery (New Scientific Species) ===")
    clear_scene()
    setup_render_engine(bpy.context.scene, width=1440, height=720, samples=28)

    mat_bark_dark = make_material("BarkDark", (0.14, 0.10, 0.07), 0.88, "flora_bark_crevice", (0.035, 0.025, 0.018))
    mat_bark_beech = make_material("BarkBeech", (0.28, 0.27, 0.25), 0.72)
    mat_leaf_beech = make_material("LeafBeech", (0.07, 0.20, 0.038), 0.45, sss=0.22)
    mat_leaf_maple = make_material("LeafMaple", (0.26, 0.11, 0.025), 0.48, sss=0.20)  # Autumn maple!
    mat_leaf_larch = make_material("LeafLarch", (0.34, 0.23, 0.03), 0.50, sss=0.15)   # Golden alpine larch!
    mat_leaf_fir = make_material("LeafFir", (0.025, 0.095, 0.042), 0.52, sss=0.10)
    mat_leaf_willow = make_material("LeafWillow", (0.11, 0.24, 0.055), 0.48, sss=0.25)
    mat_leaf_poplar = make_material("LeafPoplar", (0.08, 0.22, 0.042), 0.48, sss=0.18)
    mat_leaf_palm = make_material("LeafPalm", (0.07, 0.19, 0.035), 0.42, sss=0.15)
    mat_ground = make_material("Ground", (0.13, 0.11, 0.08), 0.92)

    bpy.ops.mesh.primitive_plane_add(size=600.0, location=(0, 0, 0))
    bpy.context.active_object.data.materials.append(mat_ground)

    lineup = [
        ("SilverFir", 'Silver Fir (Abies alba — 28m)', (-34.0, 4.0, 0.0), mat_bark_dark, mat_leaf_fir, 11),
        ("Beech", 'European Beech (Fagus sylvatica — 24m)', (-20.0, 0.0, 0.0), mat_bark_beech, mat_leaf_beech, 22),
        ("Maple", 'Sycamore Maple (Acer — 19m)', (-6.5, -1.5, 0.0), mat_bark_dark, mat_leaf_maple, 33),
        ("Larch", 'European Larch (Larix decidua — 22m)', (6.5, 1.5, 0.0), mat_bark_dark, mat_leaf_larch, 44),
        ("Willow", 'Weeping Willow (Salix babylonica — 14m)', (18.5, -2.5, 0.0), mat_bark_dark, mat_leaf_willow, 55),
        ("Poplar", 'Lombardy Poplar / Cypress (22m)', (28.5, 1.5, 0.0), mat_bark_dark, mat_leaf_poplar, 66),
        ("Palm", 'Feather Palm (Arecaceae — 12m)', (37.5, -2.0, 0.0), mat_bark_dark, mat_leaf_palm, 77),
        ("Krummholz", 'Krummholz Dwarf Pine (Pinus mugo — 2.2m)', (0.5, -13.0, 0.0), mat_bark_dark, mat_leaf_fir, 88),
    ]

    for name, sp, loc, mw, mf, seed in lineup:
        obj, ng, out_node = make_gn_object(name)
        obj.location = Vector(loc)
        n_p = ng.nodes.new("GeometryNodeTerraFloraPlant")
        set_input(n_p, "Species", sp)
        set_input(n_p, "Height", 0.0)  # True 1:1 auto real-world height!
        set_input(n_p, "LOD Factor", 0.12)
        set_input(n_p, "Seed", seed)
        sw = ng.nodes.new("GeometryNodeSetMaterial")
        sw.inputs["Material"].default_value = mw
        sf = ng.nodes.new("GeometryNodeSetMaterial")
        sf.inputs["Material"].default_value = mf
        jn = ng.nodes.new("GeometryNodeJoinGeometry")
        ng.links.new(n_p.outputs["Wood Mesh"], sw.inputs["Geometry"])
        ng.links.new(n_p.outputs["Foliage"], sf.inputs["Geometry"])
        ng.links.new(sw.outputs["Geometry"], jn.inputs["Geometry"])
        ng.links.new(sf.outputs["Geometry"], jn.inputs["Geometry"])
        ng.links.new(jn.outputs["Geometry"], out_node.inputs["Geometry"])

    add_camera((2.0, -92.0, 14.0), (2.0, 0.0, 12.0), lens=36.0, clip_end=2000.0)
    out_path = os.path.join(REPO_ROOT, "flora_species_gallery_render.png")
    bpy.context.scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    print(f"  [SAVED] {out_path}")


def render_6_true_1to1_alpine_ecosystem():
    print("\n=== RENDER 2: True 1:1 (500m x 500m x 145m) Eroded Alpine Massif + Multi-Species Forest ===")
    clear_scene()
    setup_render_engine(bpy.context.scene, width=1280, height=720, samples=28)

    mat_terrain = bpy.data.materials.new("TerrainMat")
    mat_terrain.use_nodes = True
    nt = mat_terrain.node_tree
    nt.nodes.clear()
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.88
    ta = nt.nodes.new("ShaderNodeTerraAttributes")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(ta.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    mat_bark = make_material("EcoBark", (0.14, 0.095, 0.065), 0.88)
    mat_beech = make_material("EcoBeech", (0.09, 0.21, 0.042), 0.48, sss=0.2)
    mat_spruce = make_material("EcoSpruce", (0.03, 0.105, 0.042), 0.55, sss=0.1)
    mat_larch = make_material("EcoLarch", (0.34, 0.22, 0.035), 0.52, sss=0.12)
    mat_krumm = make_material("EcoKrumm", (0.04, 0.13, 0.04), 0.55)

    obj, ng, out_node = make_gn_object("EcoAlpine1to1")

    # ONE shared Value node driving Scale Factor across EVERY node!
    val_sf = ng.nodes.new("ShaderNodeValue")
    val_sf.label = "Global Scale Factor"
    val_sf.outputs[0].default_value = 1.0

    # Default 500m x 500m x 140m 1:1 mountain!
    n_mtn = ng.nodes.new("GeometryNodeTerraMountain")
    set_input(n_mtn, "Resolution X", 192)
    set_input(n_mtn, "Resolution Y", 192)
    set_input(n_mtn, "Height", 145.0)
    set_input(n_mtn, "Seed", 17)
    ng.links.new(val_sf.outputs[0], n_mtn.inputs["Scale Factor"])

    n_ero = ng.nodes.new("GeometryNodeTerraErosion")
    set_input(n_ero, "Iterations", 32)

    n_snow = ng.nodes.new("GeometryNodeTerraSnow")
    if "Altitude Start" in n_snow.inputs:
        set_input(n_snow, "Altitude Start", 0.72)

    n_bio = ng.nodes.new("GeometryNodeTerraBiomeMap")

    n_eco = ng.nodes.new("GeometryNodeTerraEcology")
    set_input(n_eco, "Base Temperature", 12.5)
    set_input(n_eco, "Elevation Span (m)", 1800.0)
    set_input(n_eco, "Annual Precipitation", 1350.0)
    set_input(n_eco, "Adret Temp Shift", 2.8)
    set_input(n_eco, "Rock Type", 'Granite & Gneiss (Acidic)')
    ng.links.new(val_sf.outputs[0], n_eco.inputs["Scale Factor"])

    n_set_tmat = ng.nodes.new("GeometryNodeSetMaterial")
    n_set_tmat.inputs["Material"].default_value = mat_terrain

    ng.links.new(n_mtn.outputs["Geometry"], n_ero.inputs["Geometry"])
    ng.links.new(n_ero.outputs["Geometry"], n_snow.inputs["Geometry"])
    ng.links.new(n_snow.outputs["Geometry"], n_bio.inputs["Geometry"])
    ng.links.new(n_bio.outputs["Geometry"], n_eco.inputs["Geometry"])
    ng.links.new(n_eco.outputs["Geometry"], n_set_tmat.inputs["Geometry"])

    def build_plant_sub(species, lod, leaf_mat, seed):
        np_node = ng.nodes.new("GeometryNodeTerraFloraPlant")
        set_input(np_node, "Species", species)
        set_input(np_node, "Height", 0.0)  # True 1:1 auto height!
        set_input(np_node, "LOD Factor", lod)
        set_input(np_node, "Seed", seed)
        ng.links.new(val_sf.outputs[0], np_node.inputs["Scale Factor"])
        mw = ng.nodes.new("GeometryNodeSetMaterial")
        mw.inputs["Material"].default_value = mat_bark
        mf = ng.nodes.new("GeometryNodeSetMaterial")
        mf.inputs["Material"].default_value = leaf_mat
        jn = ng.nodes.new("GeometryNodeJoinGeometry")
        ng.links.new(np_node.outputs["Wood Mesh"], mw.inputs["Geometry"])
        ng.links.new(np_node.outputs["Foliage"], mf.inputs["Geometry"])
        ng.links.new(mw.outputs["Geometry"], jn.inputs["Geometry"])
        ng.links.new(mf.outputs["Geometry"], jn.inputs["Geometry"])
        return jn

    # 1. Montane Beech (24m 1:1) in warm lower valleys
    beech_g = build_plant_sub('European Beech (Fagus sylvatica — 24m)', 0.45, mat_beech, 42)
    sc_beech = ng.nodes.new("GeometryNodeTerraEcoScatter")
    set_input(sc_beech, "Density", 220.0)
    set_input(sc_beech, "Min Spacing", 14.0)
    set_input(sc_beech, "Optimal Temp (°C)", 11.5)
    set_input(sc_beech, "Temp Tolerance", 3.0)
    set_input(sc_beech, "Min TWI (Moisture)", 6.0)
    set_input(sc_beech, "Optimal pH", 5.2)
    set_input(sc_beech, "pH Tolerance", 3.5)
    set_input(sc_beech, "Join with Terrain", False)
    ng.links.new(val_sf.outputs[0], sc_beech.inputs["Scale Factor"])

    # 2. Subalpine Spruce (26m 1:1) climbing up to treeline
    spruce_g = build_plant_sub('Alpine Spruce (Picea abies — 26m)', 0.45, mat_spruce, 88)
    sc_spruce = ng.nodes.new("GeometryNodeTerraEcoScatter")
    set_input(sc_spruce, "Density", 420.0)
    set_input(sc_spruce, "Min Spacing", 10.0)
    set_input(sc_spruce, "Optimal Temp (°C)", 7.5)
    set_input(sc_spruce, "Temp Tolerance", 3.0)
    set_input(sc_spruce, "Optimal pH", 5.0)
    set_input(sc_spruce, "pH Tolerance", 3.5)
    set_input(sc_spruce, "Respect Treeline", True)
    set_input(sc_spruce, "Stress Stunting", 0.55)
    set_input(sc_spruce, "Join with Terrain", False)
    ng.links.new(val_sf.outputs[0], sc_spruce.inputs["Scale Factor"])

    # 3. Golden Subalpine Larch (22m 1:1) on sunlit Adret slopes!
    larch_g = build_plant_sub('European Larch (Larix decidua — 22m)', 0.45, mat_larch, 108)
    sc_larch = ng.nodes.new("GeometryNodeTerraEcoScatter")
    set_input(sc_larch, "Density", 180.0)
    set_input(sc_larch, "Min Spacing", 11.0)
    set_input(sc_larch, "Optimal Temp (°C)", 7.0)
    set_input(sc_larch, "Temp Tolerance", 2.8)
    set_input(sc_larch, "Exposure Bias", 0.75)  # Heliophile Adret!
    set_input(sc_larch, "Optimal pH", 5.0)
    set_input(sc_larch, "pH Tolerance", 3.5)
    set_input(sc_larch, "Respect Treeline", True)
    set_input(sc_larch, "Join with Terrain", False)
    ng.links.new(val_sf.outputs[0], sc_larch.inputs["Scale Factor"])

    # 4. Treeline Krummholz Dwarf Pine (2.2m 1:1) right at the 5-7 deg C alpine transition!
    krumm_g = build_plant_sub('Krummholz Dwarf Pine (Pinus mugo — 2.2m)', 0.35, mat_krumm, 144)
    sc_krumm = ng.nodes.new("GeometryNodeTerraEcoScatter")
    set_input(sc_krumm, "Density", 260.0)
    set_input(sc_krumm, "Min Spacing", 6.0)
    set_input(sc_krumm, "Optimal Temp (°C)", 5.5)
    set_input(sc_krumm, "Temp Tolerance", 1.8)
    set_input(sc_krumm, "Optimal pH", 5.0)
    set_input(sc_krumm, "pH Tolerance", 3.5)
    set_input(sc_krumm, "Respect Treeline", False)
    set_input(sc_krumm, "Join with Terrain", False)
    ng.links.new(val_sf.outputs[0], sc_krumm.inputs["Scale Factor"])

    for sc_node, plant_g in ((sc_beech, beech_g), (sc_spruce, spruce_g), (sc_larch, larch_g), (sc_krumm, krumm_g)):
        ng.links.new(n_set_tmat.outputs["Geometry"], sc_node.inputs["Terrain"])
        ng.links.new(plant_g.outputs["Geometry"], sc_node.inputs["Plant Geometry"])

    n_final = ng.nodes.new("GeometryNodeJoinGeometry")
    ng.links.new(n_set_tmat.outputs["Geometry"], n_final.inputs["Geometry"])
    ng.links.new(sc_beech.outputs["Instances"], n_final.inputs["Geometry"])
    ng.links.new(sc_spruce.outputs["Instances"], n_final.inputs["Geometry"])
    ng.links.new(sc_larch.outputs["Instances"], n_final.inputs["Geometry"])
    ng.links.new(sc_krumm.outputs["Instances"], n_final.inputs["Geometry"])
    ng.links.new(n_final.outputs["Geometry"], out_node.inputs["Geometry"])

    add_camera((-370.0, -370.0, 225.0), (0.0, 0.0, 48.0), lens=38.0, clip_end=3000.0)
    out_land = os.path.join(REPO_ROOT, "flora_ecology_landscape_render.png")
    bpy.context.scene.render.filepath = out_land
    bpy.ops.render.render(write_still=True)
    print(f"  [SAVED] {out_land}")


if __name__ == "__main__":
    test_1_node_registration_and_scale_factor_sockets()
    test_2_modular_broadleaf_pipeline()
    test_3_all_18_species_and_scale_invariance()
    test_4_ecology_map_and_beer_lambert_1to1()
    render_5_new_species_1to1_gallery()
    render_6_true_1to1_alpine_ecosystem()
    print("\nALL 1:1 SCALE + 18 SPECIES + ECOLOGY VERIFICATION TESTS & RENDERS PASSED!")
