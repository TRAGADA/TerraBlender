# SPDX-FileCopyrightText: 2026 Blender Authors
# SPDX-License-Identifier: GPL-2.0-or-later

import sys
import bpy

print("\n" + "=" * 70)
print("VERIFYING TERRA NODES V2.2 (27 NODES + ANTI-ALIAS + VERTICAL SCATTER)")
print("=" * 70)

EXPECTED_NODES = [
    # 1. Primitives (7)
    ("GeometryNodeTerraMountain", "Terra Mountain"),
    ("GeometryNodeTerraPlates", "Terra Tectonic Plates"),
    ("GeometryNodeTerraDunes", "Terra Dunes"),
    ("GeometryNodeTerraCanyon", "Terra Canyon"),
    ("GeometryNodeTerraCrater", "Terra Crater"),
    ("GeometryNodeTerraVoronoi", "Terra Voronoi"),
    ("GeometryNodeTerraFBM", "Terra fBm Noise"),
    # 2. Simulation & Erosion (5)
    ("GeometryNodeTerraErosion", "Terra Erosion2"),
    ("GeometryNodeTerraThermal", "Terra Thermal"),
    ("GeometryNodeTerraRivers", "Terra Rivers"),
    ("GeometryNodeTerraSnow", "Terra Snow"),
    ("GeometryNodeTerraCoast", "Terra Coast"),
    # 3. LookDev (4)
    ("GeometryNodeTerraTerrace", "Terra Terrace"),
    ("GeometryNodeTerraStratify", "Terra Stratify"),
    ("GeometryNodeTerraAlluvium", "Terra Alluvium"),
    ("GeometryNodeTerraFold", "Terra Fold"),
    # 4. Adjustments (3)
    ("GeometryNodeTerraCombine", "Terra Combine"),
    ("GeometryNodeTerraWarp", "Terra Warp"),
    ("GeometryNodeTerraFilter", "Terra Filter"),
    # 5. Derive (3)
    ("GeometryNodeTerraSlope", "Terra Slope & Altitude"),
    ("GeometryNodeTerraCurvature", "Terra Curvature & Protrusion"),
    ("GeometryNodeTerraTextureBase", "Terra TextureBase & Soil"),
    # 6. Scatter & HF Details (5)
    ("GeometryNodeTerraRockGenerator", "Terra Rock Generator"),
    ("GeometryNodeTerraTreeGenerator", "Terra Tree Generator"),
    ("GeometryNodeTerraBushGenerator", "Terra Bush & Grass"),
    ("GeometryNodeTerraTerrainScatter", "Terra Scatter"),
    ("GeometryNodeTerraMicroDetails", "Terra Micro Details"),
]

group = bpy.data.node_groups.new(name="VerifyTerraV2", type="GeometryNodeTree")

success_count = 0
failed_nodes = []

for node_type, expected_label in EXPECTED_NODES:
    try:
        node = group.nodes.new(type=node_type)
        print(f"  [OK] {node_type:32} | UI: '{node.bl_label}' | in: {len(node.inputs):2} | out: {len(node.outputs):2}")
        success_count += 1
    except Exception as e:
        print(f"  [FAIL] {node_type:30} -> {e}")
        failed_nodes.append((node_type, str(e)))

print("=" * 70)
print(f"TOTAL VERIFIED: {success_count}/{len(EXPECTED_NODES)} NODES PASSED")
print("=" * 70)

if failed_nodes:
    sys.exit(1)


def eval_single_generator(node_type, expected_attr, style_val=None):
    t = bpy.data.node_groups.new(name=f"Test_{node_type}_{style_val}", type="GeometryNodeTree")
    t.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n = t.nodes.new(node_type)
    if style_val is not None:
        n.inputs["Style"].default_value = style_val
    o = t.nodes.new("NodeGroupOutput")
    t.links.new(n.outputs[0], o.inputs[0])

    bpy.ops.mesh.primitive_plane_add()
    obj = bpy.context.active_object
    mod = obj.modifiers.new(name="GN", type="NODES")
    mod.node_group = t

    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(deps)
    mesh = eval_obj.to_mesh()
    invalid = mesh.validate(verbose=True)
    has_attr = expected_attr in mesh.attributes
    print(
        f"  [GEN] {node_type:30} ({style_val or 'default':6}) | verts={len(mesh.vertices):5} edges={len(mesh.edges):5} "
        f"polys={len(mesh.polygons):5} | valid={not invalid} | attr '{expected_attr}'={has_attr}"
    )
    ok = (not invalid) and len(mesh.vertices) > 0 and len(mesh.edges) > 0 and len(mesh.polygons) > 0 and has_attr
    eval_obj.to_mesh_clear()
    if not ok:
        raise RuntimeError(f"Generator validation failed for {node_type}")


