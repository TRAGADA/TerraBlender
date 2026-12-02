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


def test_1_node_registration_and_menus():
    print("\n=== TEST 1: All 11 Native Flora & Ecology Nodes Registered ===")
    expected_nodes = [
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
    ]
    ng = bpy.data.node_groups.new("RegTest", 'GeometryNodeTree')
    for bl_id in expected_nodes:
        n = ng.nodes.new(bl_id)
        assert n is not None, f"Failed to instantiate {bl_id}"
        print(f"  [OK] {bl_id:40s} -> '{n.name}' ({len(n.inputs)} inputs, {len(n.outputs)} outputs)")
    bpy.data.node_groups.remove(ng)

    # Verify UI menus exist
    assert hasattr(bpy.types, "NODE_MT_category_GEO_TERRA_FLORA"), "Missing Terra Flora add menu!"
    assert hasattr(bpy.types, "NODE_MT_category_GEO_TERRA_ECOLOGY"), "Missing Terra Ecology add menu!"
    print("  [OK] Add > Terra > 7. Flora & 8. Ecology menus registered.")


def test_2_modular_broadleaf_pipeline():
    print("\n=== TEST 2: Modular Broadleaf Oak Pipeline (7-Node Composition + Pipe Model) ===")
    clear_scene()
    obj, ng, out_node = make_gn_object("ModularOak")

    n_stem = ng.nodes.new("GeometryNodeTerraFloraStem")
    set_input(n_stem, "Height", 5.2)
    set_input(n_stem, "Base Radius", 0.24)
    set_input(n_stem, "Segments", 14)

    n_b1 = ng.nodes.new("GeometryNodeTerraFloraBranch")
    set_input(n_b1, "Phyllotaxis", 'Spiral (Golden 137.5°)')
    set_input(n_b1, "Crown Shape", 'Hemispherical')
    set_input(n_b1, "Density", 2.0)
    set_input(n_b1, "Max Children", 8)
    set_input(n_b1, "Length Ratio", 0.65)

    n_b2 = ng.nodes.new("GeometryNodeTerraFloraBranch")
    set_input(n_b2, "Phyllotaxis", 'Sympodial (Forking)')
    set_input(n_b2, "Density", 1.5)
    set_input(n_b2, "Max Children", 5)
    set_input(n_b2, "Length Ratio", 0.55)

    n_sc = ng.nodes.new("GeometryNodeTerraFloraSpaceColonizer")
    set_input(n_sc, "Mode", 'Crown Volume')
    set_input(n_sc, "Attractor Count", 450)
    set_input(n_sc, "Crown Center", (0.0, 0.0, 4.4))
    set_input(n_sc, "Crown Radii", (2.6, 2.6, 2.0))
    set_input(n_sc, "Iterations", 24)

    n_phys = ng.nodes.new("GeometryNodeTerraFloraPhysics")
    set_input(n_phys, "Apply Pipe Model", True)
    set_input(n_phys, "Pipe Exponent", 2.2)
    set_input(n_phys, "Tip Radius", 0.005)
    set_input(n_phys, "Root Flare", 0.45)
    set_input(n_phys, "Gravity Sag", 0.16)
    set_input(n_phys, "Prune Light Threshold", 0.05)

    n_mesh = ng.nodes.new("GeometryNodeTerraFloraMesher")
    set_input(n_mesh, "Radial Segments", 14)
    set_input(n_mesh, "Bark Depth", 0.015)
    set_input(n_mesh, "Collar Blend", 0.75)

    n_leaf = ng.nodes.new("GeometryNodeTerraFloraLeaf")
    set_input(n_leaf, "Organ Type", 'Lobed Leaf (Oak)')
    set_input(n_leaf, "Length", 0.16)
    set_input(n_leaf, "Width", 0.10)

    n_fol = ng.nodes.new("GeometryNodeTerraFloraFoliage")
    set_input(n_fol, "Min Order", 2)
    set_input(n_fol, "Density", 18.0)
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
    print(f"  Modular Oak evaluated in {dt:.1f} ms: {verts} wood verts, {faces} wood faces, {insts} leaf instances")
    assert verts > 2000, f"Expected rich close-up wood mesh, got {verts} verts"
    assert faces > 1500, f"Expected rich faces, got {faces}"
    assert insts > 200, f"Expected hundreds of instanced oak leaves, got {insts}"

    eval_mesh = eval_object_depsgraph(obj).data
    for attr_name in ("uv_map", "flora_order", "flora_u", "flora_light", "flora_bark_crevice", "flora_hash"):
        assert attr_name in eval_mesh.attributes, f"Missing wood attribute '{attr_name}'"

    # Verify Pipe Model tapering: base vertices wider radius than twig vertices
    radii = [d.value for d in eval_mesh.attributes["flora_radius"].data]
    orders = [d.value for d in eval_mesh.attributes["flora_order"].data]
    trunk_max_r = max(r for r, o in zip(radii, orders) if o < 0.5)
    twig_min_r = min(r for r, o in zip(radii, orders) if o >= 1.5)
    print(f"  Pipe Model check: trunk max radius = {trunk_max_r:.4f} m, twig min radius = {twig_min_r:.4f} m")
    assert trunk_max_r > twig_min_r * 3.0, "Pipe Model did not properly thicken trunk vs twigs!"
    print("  [OK] Modular Broadleaf Oak pipeline passed!")


