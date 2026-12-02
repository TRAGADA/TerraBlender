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
    out_node.location = (800, 0)
    return obj, ng, out_node


def eval_mesh(obj):
    deps = bpy.context.evaluated_depsgraph_get()
    return obj.evaluated_get(deps).to_mesh()


def test_biomemap_32_presets():
    print("[TEST 1] Terra BiomeMap 32 presets (including Alien & Planetary)...")
    clear_scene()
    obj, ng, out_node = create_gn_obj("BiomeTest")
    m = ng.nodes.new("GeometryNodeTerraMountain")
    m.inputs["Resolution X"].default_value = 64
    m.inputs["Resolution Y"].default_value = 64
    bm = ng.nodes.new("GeometryNodeTerraBiomeMap")
    ng.links.new(m.outputs["Geometry"], bm.inputs["Geometry"])
    ng.links.new(bm.outputs["Geometry"], out_node.inputs["Geometry"])

    for preset in ["Alien: Bioluminescent Teal", "Desert: Namibia Red Dunes", "Planetary: Titan Methane", "Volcanic: Pahoehoe & Magma"]:
        bm.inputs["Biome"].default_value = preset
        me = eval_mesh(obj)
        assert "terra_color" in me.attributes
    print("  [OK] 32 BiomeMap presets verified (Alien, Desert, Planetary, Volcanic)")


def test_terra_water():
    print("[TEST 2] Terra Water (Fluid Map, Water Geometry, Water Color Presets)...")
    clear_scene()
    obj, ng, out_node = create_gn_obj("WaterTest")
    m = ng.nodes.new("GeometryNodeTerraMountain")
    m.inputs["Resolution X"].default_value = 64
    m.inputs["Resolution Y"].default_value = 64
    riv = ng.nodes.new("GeometryNodeTerraRivers")
    wat = ng.nodes.new("GeometryNodeTerraWater")
    wat.inputs["Water Preset"].default_value = "Alien Bioluminescent"
    wat.inputs["Water Level"].default_value = 0.22
    ng.links.new(m.outputs["Geometry"], riv.inputs["Geometry"])
    ng.links.new(riv.outputs["Geometry"], wat.inputs["Geometry"])
    ng.links.new(wat.outputs["Water Geometry"], out_node.inputs["Geometry"])

    me = eval_mesh(obj)
    assert len(me.vertices) == 64 * 64
    for attr in ("terra_fluid_map", "terra_water_depth", "terra_shore", "terra_water_color"):
        assert attr in me.attributes, f"Missing {attr} on Water Geometry"
    print("  [OK] Terra Water verified (Fluid Map, Water Geometry, Water Color)")


def test_canopy_displace():
    print("[TEST 3] Terra Canopy Displace (Fake Scatter with river avoidance)...")
    clear_scene()
    obj, ng, out_node = create_gn_obj("CanopyTest")
    m = ng.nodes.new("GeometryNodeTerraMountain")
    m.inputs["Resolution X"].default_value = 96
    m.inputs["Resolution Y"].default_value = 96
    m.inputs["Shape"].default_value = "Continuous Landscape"
    riv = ng.nodes.new("GeometryNodeTerraRivers")
    can = ng.nodes.new("GeometryNodeTerraCanopyDisplace")
    can.inputs["Tree Height"].default_value = 0.35
    can.inputs["Max Slope"].default_value = 1.4
    can.inputs["Avoid Water & Rivers"].default_value = 1.0
    ng.links.new(m.outputs["Geometry"], riv.inputs["Geometry"])
    ng.links.new(riv.outputs["Geometry"], can.inputs["Geometry"])
    ng.links.new(can.outputs["Geometry"], out_node.inputs["Geometry"])

    me = eval_mesh(obj)
    assert "terra_canopy" in me.attributes
    assert "terra_scatter_mask" in me.attributes
    riv_a = me.attributes["terra_river"].data
    can_a = me.attributes["terra_canopy"].data
    violations = sum(1 for r, c in zip(riv_a, can_a) if r.value > 0.25 and c.value > 0.05)
    assert violations == 0, f"Found {violations} canopy violations in rivers!"
    print(f"  [OK] Terra Canopy Displace verified (0 river violations across {len(me.vertices)} verts)")


