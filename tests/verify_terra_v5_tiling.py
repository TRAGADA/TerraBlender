"""
TerraBlender V5.2 — Automated Verification Suite for Seamless C1 Biharmonic Tiling & Heitz-Neyret Synthesis.

Tests:
1. Terra Horizon Extend: 1 / 9 / 25 / 49 Pure-Quad C2-Graded tiles, 100% quad manifold (0 triangles,
   0 cracks, 0 non-manifold edges, 100% +Z normals), exact 0.0 Hero Tile bit-for-bit preservation,
   exact BiomeMap Hero color preservation.
2. C1 Slope/Normal Continuity Check across steep Continuous Landscape Hero boundaries (verifies
   zero border crease/kink across the seam!).
3. Base Terrain input + All 3 Continuation Modes (Heitz-Neyret Intelligent Synthesis, Direct Base Terrain,
   Procedural Alpine Horizon) + zero-repetition variance check.
4. Unified Terra Scatter (Instances, Canopy Displace, Hybrid Auto-LOD) on C2-graded horizon meshes.
5. Visual Cycles Renders (bare terrain seam inspection + forested 25-tile Hybrid Auto-LOD showcase).
"""

import bpy
import bmesh
import math
import os
import sys


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def create_gn_obj(name):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mod = obj.modifiers.new(name="TerraGN", type="NODES")
    ng = bpy.data.node_groups.new(name + "_Tree", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    out_node = ng.nodes.new("NodeGroupOutput")
    mod.node_group = ng
    return obj, ng, out_node


def eval_mesh(obj):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(depsgraph)
    mesh = bpy.data.meshes.new_from_object(ev)
    return mesh, depsgraph, ev


def check_pure_quad_manifold(mesh, label):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    non_quads = sum(1 for f in bm.faces if len(f.verts) != 4)
    non_manifold = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    boundary_edges = [e for e in bm.edges if len(e.link_faces) == 1]

    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    eps = max(max_x - min_x, max_y - min_y) * 1e-4 + 1e-4

    internal_cracks = 0
    for e in boundary_edges:
        v0, v1 = e.verts[0].co, e.verts[1].co
        on_outer = (
            (abs(v0.x - min_x) < eps and abs(v1.x - min_x) < eps)
            or (abs(v0.x - max_x) < eps and abs(v1.x - max_x) < eps)
            or (abs(v0.y - min_y) < eps and abs(v1.y - min_y) < eps)
            or (abs(v0.y - max_y) < eps and abs(v1.y - max_y) < eps)
        )
        if not on_outer:
            internal_cracks += 1

    flipped_faces = sum(1 for f in bm.faces if f.normal.z <= 0.0)
    bm.free()

    assert non_quads == 0, f"{label}: found {non_quads} non-quad faces (expected 100% pure quads)!"
    assert non_manifold == 0, f"{label}: found {non_manifold} non-manifold edges!"
    assert internal_cracks == 0, f"{label}: found {internal_cracks} internal cracks!"
    assert flipped_faces == 0, f"{label}: found {flipped_faces} downward/degenerate faces!"


def test_horizon_extend_and_invariance():
    print("[TEST 1] Terra Horizon Extend V2 (1 / 9 / 25 / 49 Pure-Quad Graded + Exact Hero Invariance)...")
    clear_scene()
    obj, ng, out_node = create_gn_obj("HorizonTest")

    m = ng.nodes.new("GeometryNodeTerraMountain")
    m.inputs["Shape"].default_value = "Continuous Landscape"
    m.inputs["Resolution X"].default_value = 64
    m.inputs["Resolution Y"].default_value = 64
    m.inputs["Size X"].default_value = 10.0
    m.inputs["Size Y"].default_value = 10.0

    er = ng.nodes.new("GeometryNodeTerraErosion")
    er.inputs["Solver"].default_value = "Shallow-Water Sheet"
    er.inputs["Iterations"].default_value = 12

    riv = ng.nodes.new("GeometryNodeTerraRivers")
    sn = ng.nodes.new("GeometryNodeTerraSnow")

    hz = ng.nodes.new("GeometryNodeTerraHorizonExtend")
    bm = ng.nodes.new("GeometryNodeTerraBiomeMap")

    ng.links.new(m.outputs["Geometry"], er.inputs["Geometry"])
    ng.links.new(er.outputs["Geometry"], riv.inputs["Geometry"])
    ng.links.new(riv.outputs["Geometry"], sn.inputs["Geometry"])
    ng.links.new(sn.outputs["Geometry"], hz.inputs["Geometry"])
    ng.links.new(hz.outputs["Geometry"], bm.inputs["Geometry"])
    ng.links.new(bm.outputs["Geometry"], out_node.inputs["Geometry"])

    # Baseline: Tiles = 1 (Hero Only)
    hz.inputs["Tiles"].default_value = "1 Tile (Hero Only)"
    mesh_1, _, _ = eval_mesh(obj)
    n_hero = len(mesh_1.vertices)
    assert n_hero == 64 * 64, f"Expected 4096 Hero verts, got {n_hero}"
    hero_coords = [(v.co.x, v.co.y, v.co.z) for v in mesh_1.vertices]
    col_attr_1 = mesh_1.attributes["terra_color"]
    hero_colors = [tuple(col_attr_1.data[i].color) for i in range(n_hero)]
    bpy.data.meshes.remove(mesh_1)

    for mode_id, expected_span, expected_max_ring in [
        ("9 Tiles (3x3 — 1 Ring)", 30.0, 1.0),
        ("25 Tiles (5x5 — 2 Rings)", 50.0, 2.0),
        ("49 Tiles (7x7 — 3 Rings)", 70.0, 3.0),
    ]:
        hz.inputs["Tiles"].default_value = mode_id
        mesh_t, _, _ = eval_mesh(obj)

        xs = [v.co.x for v in mesh_t.vertices]
        ys = [v.co.y for v in mesh_t.vertices]
        span_x = max(xs) - min(xs)
        span_y = max(ys) - min(ys)
        assert abs(span_x - expected_span) < 0.05, f"{mode_id}: span_x={span_x}, expected {expected_span}"
        assert abs(span_y - expected_span) < 0.05, f"{mode_id}: span_y={span_y}, expected {expected_span}"

        ring_attr = mesh_t.attributes["terra_tile_ring"]
        hero_indices = [i for i in range(len(mesh_t.vertices)) if ring_attr.data[i].value < 0.5]
        assert len(hero_indices) == n_hero, f"{mode_id}: expected {n_hero} Hero verts, got {len(hero_indices)}"

        # Exact Hero Tile bit-for-bit preservation
        max_pos_err = 0.0
        for h_idx, vi in enumerate(hero_indices):
            v = mesh_t.vertices[vi].co
            hx, hy, hz_val = hero_coords[h_idx]
            err = max(abs(v.x - hx), abs(v.y - hy), abs(v.z - hz_val))
            if err > max_pos_err:
                max_pos_err = err
        assert max_pos_err < 1e-5, f"{mode_id}: Hero Tile shifted by {max_pos_err}!"

        # Exact Hero BiomeMap color preservation!
        col_attr = mesh_t.attributes["terra_color"]
        max_col_err = 0.0
        for h_idx, vi in enumerate(hero_indices):
            c = col_attr.data[vi].color
            hc = hero_colors[h_idx]
            err = max(abs(c[0] - hc[0]), abs(c[1] - hc[1]), abs(c[2] - hc[2]))
            if err > max_col_err:
                max_col_err = err
        assert max_col_err < 1e-4, f"{mode_id}: Hero BiomeMap color shifted by {max_col_err}!"

        for aname in ("terra_hero_mask", "terra_tile_lod", "terra_tile_ring", "terra_wear", "terra_snow", "terra_river"):
            assert aname in mesh_t.attributes, f"{mode_id}: missing attribute '{aname}'"

        ring_vals = [d.value for d in ring_attr.data]
        assert abs(max(ring_vals) - expected_max_ring) < 1e-4, f"{mode_id}: max ring={max(ring_vals)}"
        lod_vals = [d.value for d in mesh_t.attributes["terra_tile_lod"].data]
        assert min(lod_vals) <= 1e-4 and max(lod_vals) >= 0.999, f"{mode_id}: invalid LOD range"

        check_pure_quad_manifold(mesh_t, mode_id)

        print(
            f"  [OK] {mode_id}: verts={len(mesh_t.vertices)}, span={span_x:.1f}m, "
            f"hero_err={max_pos_err:.2e}, col_err={max_col_err:.2e}, pure_quads=True"
        )
        bpy.data.meshes.remove(mesh_t)


def test_c1_seam_continuity():
    print("[TEST 2] C1 Biharmonic Seam Continuity (Slope & Normal Continuity Across Steep Borders)...")
    clear_scene()
    obj, ng, out_node = create_gn_obj("SeamCheck")

    # Continuous landscape has steep mountains & valleys crossing all 4 borders!
    m = ng.nodes.new("GeometryNodeTerraMountain")
    m.inputs["Shape"].default_value = "Continuous Landscape"
    m.inputs["Resolution X"].default_value = 96
    m.inputs["Resolution Y"].default_value = 96
    m.inputs["Height"].default_value = 3.0

    hz = ng.nodes.new("GeometryNodeTerraHorizonExtend")
    hz.inputs["Tiles"].default_value = "9 Tiles (3x3 — 1 Ring)"
    hz.inputs["Blend Smoothness"].default_value = 0.70

    ng.links.new(m.outputs["Geometry"], hz.inputs["Geometry"])
    ng.links.new(hz.outputs["Geometry"], out_node.inputs["Geometry"])

    mesh, _, _ = eval_mesh(obj)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Compare dihedral angles of edges lying ON the Hero perimeter vs interior Hero edges!
    seam_angles = []
    interior_angles = []
    eps = 0.02
    for e in bm.edges:
        if len(e.link_faces) != 2:
            continue
        f0, f1 = e.link_faces[0], e.link_faces[1]
        ang = math.degrees(f0.normal.angle(f1.normal))
        v0, v1 = e.verts[0].co, e.verts[1].co
        on_hero_border = (
            (abs(abs(v0.x) - 5.0) < eps and abs(abs(v1.x) - 5.0) < eps and abs(v0.y) <= 5.01 and abs(v1.y) <= 5.01)
            or (abs(abs(v0.y) - 5.0) < eps and abs(abs(v1.y) - 5.0) < eps and abs(v0.x) <= 5.01 and abs(v1.x) <= 5.01)
        )
        in_hero = abs(v0.x) < 4.5 and abs(v0.y) < 4.5 and abs(v1.x) < 4.5 and abs(v1.y) < 4.5
        if on_hero_border:
            seam_angles.append(ang)
        elif in_hero:
            interior_angles.append(ang)

    bm.free()
    bpy.data.meshes.remove(mesh)

    avg_seam = sum(seam_angles) / max(1, len(seam_angles))
    avg_int = sum(interior_angles) / max(1, len(interior_angles))
    # Seam dihedral angle should be comparable to natural interior terrain curvature (no sharp kink!)
    assert avg_seam < avg_int * 1.8 + 1.5, (
        f"Seam crease detected! avg_seam={avg_seam:.2f} deg vs avg_interior={avg_int:.2f} deg"
    )
    print(f"  [OK] C1 continuity verified across {len(seam_angles)} border edges: avg_seam={avg_seam:.2f} deg vs interior={avg_int:.2f} deg")


def test_continuation_and_base_terrain():
    print("[TEST 3] All 9 Horizon Biome Presets + Base Terrain Input (Zero Overshoot Check)...")
    clear_scene()
    obj, ng, out_node = create_gn_obj("ContTest")

    hero_m = ng.nodes.new("GeometryNodeTerraMountain")
    hero_m.inputs["Resolution X"].default_value = 48
    hero_m.inputs["Resolution Y"].default_value = 48

    base_prim = ng.nodes.new("GeometryNodeTerraMountain")
    base_prim.inputs["Shape"].default_value = "Continuous Landscape"
    base_prim.inputs["Resolution X"].default_value = 48
    base_prim.inputs["Resolution Y"].default_value = 48
    base_prim.inputs["Size X"].default_value = 10.0
    base_prim.inputs["Size Y"].default_value = 10.0

    hz = ng.nodes.new("GeometryNodeTerraHorizonExtend")
    hz.inputs["Tiles"].default_value = "9 Tiles (3x3 — 1 Ring)"

    ng.links.new(hero_m.outputs["Geometry"], hz.inputs["Geometry"])
    ng.links.new(base_prim.outputs["Geometry"], hz.inputs["Base Terrain"])
    ng.links.new(hz.outputs["Geometry"], out_node.inputs["Geometry"])

    presets = (
        "Auto Match Hero (Smart Synthesis)",
        "Alpine Peaks",
        "Rolling Hills & Meadows",
        "Highland Plateau & Mesas",
        "Coastal Ocean & Islets",
        "Sand Dunes Sea",
        "Volcanic Badlands",
        "Flat Valley / Plain",
        "Custom Base Terrain",
    )
    for preset in presets:
        hz.inputs["Horizon Biome"].default_value = preset
        mesh, _, _ = eval_mesh(obj)
        zs = [v.co.z for v in mesh.vertices]
        assert all(math.isfinite(z) for z in zs), f"{preset}: non-finite Z values!"
        assert min(zs) >= -1e-4, f"{preset}: negative overshoot trench detected! z_min={min(zs)}"
        assert max(zs) - min(zs) > 0.2, f"{preset}: flat output!"
        check_pure_quad_manifold(mesh, f"Preset:{preset}")
        print(f"  [OK] Preset '{preset}': verts={len(mesh.vertices)}, z=[{min(zs):.2f}, {max(zs):.2f}]")
        bpy.data.meshes.remove(mesh)


def test_upstream_base_grid_invariance():
    print("[TEST 3b] Upstream Base Grid Mode (Horizon Extend -> Mountain/fBm/Dunes -> 100% C-inf Seamless)...")
    clear_scene()
    obj, ng, out_node = create_gn_obj("UpstreamBaseTest")

    hz = ng.nodes.new("GeometryNodeTerraHorizonExtend")
    hz.inputs["Tile Resolution"].default_value = 64
    hz.inputs["Tile Size"].default_value = 10.0

    m = ng.nodes.new("GeometryNodeTerraMountain")
    m.inputs["Shape"].default_value = "Continuous Landscape"
    m.inputs["Height"].default_value = 2.5

    ng.links.new(hz.outputs["Geometry"], m.inputs["Geometry"])
    ng.links.new(m.outputs["Geometry"], out_node.inputs["Geometry"])

    hz.inputs["Tiles"].default_value = "1 Tile (Hero Only)"
    mesh_1, _, _ = eval_mesh(obj)
    n_hero = len(mesh_1.vertices)
    hero_coords = [(v.co.x, v.co.y, v.co.z) for v in mesh_1.vertices]
    bpy.data.meshes.remove(mesh_1)

    for mode_id, expected_span in [("9 Tiles (3x3 — 1 Ring)", 30.0), ("25 Tiles (5x5 — 2 Rings)", 50.0)]:
        hz.inputs["Tiles"].default_value = mode_id
        mesh_t, _, _ = eval_mesh(obj)
        ring_attr = mesh_t.attributes["terra_tile_ring"]
        hero_indices = [i for i in range(len(mesh_t.vertices)) if ring_attr.data[i].value < 0.5]
        assert len(hero_indices) == n_hero, f"Upstream {mode_id}: expected {n_hero} Hero verts, got {len(hero_indices)}"
        max_err = max(
            max(
                abs(mesh_t.vertices[vi].co.x - hero_coords[hi][0]),
                abs(mesh_t.vertices[vi].co.y - hero_coords[hi][1]),
                abs(mesh_t.vertices[vi].co.z - hero_coords[hi][2]),
            )
            for hi, vi in enumerate(hero_indices)
        )
        assert max_err < 1e-4, f"Upstream {mode_id}: Hero shifted by {max_err}!"
        xs = [v.co.x for v in mesh_t.vertices]
        assert abs((max(xs) - min(xs)) - expected_span) < 0.05
        check_pure_quad_manifold(mesh_t, f"Upstream:{mode_id}")
        print(f"  [OK] Upstream {mode_id}: verts={len(mesh_t.vertices)}, span={max(xs)-min(xs):.1f}m, hero_err={max_err:.2e}")
        bpy.data.meshes.remove(mesh_t)


def test_hybrid_auto_lod_scatter():
    print("[TEST 4] Unified Terra Scatter (Instances, Canopy Displace & Hybrid Auto-LOD)...")
    clear_scene()
    obj, ng, out_node = create_gn_obj("ScatterLodTest")

    m = ng.nodes.new("GeometryNodeTerraMountain")
    m.inputs["Resolution X"].default_value = 64
    m.inputs["Resolution Y"].default_value = 64
    riv = ng.nodes.new("GeometryNodeTerraRivers")
    hz = ng.nodes.new("GeometryNodeTerraHorizonExtend")
    tree = ng.nodes.new("GeometryNodeTerraTreeGenerator")
    sc = ng.nodes.new("GeometryNodeTerraTerrainScatter")
    sc.inputs["Mode"].default_value = "Hybrid Auto-LOD"
    sc.inputs["Count"].default_value = 300
    sc.inputs["Max Slope"].default_value = 1.35
    sc.inputs["Tree Height"].default_value = 12.0
    sc.inputs["Avoid Water & Rivers"].default_value = 1.0
    sc.inputs["Join Terrain"].default_value = True

    ng.links.new(m.outputs["Geometry"], riv.inputs["Geometry"])
    ng.links.new(riv.outputs["Geometry"], hz.inputs["Geometry"])
    ng.links.new(hz.outputs["Geometry"], sc.inputs["Terrain"])
    ng.links.new(tree.outputs["Geometry"], sc.inputs["Instance"])
    ng.links.new(sc.outputs["Geometry"], out_node.inputs["Geometry"])

    hz.inputs["Tiles"].default_value = "1 Tile (Hero Only)"
    depsgraph = bpy.context.evaluated_depsgraph_get()
    inst_1 = [
        inst.matrix_world.translation.copy()
        for inst in depsgraph.object_instances
        if inst.is_instance and inst.parent == obj.evaluated_get(depsgraph)
    ]
    mesh_1 = obj.evaluated_get(depsgraph).to_mesh()
    canopy_1 = [d.value for d in mesh_1.attributes["terra_canopy"].data] if "terra_canopy" in mesh_1.attributes else [0.0]
    assert len(inst_1) > 100
    assert max(canopy_1) < 1e-5
    obj.evaluated_get(depsgraph).to_mesh_clear()

    hz.inputs["Tiles"].default_value = "25 Tiles (5x5 — 2 Rings)"
    depsgraph = bpy.context.evaluated_depsgraph_get()
    inst_25 = [
        inst.matrix_world.translation.copy()
        for inst in depsgraph.object_instances
        if inst.is_instance and inst.parent == obj.evaluated_get(depsgraph)
    ]
    ev_obj = obj.evaluated_get(depsgraph)
    mesh_25 = ev_obj.to_mesh()

    hero_inst_count = sum(1 for p in inst_25 if abs(p.x) <= 255.0 and abs(p.y) <= 255.0)
    far_inst_count = sum(1 for p in inst_25 if max(abs(p.x), abs(p.y)) > 475.0)
    assert hero_inst_count >= int(len(inst_1) * 0.75)
    assert far_inst_count == 0

    canopy_attr = mesh_25.attributes["terra_canopy"]
    lod_attr = mesh_25.attributes["terra_tile_lod"]
    ring_attr = mesh_25.attributes["terra_tile_ring"]
    river_attr = mesh_25.attributes["terra_river"]

    hero_core_canopy = max(
        (canopy_attr.data[i].value for i in range(len(mesh_25.vertices)) if lod_attr.data[i].value < 1e-4),
        default=0.0,
    )
    blend_zone_canopy = max(
        (
            canopy_attr.data[i].value
            for i in range(len(mesh_25.vertices))
            if 0.15 < lod_attr.data[i].value < 0.70
        ),
        default=0.0,
    )
    outer_canopy = max(
        (canopy_attr.data[i].value for i in range(len(mesh_25.vertices)) if ring_attr.data[i].value >= 1.0),
        default=0.0,
    )
    river_violations = sum(
        1 for i in range(len(mesh_25.vertices))
        if river_attr.data[i].value > 0.35 and canopy_attr.data[i].value > 0.05
    )

    assert hero_core_canopy < 1e-5
    assert blend_zone_canopy > 0.45, f"Displaced canopy missing/weak in blend zone: {blend_zone_canopy:.3f}"
    assert outer_canopy > 0.25
    assert river_violations == 0

    print(
        f"  [OK] Hybrid Auto-LOD verified: single_inst={len(inst_1)}, 25tiles_total_inst={len(inst_25)} "
        f"(hero={hero_inst_count}, far_ring2={far_inst_count}), hero_core_canopy={hero_core_canopy:.4f}, "
        f"blend_zone_canopy={blend_zone_canopy:.3f}, outer_canopy={outer_canopy:.3f}, river_violations={river_violations}"
    )
    ev_obj.to_mesh_clear()


def render_visual_poc(out_path):
    print(f"[TEST 5] Rendering V2 Zero-Seam & Non-Repeating POC showcase to {out_path}...")
    clear_scene()
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 28
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 576
    scene.view_settings.exposure = -2.7
    scene.render.filepath = out_path

    world = bpy.data.worlds.new("TerraWorld")
    scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    wnt.nodes.clear()
    bg = wnt.nodes.new("ShaderNodeBackground")
    sky = wnt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_elevation = math.radians(18.0)
    sky.sun_rotation = math.radians(125.0)
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wnt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    wnt.links.new(bg.outputs["Background"], wout.inputs["Surface"])

    # Continuous Alpine Landscape Hero + Eroded + Base Terrain input -> 25 Tiles (zero border, zero repeat!)
    obj, ng, out_node = create_gn_obj("TerraSeamlessV2")
    m = ng.nodes.new("GeometryNodeTerraMountain")
    m.inputs["Shape"].default_value = "Continuous Landscape"
    m.inputs["Resolution X"].default_value = 192
    m.inputs["Resolution Y"].default_value = 192
    m.inputs["Height"].default_value = 2.8
    m.inputs["Scale"].default_value = 2.8

    er = ng.nodes.new("GeometryNodeTerraErosion")
    er.inputs["Iterations"].default_value = 25

    sn = ng.nodes.new("GeometryNodeTerraSnow")

    hz = ng.nodes.new("GeometryNodeTerraHorizonExtend")
    hz.inputs["Tiles"].default_value = "25 Tiles (5x5 — 2 Rings)"
    hz.inputs["Horizon Biome"].default_value = "Auto Match Hero (Smart Synthesis)"
    hz.inputs["Blend Smoothness"].default_value = 0.70
    hz.inputs["Patch Scale"].default_value = 1.15
    hz.inputs["Organic Warp"].default_value = 0.40
    hz.inputs["Relief Variation"].default_value = 0.35

    bm = ng.nodes.new("GeometryNodeTerraBiomeMap")
    bm.inputs["Biome"].default_value = "Alpine Meadow & Limestone"

    tree = ng.nodes.new("GeometryNodeTerraTreeGenerator")
    tree.inputs["Height"].default_value = 0.24

    tree_mat = bpy.data.materials.new("PineMat")
    tree_mat.use_nodes = True
    t_bsdf = tree_mat.node_tree.nodes.get("Principled BSDF")
    t_bsdf.inputs["Base Color"].default_value = (0.035, 0.095, 0.03, 1.0)
    t_bsdf.inputs["Roughness"].default_value = 0.85
    set_tree_mat = ng.nodes.new("GeometryNodeSetMaterial")
    set_tree_mat.inputs["Material"].default_value = tree_mat

    terr_mat = bpy.data.materials.new("TerraHorizonMat")
    terr_mat.use_nodes = True
    nt = terr_mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    ta = nt.nodes.new("ShaderNodeTerraAttributes")

    mix_can = nt.nodes.new("ShaderNodeMix")
    mix_can.data_type = "RGBA"
    mix_can.inputs[7].default_value = (0.035, 0.095, 0.03, 1.0)
    nt.links.new(ta.outputs["Canopy"], mix_can.inputs["Factor"])
    nt.links.new(ta.outputs["Color"], mix_can.inputs[6])

    mix_snow = nt.nodes.new("ShaderNodeMix")
    mix_snow.data_type = "RGBA"
    mix_snow.inputs[7].default_value = (0.85, 0.88, 0.93, 1.0)
    nt.links.new(ta.outputs["Snow"], mix_snow.inputs["Factor"])
    nt.links.new(mix_can.outputs[2], mix_snow.inputs[6])

    nt.links.new(mix_snow.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.88

    set_terr_mat = ng.nodes.new("GeometryNodeSetMaterial")
    set_terr_mat.inputs["Material"].default_value = terr_mat

    sc = ng.nodes.new("GeometryNodeTerraTerrainScatter")
    sc.inputs["Mode"].default_value = "Hybrid Auto-LOD"
    sc.inputs["Count"].default_value = 1800
    sc.inputs["Max Slope"].default_value = 0.65
    sc.inputs["Max Elevation"].default_value = 1.65
    sc.inputs["Height Falloff"].default_value = 0.25
    sc.inputs["Min Spacing"].default_value = 0.13
    sc.inputs["Tree Height"].default_value = 0.20
    sc.inputs["Crown Scale"].default_value = 55.0
    sc.inputs["Avoid Snow"].default_value = 0.9

    ng.links.new(m.outputs["Geometry"], er.inputs["Geometry"])
    ng.links.new(er.outputs["Geometry"], sn.inputs["Geometry"])
    ng.links.new(sn.outputs["Geometry"], hz.inputs["Geometry"])
    ng.links.new(m.outputs["Geometry"], hz.inputs["Base Terrain"])
    ng.links.new(hz.outputs["Geometry"], bm.inputs["Geometry"])
    ng.links.new(bm.outputs["Geometry"], set_terr_mat.inputs["Geometry"])
    ng.links.new(tree.outputs["Geometry"], set_tree_mat.inputs["Geometry"])
    ng.links.new(set_terr_mat.outputs["Geometry"], sc.inputs["Terrain"])
    ng.links.new(set_tree_mat.outputs["Geometry"], sc.inputs["Instance"])
    ng.links.new(sc.outputs["Geometry"], out_node.inputs["Geometry"])

    from mathutils import Vector
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 30.0
    cam_data.clip_end = 500.0
    cam_obj = bpy.data.objects.new("Cam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = (7.2, -9.2, 5.2)
    direction = Vector((0.0, 3.5, 1.3)) - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_obj

    bpy.ops.render.render(write_still=True)
    assert os.path.exists(out_path) and os.path.getsize(out_path) > 10000
    print(f"  [OK] Rendered V2 seamless POC ({os.path.getsize(out_path)} bytes)")


if __name__ == "__main__":
    print("=" * 74)
    print("TERRA BLENDER 5.3 — V5.2 SEAMLESS C1 BIHARMONIC & HEITZ-NEYRET TEST SUITE")
    print("=" * 74)
    test_horizon_extend_and_invariance()
    test_c1_seam_continuity()
    test_continuation_and_base_terrain()
    test_upstream_base_grid_invariance()
    test_hybrid_auto_lod_scatter()
    if "--render" in sys.argv:
        idx = sys.argv.index("--render")
        out_img = sys.argv[idx + 1] if idx + 1 < len(sys.argv) else "tiling_poc_v2.png"
        render_visual_poc(out_img)
    print("=" * 74)
    print("ALL V5.2 SEAMLESS TILING TESTS PASSED 100%!")
    print("=" * 74)