def test_3_other_morphologies_and_wind():
    print("\n=== TEST 3: Conifer, Fern, Grass, Climbing Ivy & Hierarchical Wind ===")
    clear_scene()

    # 3A. Climbing Ivy hugging a box wall via BVHTree
    obj, ng, out_node = make_gn_object("ClimbingIvy")
    n_cube = ng.nodes.new("GeometryNodeMeshCube")
    set_input(n_cube, "Size", (2.0, 0.4, 3.0))
    n_xform = ng.nodes.new("GeometryNodeTransform")
    set_input(n_xform, "Translation", (0.0, 0.25, 1.5))

    n_stem = ng.nodes.new("GeometryNodeTerraFloraStem")
    set_input(n_stem, "Mode", 'Multi-Stem Coppice')
    set_input(n_stem, "Count", 3)
    set_input(n_stem, "Height", 0.5)
    set_input(n_stem, "Spread Radius", 0.2)

    n_sc = ng.nodes.new("GeometryNodeTerraFloraSpaceColonizer")
    set_input(n_sc, "Mode", 'Surface Climb (Ivy / Roots)')
    set_input(n_sc, "Attractor Count", 400)
    set_input(n_sc, "Influence Radius", 1.2)
    set_input(n_sc, "Kill Radius", 0.16)
    set_input(n_sc, "Step Length", 0.12)
    set_input(n_sc, "Iterations", 35)
    set_input(n_sc, "Surface Adhesion", 0.95)

    n_mesh = ng.nodes.new("GeometryNodeTerraFloraMesher")
    set_input(n_mesh, "Radial Segments", 6)

    ng.links.new(n_cube.outputs["Mesh"], n_xform.inputs["Geometry"])
    ng.links.new(n_stem.outputs["Skeleton"], n_sc.inputs["Skeleton"])
    ng.links.new(n_xform.outputs["Geometry"], n_sc.inputs["Target Geometry"])
    ng.links.new(n_sc.outputs["Skeleton"], n_mesh.inputs["Skeleton"])
    ng.links.new(n_mesh.outputs["Mesh"], out_node.inputs["Geometry"])

    v, f, _ = count_evaluated_geometry(obj)
    print(f"  Climbing Ivy on wall: {v} verts, {f} faces")
    assert v > 200, "Climbing ivy produced too few vertices!"

    # 3B. Conifer 3D Needle Shoot organ detail check
    obj_sh, ng_sh, out_sh = make_gn_object("SpruceShoot")
    n_leaf = ng_sh.nodes.new("GeometryNodeTerraFloraLeaf")
    set_input(n_leaf, "Organ Type", 'Conifer Needle Shoot')
    set_input(n_leaf, "Needle Count", 42)
    ng_sh.links.new(n_leaf.outputs["Organ Mesh"], out_sh.inputs["Geometry"])
    vs, fs, _ = count_evaluated_geometry(obj_sh)
    print(f"  3D Conifer Needle Shoot organ: {vs} verts, {fs} faces")
    assert vs > 180 and fs > 150, f"Expected detailed 3D needle shoot, got {vs} verts"

    # 3C. All 8 Presets of Terra Flora Plant + Wind Solver
    species_list = [
        'Oak (Broadleaf)',
        'Alpine Spruce',
        'Scots Pine',
        'Weeping Birch',
        'Woodland Fern',
        'Meadow Grass Tuft',
        'Alpine Shrub',
        'Climbing Ivy',
    ]
    for sp in species_list:
        obj_p, ng_p, out_p = make_gn_object(f"Preset_{sp}")
        n_plant = ng_p.nodes.new("GeometryNodeTerraFloraPlant")
        set_input(n_plant, "Species", sp)
        set_input(n_plant, "Height", 1.2 if any(k in sp for k in ('Fern', 'Grass', 'Shrub')) else 6.0)
        set_input(n_plant, "LOD Factor", 0.2)
        ng_p.links.new(n_plant.outputs["Geometry"], out_p.inputs["Geometry"])
        vp, fp, ip = count_evaluated_geometry(obj_p)
        print(f"  Preset {sp:18s}: {vp:6d} wood verts, {fp:6d} faces, {ip:5d} foliage instances")
        assert vp > 50, f"Preset {sp} generated empty mesh!"

    # 3D. Hierarchical Wind Solver animation check
    obj_w, ng_w, out_w = make_gn_object("WindTest")
    n_p = ng_w.nodes.new("GeometryNodeTerraFloraPlant")
    set_input(n_p, "Species", 'Alpine Spruce')
    set_input(n_p, "Height", 7.0)
    set_input(n_p, "LOD Factor", 0.35)
    n_wind = ng_w.nodes.new("GeometryNodeTerraFloraWind")
    set_input(n_wind, "Wind Speed", 6.0)
    set_input(n_wind, "Time", 0.0)
    ng_w.links.new(n_p.outputs["Wood Mesh"], n_wind.inputs["Geometry"])
    ng_w.links.new(n_wind.outputs["Geometry"], out_w.inputs["Geometry"])

    pos_t0 = [v.co.copy() for v in eval_object_depsgraph(obj_w).data.vertices]
    set_input(n_wind, "Time", 2.35)
    pos_t1 = [v.co.copy() for v in eval_object_depsgraph(obj_w).data.vertices]
    base_diffs = [(a - b).length for a, b in zip(pos_t0, pos_t1) if a.z < 0.25]
    top_diffs = [(a - b).length for a, b in zip(pos_t0, pos_t1) if a.z > 4.5]
    mean_base = sum(base_diffs) / max(1, len(base_diffs))
    mean_top = sum(top_diffs) / max(1, len(top_diffs))
    print(f"  Wind displacement: base mean = {mean_base:.4f} m, crown mean = {mean_top:.4f} m")
    assert mean_top > mean_base * 5.0 and mean_top > 0.05 and mean_top < 4.0, "Wind gradient invalid!"
    print("  [OK] All 8 species presets, morphologies, and Hierarchical Wind passed!")


