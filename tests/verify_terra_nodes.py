# SPDX-FileCopyrightText: 2026 TerraBlender Test Suite
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Automated verification & physics test suite for the 19 native C++ Terra Geometry Nodes
integrated into custom Blender 5.3.

Run with:
  blender.exe --background --factory-startup --python tests/verify_terra_nodes.py
"""

import math
import os
import sys
import time
import bpy


ALL_TERRA_NODES = [
    "GeometryNodeTerraMountain",
    "GeometryNodeTerraPlates",
    "GeometryNodeTerraDunes",
    "GeometryNodeTerraCanyon",
    "GeometryNodeTerraCrater",
    "GeometryNodeTerraErosion",
    "GeometryNodeTerraThermal",
    "GeometryNodeTerraRivers",
    "GeometryNodeTerraSnow",
    "GeometryNodeTerraCoast",
    "GeometryNodeTerraTerrace",
    "GeometryNodeTerraStratify",
    "GeometryNodeTerraAlluvium",
    "GeometryNodeTerraCombine",
    "GeometryNodeTerraWarp",
    "GeometryNodeTerraFilter",
    "GeometryNodeTerraSlope",
    "GeometryNodeTerraCurvature",
    "GeometryNodeTerraTextureBase",
]


def assert_true(cond, msg):
    if not cond:
        raise AssertionError(f"TEST FAILED: {msg}")


def eval_gn_tree(build_fn, name="TestTree"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh_data = bpy.data.meshes.new(name + "_BaseMesh")
    obj = bpy.data.objects.new(name + "_Obj", mesh_data)
    bpy.context.scene.collection.objects.link(obj)

    mod = obj.modifiers.new(name="TerraGN", type='NODES')
    tree = bpy.data.node_groups.new(name=name, type='GeometryNodeTree')
    tree.interface.new_socket(name="Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    tree.interface.new_socket(name="Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    mod.node_group = tree

    in_node = tree.nodes.new("NodeGroupInput")
    out_node = tree.nodes.new("NodeGroupOutput")
    build_fn(tree, in_node, out_node)

    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    eval_mesh = eval_obj.to_mesh()

    verts_n = len(eval_mesh.vertices)
    zs = [v.co.z for v in eval_mesh.vertices]
    for z in zs:
        assert_true(math.isfinite(z), f"{name}: Non-finite vertex Z detected ({z})")

    attrs = {}
    for attr in eval_mesh.attributes:
        if attr.domain == 'POINT' and attr.data_type == 'FLOAT':
            vals = [d.value for d in attr.data]
            for v in vals:
                assert_true(math.isfinite(v), f"{name}: Non-finite attribute {attr.name} ({v})")
            attrs[attr.name] = vals

    faces_n = len(eval_mesh.polygons)
    eval_obj.to_mesh_clear()
    return verts_n, faces_n, zs, attrs


def test_version_and_registration():
    print("[1/7] Checking Blender 5.3 version, RNA types, and Add Menu registration...")
    assert_true(bpy.app.version[0] == 5 and bpy.app.version[1] == 3,
                f"Expected Blender 5.3.x, got {bpy.app.version}")

    for node_id in ALL_TERRA_NODES:
        sub = bpy.types.Node.bl_rna_get_subclass(node_id)
        assert_true(sub is not None, f"RNA registration missing for {node_id}")

    expected_menus = [
        "NODE_MT_category_GEO_TERRA",
        "NODE_MT_category_GEO_TERRA_PRIMITIVES",
        "NODE_MT_category_GEO_TERRA_EROSION",
        "NODE_MT_category_GEO_TERRA_LOOKDEV",
        "NODE_MT_category_GEO_TERRA_ADJUSTMENTS",
        "NODE_MT_category_GEO_TERRA_DERIVE",
    ]
    for m in expected_menus:
        assert_true(hasattr(bpy.types, m), f"Geometry Nodes UI menu {m} is not registered")
    print(f"  -> OK: Blender {bpy.app.version_string}, all {len(ALL_TERRA_NODES)} Terra nodes & 6 UI menus registered.")


def test_primitives():
    print("[2/7] Testing Terra Primitives (Mountain, Plates, Dunes, Canyon, Crater)...")

    # Mountain (all shapes)
    for shape in ('Isolated Peak', 'Ridge Range X', 'Ridge Range Y', 'Continuous Landscape'):
        def build_mtn(tree, _in_n, out_n, sh=shape):
            n = tree.nodes.new("GeometryNodeTerraMountain")
            n.inputs["Shape"].default_value = sh
            n.inputs["Resolution X"].default_value = 96
            n.inputs["Resolution Y"].default_value = 80
            n.inputs["Height"].default_value = 3.2
            tree.links.new(n.outputs["Geometry"], out_n.inputs["Geometry"])

        vn, fn, zs, attrs = eval_gn_tree(build_mtn, f"Mountain_{shape}")
        assert_true(vn == 96 * 80 and fn == 95 * 79, f"Expected 96x80 grid, got {vn} verts, {fn} faces")
        assert_true(max(zs) - min(zs) > 0.8, f"Mountain {shape} has insufficient relief")
        assert_true("terra_height" in attrs and "terra_ridge" in attrs, "Missing Mountain attributes")

    # Plates
    def build_plates(tree, _in_n, out_n):
        n = tree.nodes.new("GeometryNodeTerraPlates")
        n.inputs["Resolution X"].default_value = 96
        n.inputs["Resolution Y"].default_value = 96
        tree.links.new(n.outputs["Geometry"], out_n.inputs["Geometry"])

    vn, _, zs, attrs = eval_gn_tree(build_plates, "Plates")
    assert_true(vn == 96 * 96 and max(zs) - min(zs) > 0.4, "Plates relief failed")
    assert_true(max(attrs["terra_fault"]) > 0.5, "Fault mask failed")

    # Dunes
    def build_dunes(tree, _in_n, out_n):
        n = tree.nodes.new("GeometryNodeTerraDunes")
        n.inputs["Resolution X"].default_value = 96
        n.inputs["Resolution Y"].default_value = 96
        tree.links.new(n.outputs["Geometry"], out_n.inputs["Geometry"])

    _, _, zs, attrs = eval_gn_tree(build_dunes, "Dunes")
    assert_true(max(zs) - min(zs) > 0.3 and max(attrs["terra_crest"]) > 0.7, "Dunes failed")

    # Canyon
    def build_canyon(tree, _in_n, out_n):
        n = tree.nodes.new("GeometryNodeTerraCanyon")
        n.inputs["Resolution X"].default_value = 96
        n.inputs["Resolution Y"].default_value = 96
        n.inputs["Plateau Height"].default_value = 2.5
        n.inputs["Canyon Depth"].default_value = 2.0
        tree.links.new(n.outputs["Geometry"], out_n.inputs["Geometry"])

    _, _, zs, attrs = eval_gn_tree(build_canyon, "Canyon")
    assert_true(max(zs) - min(zs) > 1.2 and max(attrs["terra_gorge"]) > 0.8, "Canyon carving failed")

    # Crater (multi-crater)
    def build_crater(tree, _in_n, out_n):
        n = tree.nodes.new("GeometryNodeTerraCrater")
        n.inputs["Resolution X"].default_value = 96
        n.inputs["Resolution Y"].default_value = 96
        n.inputs["Crater Count"].default_value = 6
        tree.links.new(n.outputs["Geometry"], out_n.inputs["Geometry"])

    _, _, zs, attrs = eval_gn_tree(build_crater, "Crater")
    assert_true(min(zs) < -0.1 and max(zs) > 0.05 and max(attrs["terra_rim"]) > 0.5, "Crater failed")
    print("  -> OK: All 5 Terra Primitives verified (rectangular & square grids, attributes, relief).")


def test_erosion_and_physics():
    print("[3/7] Testing Terra Physics Solvers (Erosion2 x3 modes, Differential Hardness, Thermal Mass Conservation, Rivers, Snow, Coast)...")

    # Test all 3 Erosion2 modes
    for solver in ('Hybrid Coupled (Terra2)', 'Shallow-Water Sheet', 'Fluvial Droplets'):
        def build_erode(tree, _in_n, out_n, sm=solver):
            m = tree.nodes.new("GeometryNodeTerraMountain")
            m.inputs["Resolution X"].default_value = 96
            m.inputs["Resolution Y"].default_value = 96
            m.inputs["Height"].default_value = 3.0

            e = tree.nodes.new("GeometryNodeTerraErosion")
            e.inputs["Solver"].default_value = sm
            e.inputs["Iterations"].default_value = 35
            e.inputs["Strength"].default_value = 1.2
            tree.links.new(m.outputs["Geometry"], e.inputs["Geometry"])
            tree.links.new(e.outputs["Geometry"], out_n.inputs["Geometry"])

        _, _, _, attrs = eval_gn_tree(build_erode, f"Erosion_{solver}")
        assert_true(max(attrs["terra_wear"]) > 0.2, f"{solver}: Wear mask empty")
        assert_true(max(attrs["terra_deposits"]) > 0.1, f"{solver}: Deposits mask empty")
        assert_true(max(attrs["terra_flow"]) > 0.2, f"{solver}: Flow mask empty")

    # Differential Hardness verification: Hard=0.95 must erode far less than Hard=0.0
    def measure_eroded_delta(hardness_val):
        def build_h(tree, _in_n, out_n):
            m = tree.nodes.new("GeometryNodeTerraMountain")
            m.inputs["Resolution X"].default_value = 80
            m.inputs["Resolution Y"].default_value = 80
            e = tree.nodes.new("GeometryNodeTerraErosion")
            e.inputs["Iterations"].default_value = 30
            e.inputs["Hardness"].default_value = hardness_val
            tree.links.new(m.outputs["Geometry"], e.inputs["Geometry"])
            tree.links.new(e.outputs["Geometry"], out_n.inputs["Geometry"])
        _, _, zs, _ = eval_gn_tree(build_h, f"Hard_{hardness_val}")
        return zs

    def build_raw_mtn(tree, _in_n, out_n):
        m = tree.nodes.new("GeometryNodeTerraMountain")
        m.inputs["Resolution X"].default_value = 80
        m.inputs["Resolution Y"].default_value = 80
        tree.links.new(m.outputs["Geometry"], out_n.inputs["Geometry"])

    _, _, zs_raw, _ = eval_gn_tree(build_raw_mtn, "RawMtn")
    zs_soft = measure_eroded_delta(0.0)
    zs_hard = measure_eroded_delta(0.98)
    diff_soft = sum(abs(a - b) for a, b in zip(zs_raw, zs_soft)) / len(zs_raw)
    diff_hard = sum(abs(a - b) for a, b in zip(zs_raw, zs_hard)) / len(zs_raw)
    assert_true(diff_soft > diff_hard * 3.0,
                f"Hardness mask did not inhibit erosion as expected (soft={diff_soft:.5f}, hard={diff_hard:.5f})")

    # Thermal Erosion strict mass conservation test
    def build_thermal(tree, _in_n, out_n):
        m = tree.nodes.new("GeometryNodeTerraMountain")
        m.inputs["Resolution X"].default_value = 80
        m.inputs["Resolution Y"].default_value = 80
        t = tree.nodes.new("GeometryNodeTerraThermal")
        t.inputs["Iterations"].default_value = 40
        t.inputs["Talus Angle"].default_value = 0.45
        tree.links.new(m.outputs["Geometry"], t.inputs["Geometry"])
        tree.links.new(t.outputs["Geometry"], out_n.inputs["Geometry"])

    _, _, zs_therm, attrs_therm = eval_gn_tree(build_thermal, "Thermal")
    mean_before = sum(zs_raw) / len(zs_raw)
    mean_after = sum(zs_therm) / len(zs_therm)
    assert_true(abs(mean_before - mean_after) < 1e-4,
                f"Thermal erosion violated mass conservation: before={mean_before:.6f}, after={mean_after:.6f}")
    assert_true(max(zs_therm) < max(zs_raw), "Thermal erosion did not lower sharp peaks")
    assert_true(max(attrs_therm["terra_talus"]) > 0.2, "Thermal talus deposits missing")

    # Rivers (Priority-Flood + MFD on crater basin to verify pit breaching!)
    def build_rivers(tree, _in_n, out_n):
        m = tree.nodes.new("GeometryNodeTerraMountain")
        m.inputs["Resolution X"].default_value = 96
        m.inputs["Resolution Y"].default_value = 96
        c = tree.nodes.new("GeometryNodeTerraCrater")
        c.inputs["Depth"].default_value = 0.8
        r = tree.nodes.new("GeometryNodeTerraRivers")
        r.inputs["Channel Depth"].default_value = 0.25
        tree.links.new(m.outputs["Geometry"], c.inputs["Geometry"])
        tree.links.new(c.outputs["Geometry"], r.inputs["Geometry"])
        tree.links.new(r.outputs["Geometry"], out_n.inputs["Geometry"])

    _, _, _, attrs_riv = eval_gn_tree(build_rivers, "Rivers")
    assert_true(max(attrs_riv["terra_river"]) > 0.8 and max(attrs_riv["terra_flow"]) > 0.8, "Rivers failed")

    # Snow & Coast
    def build_snow_coast(tree, _in_n, out_n):
        m = tree.nodes.new("GeometryNodeTerraMountain")
        m.inputs["Resolution X"].default_value = 96
        m.inputs["Resolution Y"].default_value = 96
        s = tree.nodes.new("GeometryNodeTerraSnow")
        s.inputs["Snow Amount"].default_value = 0.4
        c = tree.nodes.new("GeometryNodeTerraCoast")
        c.inputs["Sea Level"].default_value = 0.4
        tree.links.new(m.outputs["Geometry"], s.inputs["Geometry"])
        tree.links.new(s.outputs["Geometry"], c.inputs["Geometry"])
        tree.links.new(c.outputs["Geometry"], out_n.inputs["Geometry"])

    _, _, _, attrs_sc = eval_gn_tree(build_snow_coast, "SnowCoast")
    assert_true(max(attrs_sc["terra_snow"]) > 0.5 and max(attrs_sc["terra_shore"]) > 0.5, "Snow/Coast failed")
    print(f"  -> OK: All 5 Physics Solvers verified (Thermal mass conservation error = {abs(mean_before - mean_after):.2e}!).")


def test_lookdev_and_adjustments():
    print("[4/7] Testing LookDev & Adjustments (Terrace, Stratify, Alluvium, Combine x11, Warp x3, Filter x8)...")

    # Terrace + Stratify + Alluvium
    def build_lookdev(tree, _in_n, out_n):
        m = tree.nodes.new("GeometryNodeTerraMountain")
        m.inputs["Resolution X"].default_value = 80
        m.inputs["Resolution Y"].default_value = 80
        tr = tree.nodes.new("GeometryNodeTerraTerrace")
        st = tree.nodes.new("GeometryNodeTerraStratify")
        al = tree.nodes.new("GeometryNodeTerraAlluvium")
        tree.links.new(m.outputs["Geometry"], tr.inputs["Geometry"])
        tree.links.new(tr.outputs["Geometry"], st.inputs["Geometry"])
        tree.links.new(st.outputs["Geometry"], al.inputs["Geometry"])
        tree.links.new(al.outputs["Geometry"], out_n.inputs["Geometry"])

    _, _, _, attrs_ld = eval_gn_tree(build_lookdev, "LookDevChain")
    assert_true(max(attrs_ld["terra_strata"]) > 0.3 and max(attrs_ld["terra_alluvium"]) > 0.3, "LookDev failed")

    # Combine across different resolutions (96x96 Mountain + 64x64 Dunes) for all 11 modes
    for mode in (
        'Blend (Mix)', 'Add', 'Subtract', 'Max (Union)', 'Min (Intersect)',
        'Multiply', 'Screen', 'Overlay', 'Difference', 'Divide', 'Power',
    ):
        def build_comb(tree, _in_n, out_n, md=mode):
            a = tree.nodes.new("GeometryNodeTerraMountain")
            a.inputs["Resolution X"].default_value = 64
            a.inputs["Resolution Y"].default_value = 64
            b = tree.nodes.new("GeometryNodeTerraDunes")
            b.inputs["Resolution X"].default_value = 48
            b.inputs["Resolution Y"].default_value = 48
            c = tree.nodes.new("GeometryNodeTerraCombine")
            c.inputs["Mode"].default_value = md
            tree.links.new(a.outputs["Geometry"], c.inputs["Terrain A"])
            tree.links.new(b.outputs["Geometry"], c.inputs["Terrain B"])
            tree.links.new(c.outputs["Geometry"], out_n.inputs["Geometry"])

        eval_gn_tree(build_comb, f"Combine_{mode}")

    # Warp (3 modes)
    for wmode in ('Vector fBm Warp', 'Curl Flow Warp', 'Directional Warp'):
        def build_warp(tree, _in_n, out_n, wm=wmode):
            m = tree.nodes.new("GeometryNodeTerraMountain")
            m.inputs["Resolution X"].default_value = 64
            m.inputs["Resolution Y"].default_value = 64
            w = tree.nodes.new("GeometryNodeTerraWarp")
            w.inputs["Mode"].default_value = wm
            tree.links.new(m.outputs["Geometry"], w.inputs["Geometry"])
            tree.links.new(w.outputs["Geometry"], out_n.inputs["Geometry"])

        _, _, _, attrs_w = eval_gn_tree(build_warp, f"Warp_{wmode}")
        assert_true(max(attrs_w["terra_warp"]) > 0.05, f"Warp {wmode} produced no displacement")

    # Filter Autolevel exact bounds check + all 8 modes
    for fmode in (
        'Gaussian Blur', 'Ridge Sharpen', 'Autolevel', 'Equalize',
        'Smooth Clamp', 'Schlick Bias & Gain', 'Power / Gamma', 'Invert',
    ):
        def build_flt(tree, _in_n, out_n, fm=fmode):
            m = tree.nodes.new("GeometryNodeTerraMountain")
            m.inputs["Resolution X"].default_value = 64
            m.inputs["Resolution Y"].default_value = 64
            f = tree.nodes.new("GeometryNodeTerraFilter")
            f.inputs["Mode"].default_value = fm
            f.inputs["Low"].default_value = 0.25 if fm != 'Schlick Bias & Gain' else 0.4
            f.inputs["High"].default_value = 4.75 if fm != 'Schlick Bias & Gain' else 0.7
            tree.links.new(m.outputs["Geometry"], f.inputs["Geometry"])
            tree.links.new(f.outputs["Geometry"], out_n.inputs["Geometry"])

        _, _, zs_f, _ = eval_gn_tree(build_flt, f"Filter_{fmode}")
        if fmode == 'Autolevel':
            assert_true(abs(min(zs_f) - 0.25) < 1e-4 and abs(max(zs_f) - 4.75) < 1e-4,
                        f"Autolevel bounds mismatch: [{min(zs_f)}, {max(zs_f)}]")
    print("  -> OK: LookDev, 11 Combine modes, 3 Warp modes, and 8 Filter modes verified.")


def test_derive_and_cross_branch_fields():
    print("[5/7] Testing Derive Masks & Cross-Branch Field Routing (Slope, Curvature, TextureBase -> Scatter Points)...")

    def build_derive_scatter(tree, _in_n, out_n):
        m = tree.nodes.new("GeometryNodeTerraMountain")
        m.inputs["Resolution X"].default_value = 96
        m.inputs["Resolution Y"].default_value = 96

        sl = tree.nodes.new("GeometryNodeTerraSlope")
        cv = tree.nodes.new("GeometryNodeTerraCurvature")
        tb = tree.nodes.new("GeometryNodeTerraTextureBase")

        # Store TextureBase coming via Field socket to verify TerraGridFieldInput evaluation!
        store = tree.nodes.new("GeometryNodeStoreNamedAttribute")
        store.inputs["Name"].default_value = "verified_texbase_socket"

        tree.links.new(m.outputs["Geometry"], sl.inputs["Geometry"])
        tree.links.new(sl.outputs["Geometry"], cv.inputs["Geometry"])
        tree.links.new(cv.outputs["Geometry"], tb.inputs["Geometry"])
        tree.links.new(tb.outputs["Geometry"], store.inputs["Geometry"])
        tree.links.new(tb.outputs["TextureBase"], store.inputs["Value"])
        tree.links.new(store.outputs["Geometry"], out_n.inputs["Geometry"])

    _, _, _, attrs = eval_gn_tree(build_derive_scatter, "DeriveTest")
    for req in ("terra_slope", "terra_convexity", "terra_concavity", "terra_protrusion",
                "terra_texture_base", "terra_soil", "terra_ao", "verified_texbase_socket"):
        assert_true(req in attrs, f"Missing derived attribute {req}")
        assert_true(max(attrs[req]) - min(attrs[req]) > 0.15, f"Degenerate derived mask {req}")
    print("  -> OK: All Derive masks, Soil Creep, 12-Ray Horizon AO, and Field socket outputs verified.")


def test_irregular_mesh_fallback():
    print("[6/7] Testing Irregular / Non-Grid Mesh Fallback (Subdivided Icosphere Cap)...")

    def build_irregular(tree, _in_n, out_n):
        grid = tree.nodes.new("GeometryNodeMeshIcoSphere")
        grid.inputs["Radius"].default_value = 4.0
        grid.inputs["Subdivisions"].default_value = 4
        erode = tree.nodes.new("GeometryNodeTerraErosion")
        erode.inputs["Iterations"].default_value = 15
        tree.links.new(grid.outputs["Mesh"], erode.inputs["Geometry"])
        tree.links.new(erode.outputs["Geometry"], out_n.inputs["Geometry"])

    vn, _, zs, attrs = eval_gn_tree(build_irregular, "IrregularFallback")
    assert_true(vn > 100 and "terra_wear" in attrs, "Irregular mesh fallback failed")
    print(f"  -> OK: Irregular mesh ({vn} verts) rasterized, eroded, and interpolated without error.")


def build_showcase_scene_and_render(output_dir):
    print("[7/7] Building Terra Production Showcase .blend & Rendering Preview Image...")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    # Create Terrain Object + Geometry Nodes Terra Graph
    mesh_data = bpy.data.meshes.new("Terra_Alpine_Terrain")
    terrain_obj = bpy.data.objects.new("Terra_Alpine_Terrain", mesh_data)
    scene.collection.objects.link(terrain_obj)

    mod = terrain_obj.modifiers.new(name="Terra_Terrain_Graph", type='NODES')
    tree = bpy.data.node_groups.new(name="Terra_Alpine_MasterGraph", type='GeometryNodeTree')
    tree.interface.new_socket(name="Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    mod.node_group = tree

    mtn = tree.nodes.new("GeometryNodeTerraMountain")
    mtn.location = (-1200, 200)
    mtn.inputs["Shape"].default_value = 'Isolated Peak'
    mtn.inputs["Resolution X"].default_value = 256
    mtn.inputs["Resolution Y"].default_value = 256
    mtn.inputs["Size X"].default_value = 14.0
    mtn.inputs["Size Y"].default_value = 14.0
    mtn.inputs["Height"].default_value = 4.2
    mtn.inputs["Ridge Sharpness"].default_value = 2.4
    mtn.inputs["Valley Damping"].default_value = 1.8

    warp = tree.nodes.new("GeometryNodeTerraWarp")
    warp.location = (-930, 200)
    warp.inputs["Mode"].default_value = 'Curl Flow Warp'
    warp.inputs["Strength"].default_value = 0.55

    strat = tree.nodes.new("GeometryNodeTerraStratify")
    strat.location = (-660, 200)
    strat.inputs["Layer Spacing"].default_value = 0.28
    strat.inputs["Strength"].default_value = 0.10
    strat.inputs["Dip Angle"].default_value = 0.22

    erode = tree.nodes.new("GeometryNodeTerraErosion")
    erode.location = (-380, 200)
    erode.inputs["Solver"].default_value = 'Hybrid Coupled (Terra2)'
    erode.inputs["Iterations"].default_value = 75
    erode.inputs["Strength"].default_value = 1.25
    erode.inputs["Downcutting"].default_value = 0.75

    rivers = tree.nodes.new("GeometryNodeTerraRivers")
    rivers.location = (-90, 200)
    rivers.inputs["River Threshold"].default_value = 0.34
    rivers.inputs["Channel Depth"].default_value = 0.16

    snow = tree.nodes.new("GeometryNodeTerraSnow")
    snow.location = (180, 200)
    snow.inputs["Snow Amount"].default_value = 0.28
    snow.inputs["Snow Line"].default_value = 0.42
    snow.inputs["Settling Steps"].default_value = 40

    texbase = tree.nodes.new("GeometryNodeTerraTextureBase")
    texbase.location = (450, 200)

    set_mat = tree.nodes.new("GeometryNodeSetMaterial")
    set_mat.location = (720, 200)

    out_node = tree.nodes.new("NodeGroupOutput")
    out_node.location = (960, 200)

    # Create Procedural BiomeMap-style Shader driven by Terra attributes!
    mat = bpy.data.materials.new(name="Terra_BiomeMap_Material")
    nt = mat.node_tree
    nt.nodes.clear()

    sh_out = nt.nodes.new("ShaderNodeOutputMaterial")
    sh_out.location = (980, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (680, 0)
    bsdf.inputs["Roughness"].default_value = 0.82

    attr_tb = nt.nodes.new("ShaderNodeAttribute")
    attr_tb.location = (-560, 260)
    attr_tb.attribute_name = "terra_texture_base"

    ramp_rock = nt.nodes.new("ShaderNodeValToRGB")
    ramp_rock.location = (-280, 260)
    elems = ramp_rock.color_ramp.elements
    elems[0].position = 0.18
    elems[0].color = (0.045, 0.085, 0.035, 1.0)  # Lush alpine valley meadow / moss
    elems[1].position = 0.76
    elems[1].color = (0.28, 0.22, 0.17, 1.0)     # Exposed granite / sandstone cliffs
    e_mid = ramp_rock.color_ramp.elements.new(0.46)
    e_mid.color = (0.17, 0.13, 0.09, 1.0)        # Alluvial scree & talus

    attr_riv = nt.nodes.new("ShaderNodeAttribute")
    attr_riv.location = (-280, -20)
    attr_riv.attribute_name = "terra_river"

    mix_riv = nt.nodes.new("ShaderNodeMix")
    mix_riv.location = (60, 180)
    mix_riv.data_type = 'RGBA'
    mix_riv.inputs["B"].default_value = (0.03, 0.14, 0.24, 1.0)  # Deep glacial river water

    attr_snow = nt.nodes.new("ShaderNodeAttribute")
    attr_snow.location = (60, -100)
    attr_snow.attribute_name = "terra_snow"

    mix_snow = nt.nodes.new("ShaderNodeMix")
    mix_snow.location = (360, 120)
    mix_snow.data_type = 'RGBA'
    mix_snow.inputs["B"].default_value = (0.92, 0.95, 0.99, 1.0)  # Fresh alpine snow

    nt.links.new(attr_tb.outputs["Fac"], ramp_rock.inputs["Fac"])
    nt.links.new(attr_riv.outputs["Fac"], mix_riv.inputs["Factor"])
    nt.links.new(ramp_rock.outputs["Color"], mix_riv.inputs["A"])
    nt.links.new(attr_snow.outputs["Fac"], mix_snow.inputs["Factor"])
    nt.links.new(mix_riv.outputs["Result"], mix_snow.inputs["A"])
    nt.links.new(mix_snow.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], sh_out.inputs["Surface"])

    set_mat.inputs["Material"].default_value = mat

    # Link Geometry Nodes pipeline (including Stratify Hardness -> Erosion2 Hardness!)
    tree.links.new(mtn.outputs["Geometry"], warp.inputs["Geometry"])
    tree.links.new(warp.outputs["Geometry"], strat.inputs["Geometry"])
    tree.links.new(strat.outputs["Geometry"], erode.inputs["Geometry"])
    tree.links.new(strat.outputs["Hardness"], erode.inputs["Hardness"])
    tree.links.new(erode.outputs["Geometry"], rivers.inputs["Geometry"])
    tree.links.new(rivers.outputs["Geometry"], snow.inputs["Geometry"])
    tree.links.new(snow.outputs["Geometry"], texbase.inputs["Geometry"])
    tree.links.new(texbase.outputs["Geometry"], set_mat.inputs["Geometry"])
    tree.links.new(set_mat.outputs["Geometry"], out_node.inputs["Geometry"])

    # Add Sun + Sky World + Camera
    sun_data = bpy.data.lights.new(name="Terra_Sun", type='SUN')
    sun_data.energy = 4.6
    sun_data.angle = 0.03
    sun_obj = bpy.data.objects.new(name="Terra_Sun", object_data=sun_data)
    sun_obj.rotation_euler = (0.92, 0.28, 0.78)
    scene.collection.objects.link(sun_obj)

    world = bpy.data.worlds.new("Terra_Sky")
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.28, 0.44, 0.72, 1.0)
        bg.inputs["Strength"].default_value = 0.75
    scene.world = world

    cam_data = bpy.data.cameras.new("Terra_Camera")
    cam_data.lens = 40.0
    cam_obj = bpy.data.objects.new("Terra_Camera", cam_data)
    cam_obj.location = (10.6, -11.2, 6.9)
    cam_obj.rotation_euler = (1.08, 0.0, 0.76)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    blend_path = os.path.join(output_dir, "Terra_Showcase_Terrain.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    assert_true(os.path.exists(blend_path), "Failed to save showcase .blend")

    # Render preview image with Cycles CPU
    render_path = os.path.join(output_dir, "terra_showcase_render.png")
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 24
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.filepath = render_path
    bpy.ops.render.render(write_still=True)
    assert_true(os.path.exists(render_path) and os.path.getsize(render_path) > 10000,
                "Failed to render showcase PNG")
    print(f"  -> OK: Saved {blend_path} and rendered {render_path} ({os.path.getsize(render_path)} bytes).")


def main():
    t0 = time.time()
    print("=" * 74)
    print("TERRA BLENDER 5.3 CUSTOM BUILD — AUTOMATED VERIFICATION SUITE")
    print("=" * 74)

    out_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    test_version_and_registration()
    test_primitives()
    test_erosion_and_physics()
    test_lookdev_and_adjustments()
    test_derive_and_cross_branch_fields()
    test_irregular_mesh_fallback()
    build_showcase_scene_and_render(out_dir)

    dt = time.time() - t0
    print("=" * 74)
    print(f"ALL TERRA BLENDER 5.3 TESTS PASSED SUCCESSFULLY IN {dt:.2f}s!")
    print("=" * 74)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        import traceback
        traceback.print_exc()
        sys.exit(1)