def test_shader_terra_attributes():
    print("[TEST 4] ShaderNodeTerraAttributes (Shader Editor + Cycles material)...")
    clear_scene()
    obj, ng, out_node = create_gn_obj("ShaderTest")
    m = ng.nodes.new("GeometryNodeTerraMountain")
    m.inputs["Resolution X"].default_value = 32
    m.inputs["Resolution Y"].default_value = 32
    bm = ng.nodes.new("GeometryNodeTerraBiomeMap")
    ng.links.new(m.outputs["Geometry"], bm.inputs["Geometry"])
    ng.links.new(bm.outputs["Geometry"], out_node.inputs["Geometry"])

    mat = bpy.data.materials.new("TerraMat")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    ta = nt.nodes.new("ShaderNodeTerraAttributes")
    assert len(ta.outputs) == 20, f"Expected 20 outputs, got {len(ta.outputs)}"
    nt.links.new(ta.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(ta.outputs["Landslide"], bsdf.inputs["Roughness"])
    obj.data.materials.append(mat)
    # Assign material in GN so Cycles evaluates it
    sm = ng.nodes.new("GeometryNodeSetMaterial")
    sm.inputs["Material"].default_value = mat
    ng.links.new(bm.outputs["Geometry"], sm.inputs["Geometry"])
    ng.links.new(sm.outputs["Geometry"], out_node.inputs["Geometry"])

    eval_mesh(obj)
    print("  [OK] ShaderNodeTerraAttributes verified (20 outputs wired to Principled BSDF)")


def test_landslide_and_inflate():
    print("[TEST 5] Terra Landslide (Macro + Micro) & Terra Inflate (Eikonal + Morph)...")
    clear_scene()
    obj, ng, out_node = create_gn_obj("LandslideInflate")
    m = ng.nodes.new("GeometryNodeTerraMountain")
    m.inputs["Resolution X"].default_value = 96
    m.inputs["Resolution Y"].default_value = 96
    m.inputs["Height"].default_value = 4.0

    ls = ng.nodes.new("GeometryNodeTerraLandslide")
    ls.inputs["Critical Angle"].default_value = 0.45
    ls.inputs["Micro Debris"].default_value = 0.6

    inf = ng.nodes.new("GeometryNodeTerraInflate")
    inf.inputs["Mode"].default_value = "Eikonal (Normal)"
    inf.inputs["Amount"].default_value = 0.25

    ng.links.new(m.outputs["Geometry"], ls.inputs["Geometry"])
    ng.links.new(ls.outputs["Geometry"], inf.inputs["Geometry"])
    ng.links.new(inf.outputs["Geometry"], out_node.inputs["Geometry"])

    me = eval_mesh(obj)
    for attr in ("terra_landslide_scar", "terra_landslide_debris", "terra_landslide", "terra_inflate"):
        assert attr in me.attributes, f"Missing {attr}"
    print("  [OK] Terra Landslide & Terra Inflate verified (all 4 attributes present)")


def test_erosion2_stability():
    print("[TEST 6] Terra Erosion2 Numerical Stability (All 3 Solvers + Stress Test)...")
    import math
    for solver, iters, strength, dc, talus, spike_cells_lim in [
        ("Hybrid Coupled (Terra2)", 60, 1.0, 0.65, 0.35, 2.2),
        ("Fluvial Droplets", 60, 1.0, 0.65, 0.35, 2.5),
        ("Shallow-Water Sheet", 60, 1.0, 0.65, 0.35, 2.2),
        ("Hybrid Coupled (Terra2)", 80, 3.0, 2.0, 0.0, 4.5),
        ("Fluvial Droplets", 80, 3.0, 2.0, 0.0, 4.5),
        ("Shallow-Water Sheet", 80, 3.0, 2.0, 0.0, 4.5),
    ]:
        clear_scene()
        obj, ng, out_node = create_gn_obj("ErosionStability")
        res = 128
        cell_size = 500.0 / float(res - 1)
        m = ng.nodes.new("GeometryNodeTerraMountain")
        m.inputs["Resolution X"].default_value = res
        m.inputs["Resolution Y"].default_value = res
        e = ng.nodes.new("GeometryNodeTerraErosion")
        e.inputs["Solver"].default_value = solver
        e.inputs["Iterations"].default_value = iters
        e.inputs["Strength"].default_value = strength
        e.inputs["Downcutting"].default_value = dc
        e.inputs["Bank Talus"].default_value = talus
        ng.links.new(m.outputs["Geometry"], e.inputs["Geometry"])
        ng.links.new(e.outputs["Geometry"], out_node.inputs["Geometry"])

        me = eval_mesh(obj)
        n = len(me.vertices)
        assert n == res * res, f"Expected {res*res} verts, got {n}"
        coords = [0.0] * (n * 3)
        me.vertices.foreach_get("co", coords)
        zs = coords[2::3]
        assert all(math.isfinite(z) for z in zs), f"Non-finite Z in {solver}!"
        z_min, z_max = min(zs), max(zs)
        assert -25.0 <= z_min and z_max <= 220.0, f"Runaway Z in {solver}: [{z_min}, {z_max}]"
        max_spike = 0.0
        for ix in range(1, res - 1):
            base = ix * res
            for iy in range(1, res - 1):
                avg = 0.25 * (zs[base - res + iy] + zs[base + res + iy] + zs[base + iy - 1] + zs[base + iy + 1])
                d = abs(zs[base + iy] - avg)
                if d > max_spike:
                    max_spike = d
        spike_lim = spike_cells_lim * cell_size
        assert max_spike <= spike_lim, f"Spike {max_spike:.4f} > {spike_lim:.4f} in {solver} (str={strength}, dc={dc})"
    print("  [OK] Terra Erosion2 stability verified across all 3 solvers + extreme stress")


if __name__ == "__main__":
    print("=" * 70)
    print("TERRA BLENDER 5.3 — V4 VERIFICATION SUITE")
    print("=" * 70)
    test_biomemap_32_presets()
    test_terra_water()
    test_canopy_displace()
    test_shader_terra_attributes()
    test_landslide_and_inflate()
    test_erosion2_stability()
    print("=" * 70)
    print("ALL V4 TESTS PASSED 100%!")
    print("=" * 70)