def test_4_ecology_map_and_beer_lambert_scatter():
    print("\n=== TEST 4: Terra Ecology Map & Multi-Strata Beer-Lambert Eco Scatter ===")
    clear_scene()
    obj, ng, out_node = make_gn_object("EcoMountain")

    n_mtn = ng.nodes.new("GeometryNodeTerraMountain")
    set_input(n_mtn, "Resolution X", 96)
    set_input(n_mtn, "Resolution Y", 96)
    set_input(n_mtn, "Size X", 40.0)
    set_input(n_mtn, "Size Y", 40.0)
    set_input(n_mtn, "Height", 10.0)

    n_ero = ng.nodes.new("GeometryNodeTerraErosion")
    set_input(n_ero, "Iterations", 24)

    n_eco = ng.nodes.new("GeometryNodeTerraEcology")
    set_input(n_eco, "Base Temperature", 14.0)
    set_input(n_eco, "Elevation Span (m)", 2200.0)
    set_input(n_eco, "Annual Precipitation", 1200.0)
    set_input(n_eco, "Rock Type", 'Limestone & Dolomite (Alkaline)')

    ng.links.new(n_mtn.outputs["Geometry"], n_ero.inputs["Geometry"])
    ng.links.new(n_ero.outputs["Geometry"], n_eco.inputs["Geometry"])
    ng.links.new(n_eco.outputs["Geometry"], out_node.inputs["Geometry"])

    eval_mesh = eval_object_depsgraph(obj).data
    assert_no_nans_mesh(eval_mesh, "EcoMountain")

    req_attrs = [
        "terra_twi", "terra_temp", "terra_aridity", "terra_insolation",
        "terra_treeline", "terra_csr_c", "terra_csr_s", "terra_csr_r",
        "terra_soil_ph", "terra_fertility", "terra_talus_instability",
    ]
    for a in req_attrs:
        assert a in eval_mesh.attributes, f"Missing ecology attribute '{a}'"

    zs = [v.co.z for v in eval_mesh.vertices]
    temps = [d.value for d in eval_mesh.attributes["terra_temp"].data]
    twis = [d.value for d in eval_mesh.attributes["terra_twi"].data]
    phs = [d.value for d in eval_mesh.attributes["terra_soil_ph"].data]
    cs = [d.value for d in eval_mesh.attributes["terra_csr_c"].data]
    ss = [d.value for d in eval_mesh.attributes["terra_csr_s"].data]
    rs = [d.value for d in eval_mesh.attributes["terra_csr_r"].data]

    z_mid = 0.5 * (min(zs) + max(zs))
    low_t = sum(t for z, t in zip(zs, temps) if z < z_mid) / max(1, sum(1 for z in zs if z < z_mid))
    high_t = sum(t for z, t in zip(zs, temps) if z >= z_mid) / max(1, sum(1 for z in zs if z >= z_mid))
    print(f"  Adiabatic lapse check: low elev mean T = {low_t:.2f} C, high elev mean T = {high_t:.2f} C")
    assert low_t > high_t + 3.0, "Adiabatic lapse rate failed!"

    print(f"  FD8 TWI range: min = {min(twis):.2f}, max = {max(twis):.2f}")
    assert min(twis) < 7.0 and max(twis) > 10.0, "FD8 TWI spread unrealistic!"

    mean_ph_lime = sum(phs) / len(phs)
    print(f"  Limestone mean soil pH = {mean_ph_lime:.2f}")
    assert mean_ph_lime > 7.2, f"Limestone should be alkaline (>7.2), got {mean_ph_lime}"

    max_csr_err = max(abs((c + s + r) - 1.0) for c, s, r in zip(cs, ss, rs))
    assert max_csr_err < 1e-3, f"Grime CSR triangle does not sum to 1.0 (err={max_csr_err})"

    # Switch to Granite and verify acidic pH!
    set_input(n_eco, "Rock Type", 'Granite & Gneiss (Acidic)')
    eval_mesh_g = eval_object_depsgraph(obj).data
    mean_ph_gran = sum(d.value for d in eval_mesh_g.attributes["terra_soil_ph"].data) / len(eval_mesh_g.vertices)
    print(f"  Granite mean soil pH   = {mean_ph_gran:.2f}")
    assert mean_ph_gran < 5.5, f"Granite should be acidic (<5.5), got {mean_ph_gran}"

    # Multi-Strata Beer-Lambert Competition Test:
    # Stratum 1: Overstory Canopy (Spruce) -> Canopy Points
    # Stratum 2A: Shade-loving Sciaphile Fern (Max Light = 0.55)
    # Stratum 2B: Sun-loving Heliophile Pioneer (Min Light = 0.70)
    n_cube = ng.nodes.new("GeometryNodeMeshIcoSphere")
    set_input(n_cube, "Radius", 0.35)

    n_sc_canopy = ng.nodes.new("GeometryNodeTerraEcoScatter")
    set_input(n_sc_canopy, "Density", 260.0)
    set_input(n_sc_canopy, "Min Spacing", 1.8)
    set_input(n_sc_canopy, "Optimal Temp (°C)", 10.0)
    set_input(n_sc_canopy, "Temp Tolerance", 8.0)
    set_input(n_sc_canopy, "Optimal pH", 5.2)
    set_input(n_sc_canopy, "pH Tolerance", 3.5)
    set_input(n_sc_canopy, "Own Crown Radius", 2.8)
    set_input(n_sc_canopy, "Join with Terrain", False)

    n_sc_fern = ng.nodes.new("GeometryNodeTerraEcoScatter")
    set_input(n_sc_fern, "Density", 400.0)
    set_input(n_sc_fern, "Min Spacing", 0.8)
    set_input(n_sc_fern, "Optimal Temp (°C)", 10.0)
    set_input(n_sc_fern, "Temp Tolerance", 9.0)
    set_input(n_sc_fern, "Optimal pH", 5.2)
    set_input(n_sc_fern, "pH Tolerance", 4.0)
    set_input(n_sc_fern, "Respect Treeline", False)
    set_input(n_sc_fern, "Min Light (LCP)", 0.01)
    set_input(n_sc_fern, "Max Light", 0.55)
    set_input(n_sc_fern, "Canopy Extinction k", 0.78)
    set_input(n_sc_fern, "Overstory LAI", 4.0)
    set_input(n_sc_fern, "Join with Terrain", True)

    ng.links.new(n_eco.outputs["Geometry"], n_sc_canopy.inputs["Terrain"])
    ng.links.new(n_cube.outputs["Mesh"], n_sc_canopy.inputs["Plant Geometry"])

    ng.links.new(n_eco.outputs["Geometry"], n_sc_fern.inputs["Terrain"])
    ng.links.new(n_cube.outputs["Mesh"], n_sc_fern.inputs["Plant Geometry"])
    ng.links.new(n_sc_canopy.outputs["Canopy Points"], n_sc_fern.inputs["Overstory Canopy"])
    ng.links.new(n_sc_fern.outputs["Geometry"], out_node.inputs["Geometry"])

    v_f, _, fern_insts = count_evaluated_geometry(obj)
    eval_m2 = eval_object_depsgraph(obj).data
    lights = [d.value for d in eval_m2.attributes["terra_eco_light"].data]
    print(f"  Beer-Lambert Understory Light: min = {min(lights):.3f}, max = {max(lights):.3f}; shade-loving ferns placed = {fern_insts}")
    assert min(lights) < 0.35 and max(lights) > 0.95, "Beer-Lambert light attenuation did not modulate canopy shade!"
    assert fern_insts > 15, f"Expected sciaphile ferns under canopy shade, got {fern_insts}"
    print("  [OK] Terra Ecology Map + Beer-Lambert Multi-Strata Eco Scatter passed!")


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


