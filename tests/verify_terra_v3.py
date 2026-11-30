import sys
import bpy


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def create_gn_obj(name):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mod = obj.modifiers.new(name="TerraGN", type="NODES")
    ng = bpy.data.node_groups.new(name + "_NG", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    mod.node_group = ng
    out_node = ng.nodes.new("NodeGroupOutput")
    out_node.location = (600, 0)
    return obj, ng, out_node


def eval_mesh(obj):
    deps = bpy.context.evaluated_depsgraph_get()
    return obj.evaluated_get(deps).to_mesh()


def test_high_res_1024():
    print("[TEST 1] High-res 1024x1024 Mountain -> Erosion2 -> BiomeMap (no 256x256 downsampling)...")
    clear_scene()
    obj, ng, out_node = create_gn_obj("HighResTerrain")

    m = ng.nodes.new("GeometryNodeTerraMountain")
    m.inputs["Resolution X"].default_value = 1024
    m.inputs["Resolution Y"].default_value = 1024
    m.inputs["Size X"].default_value = 10.0
    m.inputs["Size Y"].default_value = 10.0
    m.inputs["Height"].default_value = 3.0

    er = ng.nodes.new("GeometryNodeTerraErosion")
    er.inputs["Iterations"].default_value = 10

    sm = ng.nodes.new("GeometryNodeTerraBiomeMap")
    sm.inputs["Biome"].default_value = "Alpine Rock & Snow"

    ng.links.new(m.outputs["Geometry"], er.inputs["Geometry"])
    ng.links.new(er.outputs["Geometry"], sm.inputs["Geometry"])
    ng.links.new(sm.outputs["Geometry"], out_node.inputs["Geometry"])

    me = eval_mesh(obj)
    assert len(me.vertices) == 1024 * 1024, f"Expected 1048576 verts, got {len(me.vertices)}"
    assert me.polygons[0].use_smooth, "Expected smooth shading on 1024x1024 terrain"

    # Check that adjacent vertices in a 4x4 block are NOT collinear (which would indicate 256x256 bilinear upsampling!)
    # In a 1024x1024 X-major grid, row stride = 1024. Take a mid-slope strip and check second differences.
    non_linear_count = 0
    for ix in range(400, 420):
        z0 = me.vertices[ix * 1024 + 500].co.z
        z1 = me.vertices[ix * 1024 + 501].co.z
        z2 = me.vertices[ix * 1024 + 502].co.z
        d2 = abs(z2 - 2.0 * z1 + z0)
        if d2 > 1e-6:
            non_linear_count += 1
    assert non_linear_count > 5, f"Expected true 1024x1024 detail, got non_linear_count={non_linear_count}"
    assert "terra_color" in me.attributes, "Expected 'terra_color' attribute from Terra BiomeMap"
    print(f"  [OK] 1024x1024 preserved ({len(me.vertices)} verts, smooth=True, non_linear={non_linear_count}, terra_color=True)")


def test_primitive_offset():
    print("[TEST 2] Primitive Offset X / Offset Y...")
    clear_scene()
    obj, ng, out_node = create_gn_obj("OffsetMountain")
    m = ng.nodes.new("GeometryNodeTerraMountain")
    m.inputs["Resolution X"].default_value = 128
    m.inputs["Resolution Y"].default_value = 128
    m.inputs["Size X"].default_value = 10.0
    m.inputs["Size Y"].default_value = 10.0
    m.inputs["Offset X"].default_value = 2.5
    m.inputs["Offset Y"].default_value = -2.0
    m.inputs["Bulk"].default_value = 0.6
    ng.links.new(m.outputs["Geometry"], out_node.inputs["Geometry"])

    me = eval_mesh(obj)
    best_v = max(me.vertices, key=lambda v: v.co.z)
    assert abs(best_v.co.x - 2.5) < 1.5 and abs(best_v.co.y - (-2.0)) < 1.5, (
        f"Peak at ({best_v.co.x:.2f}, {best_v.co.y:.2f}) not near (2.5, -2.0)"
    )
    print(f"  [OK] Shifted Mountain peak at ({best_v.co.x:.2f}, {best_v.co.y:.2f}, z={best_v.co.z:.2f})")


def test_scatter_river_avoidance():
    print("[TEST 3] Terrain Scatter river/water avoidance & masks...")
    clear_scene()
    obj, ng, out_node = create_gn_obj("RiverScatter")

    m = ng.nodes.new("GeometryNodeTerraMountain")
    m.inputs["Resolution X"].default_value = 128
    m.inputs["Resolution Y"].default_value = 128
    m.inputs["Shape"].default_value = "Continuous Landscape"

    riv = ng.nodes.new("GeometryNodeTerraRivers")

    tree = ng.nodes.new("GeometryNodeTerraTreeGenerator")
    sc = ng.nodes.new("GeometryNodeTerraTerrainScatter")
    sc.inputs["Join Terrain"].default_value = True
    sc.inputs["Count"].default_value = 300
    sc.inputs["Max Slope"].default_value = 1.4
    sc.inputs["Avoid Water & Rivers"].default_value = 1.0
    sc.inputs["Random Density"].default_value = 0.9

    ng.links.new(m.outputs["Geometry"], riv.inputs["Geometry"])
    ng.links.new(riv.outputs["Geometry"], sc.inputs["Terrain"])
    ng.links.new(tree.outputs["Geometry"], sc.inputs["Instance"])
    ng.links.new(riv.outputs["River Mask"], sc.inputs["Exclude Mask"])
    ng.links.new(sc.outputs["Geometry"], out_node.inputs["Geometry"])

    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(deps)
    me = eval_obj.to_mesh()
    assert "terra_scatter_mask" in me.attributes, "Missing terra_scatter_mask attribute"
    assert "terra_river" in me.attributes, "Missing terra_river attribute"

    # Verify terra_scatter_mask is 0 where terra_river > 0.25
    riv_attr = me.attributes["terra_river"].data
    scat_attr = me.attributes["terra_scatter_mask"].data
    violations = sum(1 for r, s in zip(riv_attr, scat_attr) if r.value > 0.25 and s.value > 0.05)
    assert violations == 0, f"Found {violations} river cells with non-zero scatter mask!"
    print(f"  [OK] River avoidance verified (0 violations across {len(me.vertices)} cells)")


def test_new_nodes():
    print("[TEST 4] New Terra Nodes (Volcano, Island, Glacier, Karst, Swirl, BiomeMap)...")
    nodes_to_check = [
        ("GeometryNodeTerraVolcano", "terra_lava"),
        ("GeometryNodeTerraIsland", "terra_land"),
        ("GeometryNodeTerraBiomeMap", "terra_color"),
    ]
    for node_id, attr_name in nodes_to_check:
        clear_scene()
        obj, ng, out_node = create_gn_obj(node_id)
        if node_id == "GeometryNodeTerraBiomeMap":
            m = ng.nodes.new("GeometryNodeTerraMountain")
            m.inputs["Resolution X"].default_value = 64
            m.inputs["Resolution Y"].default_value = 64
            n = ng.nodes.new(node_id)
            ng.links.new(m.outputs["Geometry"], n.inputs["Geometry"])
            ng.links.new(n.outputs["Geometry"], out_node.inputs["Geometry"])
        else:
            n = ng.nodes.new(node_id)
            n.inputs["Resolution X"].default_value = 64
            n.inputs["Resolution Y"].default_value = 64
            ng.links.new(n.outputs["Geometry"], out_node.inputs["Geometry"])
        me = eval_mesh(obj)
        assert len(me.vertices) == 64 * 64
        assert attr_name in me.attributes, f"Missing {attr_name} on {node_id}"
        print(f"  [OK] {node_id}: verts={len(me.vertices)}, attr '{attr_name}'=True")

    for node_id, attr_name in [
        ("GeometryNodeTerraGlacier", "terra_ice"),
        ("GeometryNodeTerraKarst", "terra_sinkhole"),
        ("GeometryNodeTerraSwirl", None),
    ]:
        clear_scene()
        obj, ng, out_node = create_gn_obj(node_id)
        m = ng.nodes.new("GeometryNodeTerraMountain")
        m.inputs["Resolution X"].default_value = 64
        m.inputs["Resolution Y"].default_value = 64
        n = ng.nodes.new(node_id)
        ng.links.new(m.outputs["Geometry"], n.inputs["Geometry"])
        ng.links.new(n.outputs["Geometry"], out_node.inputs["Geometry"])
        me = eval_mesh(obj)
        assert len(me.vertices) == 64 * 64
        if attr_name:
            assert attr_name in me.attributes, f"Missing {attr_name} on {node_id}"
        print(f"  [OK] {node_id}: verts={len(me.vertices)}, attr '{attr_name}'={bool(attr_name)}")


if __name__ == "__main__":
    print("=" * 70)
    print("TERRA BLENDER 5.3 — V3 VERIFICATION SUITE")
    print("=" * 70)
    test_high_res_1024()
    test_primitive_offset()
    test_scatter_river_avoidance()
    test_new_nodes()
    print("=" * 70)
    print("ALL V3 TESTS PASSED 100%!")
    print("=" * 70)