try:
    print("\n[TEST 1] Validating Rock, Tree (Pine/Spruce/Snag), Bush, Voronoi, fBm...")
    eval_single_generator("GeometryNodeTerraRockGenerator", "terra_rock_edge")
    eval_single_generator("GeometryNodeTerraTreeGenerator", "terra_tree_part", "Mountain Pine")
    eval_single_generator("GeometryNodeTerraTreeGenerator", "terra_tree_part", "Alpine Spruce")
    eval_single_generator("GeometryNodeTerraTreeGenerator", "terra_tree_part", "Dead Snag")
    eval_single_generator("GeometryNodeTerraBushGenerator", "terra_foliage_part")
    eval_single_generator("GeometryNodeTerraVoronoi", "terra_voronoi_edge")
    eval_single_generator("GeometryNodeTerraFBM", "terra_ridge")

    print("\n[TEST 2] Testing MicroDetails Nyquist anti-aliasing at high frequency (128) & Fold...")
    bpy.ops.mesh.primitive_plane_add()
    p_micro = bpy.context.active_object
    mod_m = p_micro.modifiers.new(name="MicroTest", type="NODES")
    t_micro = bpy.data.node_groups.new(name="MicroTestTree", type="GeometryNodeTree")
    t_micro.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    nm_m = t_micro.nodes.new("GeometryNodeTerraMountain")
    nm_f = t_micro.nodes.new("GeometryNodeTerraFold")
    nm_d = t_micro.nodes.new("GeometryNodeTerraMicroDetails")
    nm_o = t_micro.nodes.new("NodeGroupOutput")
    nm_d.inputs["Frequency"].default_value = 128.0
    nm_d.inputs["Strength"].default_value = 0.05
    t_micro.links.new(nm_m.outputs["Geometry"], nm_f.inputs["Geometry"])
    t_micro.links.new(nm_f.outputs["Geometry"], nm_d.inputs["Geometry"])
    t_micro.links.new(nm_d.outputs["Geometry"], nm_o.inputs["Geometry"])
    mod_m.node_group = t_micro

    deps = bpy.context.evaluated_depsgraph_get()
    eo_m = p_micro.evaluated_get(deps)
    mesh_m = eo_m.to_mesh()
    assert not mesh_m.validate(verbose=True)
    assert "terra_fold" in mesh_m.attributes
    assert "terra_micro_detail" in mesh_m.attributes
    zs = [v.co.z for v in mesh_m.vertices]
    assert all(abs(z) < 250.0 for z in zs), "MicroDetails produced spike!"
    eo_m.to_mesh_clear()
    print(f"  [OK] Fold + MicroDetails(freq=128) smooth & bounded: z_min={min(zs):.3f}, z_max={max(zs):.3f}")

    print("\n[TEST 3] Testing TerrainScatter: Base Mesh included + Vertical Tree orientation...")
    bpy.ops.mesh.primitive_plane_add()
    p_scat = bpy.context.active_object
    mod_s = p_scat.modifiers.new(name="ScatterTest", type="NODES")
    t_scat = bpy.data.node_groups.new(name="ScatterTestTree", type="GeometryNodeTree")
    t_scat.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ns_m = t_scat.nodes.new("GeometryNodeTerraMountain")
    ns_t = t_scat.nodes.new("GeometryNodeTerraTreeGenerator")
    ns_s = t_scat.nodes.new("GeometryNodeTerraTerrainScatter")
    ns_o = t_scat.nodes.new("NodeGroupOutput")
    ns_s.inputs["Count"].default_value = 80
    ns_s.inputs["Random Tilt"].default_value = 0.0  # Pure vertical check
    # Direct link: Mountain -> Scatter -> Output (NO manual Join Geometry!)
    t_scat.links.new(ns_m.outputs["Geometry"], ns_s.inputs["Terrain"])
    t_scat.links.new(ns_t.outputs["Geometry"], ns_s.inputs["Instance"])
    t_scat.links.new(ns_s.outputs["Geometry"], ns_o.inputs["Geometry"])
    mod_s.node_group = t_scat

    deps = bpy.context.evaluated_depsgraph_get()
    eo_s = p_scat.evaluated_get(deps)
    # 1. Check base mesh is present directly via to_mesh()
    base_mesh = eo_s.to_mesh()
    assert len(base_mesh.vertices) == 65536, f"Expected base terrain 65536 verts, got {len(base_mesh.vertices)}"
    eo_s.to_mesh_clear()

    # 2. Check instances are vertical (world Z up-vector > 0.999)
    inst_count = 0
    for inst in deps.object_instances:
        if inst.is_instance and inst.parent == eo_s:
            up_z = inst.matrix_world.to_3x3().col[2].normalized().z
            assert up_z > 0.999, f"Tree instance not vertical! up_z={up_z}"
            inst_count += 1
    assert inst_count > 0, "No tree instances emitted!"
    print(f"  [OK] Base terrain (65536 verts) + {inst_count} vertical tree instances emitted directly!")

except Exception as e:
    print(f"  [ERROR] V2.2 verification failed: {e}")
    sys.exit(1)

print("\nALL V2.2 TESTS COMPLETED WITH 100% SUCCESS.")
sys.exit(0)