def setup_render_engine(scene, width=1280, height=720, samples=32):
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


def add_camera(loc, target, lens=45.0):
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = lens
    cam_data.clip_end = 500.0
    cam = bpy.data.objects.new("Cam", cam_data)
    bpy.context.collection.objects.link(cam)
    cam.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = cam
    return cam


def render_5_botanical_closeup_showcase():
    print("\n=== RENDER 1: Botanical Hero Showcase + Macro Close-Up Inspection ===")
    clear_scene()
    setup_render_engine(bpy.context.scene, width=1280, height=720, samples=28)

    mat_bark_oak = make_material("OakBark", (0.16, 0.12, 0.085), 0.88, "flora_bark_crevice", (0.04, 0.03, 0.02))
    mat_bark_spruce = make_material("SpruceBark", (0.18, 0.10, 0.07), 0.85, "flora_bark_crevice", (0.05, 0.025, 0.018))
    mat_leaf_oak = make_material("OakLeaf", (0.08, 0.22, 0.045), 0.45, "flora_leaf_vein", (0.16, 0.30, 0.06), sss=0.25)
    mat_needle = make_material("SpruceNeedle", (0.035, 0.12, 0.04), 0.52, "flora_leaf_edge", (0.06, 0.17, 0.055), sss=0.12)
    mat_fern = make_material("FernGreen", (0.07, 0.25, 0.04), 0.48, sss=0.20)
    mat_grass = make_material("GrassGreen", (0.11, 0.26, 0.045), 0.55, sss=0.18)
    mat_ground = make_material("GroundSoil", (0.12, 0.10, 0.07), 0.92)

    # Studio ground plane
    bpy.ops.mesh.primitive_plane_add(size=40.0, location=(0, 0, 0))
    bpy.context.active_object.data.materials.append(mat_ground)

    def spawn_hero_plant(name, species, loc, height, mat_wood, mat_fol, seed):
        obj, ng, out_node = make_gn_object(name)
        obj.location = Vector(loc)
        n_p = ng.nodes.new("GeometryNodeTerraFloraPlant")
        set_input(n_p, "Species", species)
        set_input(n_p, "Height", height)
        set_input(n_p, "Age", 1.1)
        set_input(n_p, "Foliage Density", 1.25)
        set_input(n_p, "LOD Factor", 0.0)
        set_input(n_p, "Seed", seed)

        n_mw = ng.nodes.new("GeometryNodeSetMaterial")
        n_mw.inputs["Material"].default_value = mat_wood
        n_mf = ng.nodes.new("GeometryNodeSetMaterial")
        n_mf.inputs["Material"].default_value = mat_fol
        n_join = ng.nodes.new("GeometryNodeJoinGeometry")

        ng.links.new(n_p.outputs["Wood Mesh"], n_mw.inputs["Geometry"])
        ng.links.new(n_p.outputs["Foliage"], n_mf.inputs["Geometry"])
        ng.links.new(n_mw.outputs["Geometry"], n_join.inputs["Geometry"])
        ng.links.new(n_mf.outputs["Geometry"], n_join.inputs["Geometry"])
        ng.links.new(n_join.outputs["Geometry"], out_node.inputs["Geometry"])
        return obj

    spawn_hero_plant("HeroOak", 'Oak (Broadleaf)', (-2.4, 0.2, 0.0), 6.2, mat_bark_oak, mat_leaf_oak, 42)
    spawn_hero_plant("HeroSpruce", 'Alpine Spruce', (2.6, 0.8, 0.0), 7.2, mat_bark_spruce, mat_needle, 108)
    spawn_hero_plant("HeroFern", 'Woodland Fern', (-0.3, -2.1, 0.0), 1.1, mat_fern, mat_fern, 77)
    spawn_hero_plant("HeroGrass1", 'Meadow Grass Tuft', (0.9, -2.2, 0.0), 0.75, mat_grass, mat_grass, 99)
    spawn_hero_plant("HeroGrass2", 'Meadow Grass Tuft', (-1.4, -1.8, 0.0), 0.65, mat_grass, mat_grass, 131)

    # Full botanical lineup render (framing Oak, Spruce, Fern & Grass together!)
    add_camera((0.0, -13.0, 2.7), (0.0, 0.0, 2.4), lens=38.0)
    out_lineup = os.path.join(REPO_ROOT, "flora_showcase_render.png")
    bpy.context.scene.render.filepath = out_lineup
    bpy.ops.render.render(write_still=True)
    print(f"  [SAVED] {out_lineup}")

    # Macro close-up render on Oak fluted buttress roots, sculpted 3D bark, branch collars & foreground fern!
    add_camera((-0.3, -3.6, 1.05), (-1.9, -0.3, 0.95), lens=48.0)
    out_closeup = os.path.join(REPO_ROOT, "flora_closeup_render.png")
    bpy.context.scene.render.filepath = out_closeup
    bpy.ops.render.render(write_still=True)
    print(f"  [SAVED] {out_closeup}")


def render_6_scientific_ecology_landscape():
    print("\n=== RENDER 2: Scientific Eroded Mountain + Multi-Strata Ecological Forest ===")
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
    mat_oak_leaf = make_material("EcoOakLeaf", (0.09, 0.21, 0.04), 0.48, sss=0.2)
    mat_spruce_leaf = make_material("EcoSpruceLeaf", (0.03, 0.11, 0.042), 0.55, sss=0.1)
    mat_fern_leaf = make_material("EcoFernLeaf", (0.08, 0.27, 0.045), 0.45, sss=0.2)

    obj, ng, out_node = make_gn_object("EcoAlpineLandscape")

    # 1. Eroded Mountain Terrain + BiomeMap + Ecology Map
    n_mtn = ng.nodes.new("GeometryNodeTerraMountain")
    set_input(n_mtn, "Resolution X", 192)
    set_input(n_mtn, "Resolution Y", 192)
    set_input(n_mtn, "Size X", 32.0)
    set_input(n_mtn, "Size Y", 32.0)
    set_input(n_mtn, "Height", 9.5)
    set_input(n_mtn, "Seed", 17)

    n_ero = ng.nodes.new("GeometryNodeTerraErosion")
    set_input(n_ero, "Iterations", 32)

    n_snow = ng.nodes.new("GeometryNodeTerraSnow")
    if "Altitude Start" in n_snow.inputs:
        set_input(n_snow, "Altitude Start", 0.72)
    elif "Snow Line" in n_snow.inputs:
        set_input(n_snow, "Snow Line", 0.72)

    n_bio = ng.nodes.new("GeometryNodeTerraBiomeMap")
    # Default biome preset works cleanly out of the box

    n_eco = ng.nodes.new("GeometryNodeTerraEcology")
    set_input(n_eco, "Base Temperature", 13.5)
    set_input(n_eco, "Elevation Span (m)", 2100.0)
    set_input(n_eco, "Annual Precipitation", 1350.0)
    set_input(n_eco, "Adret Temp Shift", 2.8)
    set_input(n_eco, "Rock Type", 'Granite & Gneiss (Acidic)')

    n_set_tmat = ng.nodes.new("GeometryNodeSetMaterial")
    n_set_tmat.inputs["Material"].default_value = mat_terrain

    ng.links.new(n_mtn.outputs["Geometry"], n_ero.inputs["Geometry"])
    ng.links.new(n_ero.outputs["Geometry"], n_snow.inputs["Geometry"])
    ng.links.new(n_snow.outputs["Geometry"], n_bio.inputs["Geometry"])
    ng.links.new(n_bio.outputs["Geometry"], n_eco.inputs["Geometry"])
    ng.links.new(n_eco.outputs["Geometry"], n_set_tmat.inputs["Geometry"])

    def build_plant_sub(species, h, lod, leaf_mat, seed):
        np_node = ng.nodes.new("GeometryNodeTerraFloraPlant")
        set_input(np_node, "Species", species)
        set_input(np_node, "Height", h)
        set_input(np_node, "LOD Factor", lod)
        set_input(np_node, "Foliage Density", 1.0)
        set_input(np_node, "Seed", seed)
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

    # 2. Stratum 1A: Montane Oak in warm, moist valley floors (Temp ~12C, TWI > 7)
    oak_geom = build_plant_sub('Oak (Broadleaf)', 1.45, 0.35, mat_oak_leaf, 42)
    sc_oak = ng.nodes.new("GeometryNodeTerraEcoScatter")
    set_input(sc_oak, "Density", 120.0)
    set_input(sc_oak, "Min Spacing", 1.1)
    set_input(sc_oak, "Optimal Temp (°C)", 12.5)
    set_input(sc_oak, "Temp Tolerance", 3.2)
    set_input(sc_oak, "Min TWI (Moisture)", 6.2)
    set_input(sc_oak, "Optimal pH", 5.2)
    set_input(sc_oak, "pH Tolerance", 3.5)
    set_input(sc_oak, "Own Crown Radius", 1.3)
    set_input(sc_oak, "Join with Terrain", False)

    # 3. Stratum 1B: Subalpine Spruce up to Korner-Paulsen treeline (Temp ~7.5C, Krummholz stunting!)
    spruce_geom = build_plant_sub('Alpine Spruce', 1.75, 0.35, mat_spruce_leaf, 88)
    sc_spruce = ng.nodes.new("GeometryNodeTerraEcoScatter")
    set_input(sc_spruce, "Density", 360.0)
    set_input(sc_spruce, "Min Spacing", 0.72)
    set_input(sc_spruce, "Optimal Temp (°C)", 7.8)
    set_input(sc_spruce, "Temp Tolerance", 3.4)
    set_input(sc_spruce, "Min TWI (Moisture)", 4.0)
    set_input(sc_spruce, "Optimal pH", 5.0)
    set_input(sc_spruce, "pH Tolerance", 3.5)
    set_input(sc_spruce, "Respect Treeline", True)
    set_input(sc_spruce, "Stress Stunting", 0.65)
    set_input(sc_spruce, "Own Crown Radius", 1.0)
    set_input(sc_spruce, "Join with Terrain", False)

    # 4. Stratum 2: Shade-loving Understory Ferns driven by Beer-Lambert Canopy Points!
    fern_geom = build_plant_sub('Woodland Fern', 0.42, 0.25, mat_fern_leaf, 123)
    jn_canopy = ng.nodes.new("GeometryNodeJoinGeometry")
    sc_fern = ng.nodes.new("GeometryNodeTerraEcoScatter")
    set_input(sc_fern, "Density", 380.0)
    set_input(sc_fern, "Min Spacing", 0.38)
    set_input(sc_fern, "Optimal Temp (°C)", 10.5)
    set_input(sc_fern, "Temp Tolerance", 5.0)
    set_input(sc_fern, "Min TWI (Moisture)", 5.5)
    set_input(sc_fern, "Optimal pH", 5.0)
    set_input(sc_fern, "pH Tolerance", 3.5)
    set_input(sc_fern, "Respect Treeline", False)
    set_input(sc_fern, "Min Light (LCP)", 0.01)
    set_input(sc_fern, "Max Light", 0.65)
    set_input(sc_fern, "Join with Terrain", False)

    ng.links.new(n_set_tmat.outputs["Geometry"], sc_oak.inputs["Terrain"])
    ng.links.new(oak_geom.outputs["Geometry"], sc_oak.inputs["Plant Geometry"])

    ng.links.new(n_set_tmat.outputs["Geometry"], sc_spruce.inputs["Terrain"])
    ng.links.new(spruce_geom.outputs["Geometry"], sc_spruce.inputs["Plant Geometry"])

    ng.links.new(sc_oak.outputs["Canopy Points"], jn_canopy.inputs["Geometry"])
    ng.links.new(sc_spruce.outputs["Canopy Points"], jn_canopy.inputs["Geometry"])

    ng.links.new(n_set_tmat.outputs["Geometry"], sc_fern.inputs["Terrain"])
    ng.links.new(fern_geom.outputs["Geometry"], sc_fern.inputs["Plant Geometry"])
    ng.links.new(jn_canopy.outputs["Geometry"], sc_fern.inputs["Overstory Canopy"])

    n_final = ng.nodes.new("GeometryNodeJoinGeometry")
    ng.links.new(n_set_tmat.outputs["Geometry"], n_final.inputs["Geometry"])
    ng.links.new(sc_oak.outputs["Instances"], n_final.inputs["Geometry"])
    ng.links.new(sc_spruce.outputs["Instances"], n_final.inputs["Geometry"])
    ng.links.new(sc_fern.outputs["Instances"], n_final.inputs["Geometry"])
    ng.links.new(n_final.outputs["Geometry"], out_node.inputs["Geometry"])

    add_camera((-24.0, -24.0, 14.5), (0.0, 0.0, 3.2), lens=38.0)
    out_land = os.path.join(REPO_ROOT, "flora_ecology_landscape_render.png")
    bpy.context.scene.render.filepath = out_land
    bpy.ops.render.render(write_still=True)
    print(f"  [SAVED] {out_land}")


if __name__ == "__main__":
    test_1_node_registration_and_menus()
    test_2_modular_broadleaf_pipeline()
    test_3_other_morphologies_and_wind()
    test_4_ecology_map_and_beer_lambert_scatter()
    render_5_botanical_closeup_showcase()
    render_6_scientific_ecology_landscape()
    print("\nALL TERRA FLORA & ECOLOGY VERIFICATION TESTS + RENDERS PASSED!")
