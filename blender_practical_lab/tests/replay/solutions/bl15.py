"""BL-15（Material基礎）の解答。"""

from ..harness import Solution


def _cube(ctx):
    return ctx.obj("Cube")


def _bsdf(material):
    return material.principled()


def _value(material, name):
    return _bsdf(material).inputs[name].default_value


def _color(material):
    return tuple(round(float(v), 4) for v in _value(material, "Base Color"))


def _render_stats(ctx):
    ctx.a.render_still(write_still=False)
    image = ctx.bpy.context.scene.render_result
    stats = ctx.stub.grid_stats(image.pixels)
    return {key: round(float(value), 4) for key, value in stats.items()}


def _slot_names(obj):
    return [mat.name if mat is not None else None for mat in obj.data.materials]


def _material_by_name(ctx, name):
    for mat in ctx.bpy.data.materials:
        if mat.name == name:
            return mat
    raise KeyError(name)


def _top_face(obj):
    for i, poly in enumerate(obj.data.polygons):
        if obj.data.face_normal(poly)[2] > 0.9:
            return i
    raise KeyError("top face not found")


def _setup_material_cube(ctx):
    cube = _cube(ctx)
    ctx.a.new_material(cube, "Material")
    ctx.a.set_shading("MATERIAL")


def _setup_two_material_cube(ctx):
    _setup_material_cube(ctx)
    cube = _cube(ctx)
    ctx.a.add_material_slot(cube)
    blue = ctx.a.new_material(cube, "Practice_Blue", slot_index=1)
    ctx.a.set_base_color(blue, (0.1, 0.3, 1.0, 1.0))
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("FACE")
    top = _top_face(cube)
    ctx.a.select_faces(cube, [top])
    ctx.a.assign_faces_to_slot(cube, 1, [top])
    ctx.a.exit_edit()


def _cylinder_face_groups(obj):
    side = []
    top = []
    bottom = []
    for i, poly in enumerate(obj.data.polygons):
        nz = obj.data.face_normal(poly)[2]
        if nz > 0.7:
            top.append(i)
        elif nz < -0.7:
            bottom.append(i)
        else:
            side.append(i)
    return side, top, bottom


# BL-15-01 Materialとは ---------------------------------------------------------

def _bl15_01_solve(ctx):
    cube = _cube(ctx)
    ctx.a.select_only(cube)
    ctx.note("properties_context", ctx.a.properties_context("MATERIAL"))
    dims_before = tuple(round(float(v), 4) for v in cube.dimensions)
    mat = ctx.a.new_material(cube, "Material")
    ctx.a.set_shading("MATERIAL")
    space = ctx.a.view_space()
    ctx.note("shading_type", space.shading.type if space else None)
    ctx.note("slot_names", _slot_names(cube))
    ctx.a.set_base_color(mat, (1.0, 0.0, 0.0, 1.0))
    ctx.note("stats_red", _render_stats(ctx))
    ctx.a.set_base_color(mat, (1.0, 1.0, 1.0, 1.0))
    ctx.a.set_bsdf(mat, roughness=0.2)
    ctx.note("stats_rough_low", _render_stats(ctx))
    ctx.a.set_bsdf(mat, roughness=0.8)
    ctx.note("stats_rough_high", _render_stats(ctx))
    ctx.note("final_color", _color(mat))
    ctx.note("final_roughness", _value(mat, "Roughness"))
    ctx.note("dims_before", dims_before)
    ctx.note("dims_after", tuple(round(float(v), 4) for v in cube.dimensions))


def _bl15_01_check(ctx):
    red = ctx.evidence.get("stats_red") or {}
    low = ctx.evidence.get("stats_rough_low") or {}
    high = ctx.evidence.get("stats_rough_high") or {}
    return [
        ("マテリアルを付けた",
         ctx.evidence.get("slot_names") == ["Material"]
         and ctx.evidence.get("properties_context") == "MATERIAL", ""),
        ("ベースカラーで表面が赤くなった",
         ctx.evidence.get("shading_type") == "MATERIAL"
         and red.get("mean_r", 0) > red.get("mean_g", 0)
         and red.get("mean_r", 0) > red.get("mean_b", 0), f"{red}"),
        ("白に戻して粗さでつやが変わった",
         ctx.evidence.get("final_color") == (1.0, 1.0, 1.0, 1.0)
         and ctx.evidence.get("final_roughness") == 0.8
         and low.get("max", 0) > high.get("max", 0), ""),
        ("形は変わっていない",
         ctx.evidence.get("dims_before") == ctx.evidence.get("dims_after"),
         ""),
    ]


# BL-15-02 Material Properties --------------------------------------------------

def _bl15_02_solve(ctx):
    cube = _cube(ctx)
    old = cube.data.materials[0]
    ctx.note("properties_context", ctx.a.properties_context("MATERIAL"))
    practice = ctx.a.new_material(cube, "Practice_Red", slot_index=0)
    ctx.a.set_base_color(practice, (1.0, 0.0, 0.0, 1.0))
    ctx.note("slot_after_create", _slot_names(cube))
    ctx.note("practice_color", _color(practice))
    ctx.a.assign_material(cube, 0, old)
    ctx.note("slot_after_select", _slot_names(cube))
    ctx.note("data_material_names",
             sorted(mat.name for mat in ctx.bpy.data.materials))
    ctx.note("slot_count", len(cube.data.materials))
    ctx.note("object_slot_count", len(cube.material_slots))


def _bl15_02_check(ctx):
    return [
        ("Practice_Red を新規作成して割り当てた",
         ctx.evidence.get("slot_after_create") == ["Practice_Red"]
         and ctx.evidence.get("practice_color") == (1.0, 0.0, 0.0, 1.0), ""),
        ("既存マテリアルを参照選択した",
         ctx.evidence.get("slot_after_select") == ["Material"], ""),
        ("マテリアルはデータとして残り、スロットは1つのまま",
         ctx.evidence.get("data_material_names")
         == ["Material", "Practice_Red"]
         and ctx.evidence.get("slot_count") == 1
         and ctx.evidence.get("object_slot_count") == 1
         and ctx.evidence.get("properties_context") == "MATERIAL", ""),
    ]


# BL-15-03 Shader EditorとNode --------------------------------------------------

def _bl15_03_solve(ctx):
    cube = _cube(ctx)
    ctx.a.workspace("Shading")
    ctx.note("area_types", ctx.a.area_types())
    mat = cube.data.materials[0]
    tree = mat.node_tree
    bsdf = tree.find("BSDF_PRINCIPLED")
    output = tree.find("OUTPUT_MATERIAL")
    link = tree.link_from(output, "Surface") if output else None
    ctx.note("node_types", [node.type for node in tree.nodes])
    ctx.note("link_from", link.from_node.type if link else None)
    ctx.note("link_socket", link.from_socket if link else None)
    ctx.a.set_bsdf(mat, base_color=(0.0, 0.0, 1.0, 1.0))
    ctx.note("node_color", tuple(
        round(float(v), 4)
        for v in bsdf.inputs["Base Color"].default_value))
    ctx.note("material_color", _color(mat))
    ctx.note("stats_blue", _render_stats(ctx))


def _bl15_03_check(ctx):
    blue = ctx.evidence.get("stats_blue") or {}
    return [
        ("Shading ワークスペースでシェーダーエディターを開いた",
         "NODE_EDITOR" in (ctx.evidence.get("area_types") or [])
         and "VIEW_3D" in (ctx.evidence.get("area_types") or []), ""),
        ("BSDF からマテリアル出力へつながっている",
         ctx.evidence.get("node_types")
         == ["BSDF_PRINCIPLED", "OUTPUT_MATERIAL"]
         and ctx.evidence.get("link_from") == "BSDF_PRINCIPLED"
         and ctx.evidence.get("link_socket") == "BSDF", ""),
        ("ノードで色を変えると表示とプロパティが連動した",
         ctx.evidence.get("node_color") == (0.0, 0.0, 1.0, 1.0)
         and ctx.evidence.get("material_color") == (0.0, 0.0, 1.0, 1.0)
         and blue.get("mean_b", 0) > blue.get("mean_r", 0), ""),
    ]


# BL-15-04 Principled BSDF ------------------------------------------------------

def _bl15_04_solve(ctx):
    cube = _cube(ctx)
    ctx.a.workspace("Shading")
    mat = cube.data.materials[0]
    bsdf = _bsdf(mat)
    ctx.note("input_names", list(bsdf.inputs.keys()))
    ctx.a.set_base_color(mat, (1.0, 0.0, 0.0, 1.0))
    ctx.note("stats_red", _render_stats(ctx))
    ctx.a.set_bsdf(mat, roughness=0.0)
    ctx.note("stats_rough0", _render_stats(ctx))
    ctx.a.set_bsdf(mat, roughness=1.0)
    ctx.note("stats_rough1", _render_stats(ctx))
    ctx.a.set_bsdf(mat, metallic=1.0)
    ctx.note("stats_metal", _render_stats(ctx))
    ctx.a.set_base_color(mat, (1.0, 1.0, 1.0, 1.0))
    ctx.a.set_bsdf(mat, roughness=0.5, metallic=0.0)
    ctx.note("final_color", _color(mat))
    ctx.note("final_roughness", _value(mat, "Roughness"))
    ctx.note("final_metallic", _value(mat, "Metallic"))


def _bl15_04_check(ctx):
    inputs = ctx.evidence.get("input_names") or []
    red = ctx.evidence.get("stats_red") or {}
    rough0 = ctx.evidence.get("stats_rough0") or {}
    rough1 = ctx.evidence.get("stats_rough1") or {}
    metal = ctx.evidence.get("stats_metal") or {}
    return [
        ("主要3項目を確認した",
         all(name in inputs for name in ("Base Color", "Roughness", "Metallic")),
         f"{inputs}"),
        ("色・粗さ・メタリックを大きく変えて役割を見た",
         red.get("mean_r", 0) > red.get("mean_b", 0)
         and rough0.get("max", 0) > rough1.get("max", 0)
         and metal.get("mean_r", 0) != rough1.get("mean_r", 0), ""),
        ("穏当な値へ戻した",
         ctx.evidence.get("final_color") == (1.0, 1.0, 1.0, 1.0)
         and ctx.evidence.get("final_roughness") == 0.5
         and ctx.evidence.get("final_metallic") == 0.0, ""),
    ]


# BL-15-05 Base Color -----------------------------------------------------------

def _bl15_05_solve(ctx):
    cube = _cube(ctx)
    mat = cube.data.materials[0]
    ctx.a.set_shading("MATERIAL")
    ctx.a.set_base_color(mat, (0.1, 0.3, 1.0, 1.0))
    ctx.note("stats_blue", _render_stats(ctx))
    ctx.a.set_base_color(mat, (0.05, 0.15, 0.5, 1.0))
    ctx.note("stats_dark_blue", _render_stats(ctx))
    ctx.a.set_base_color(mat, (0.2, 0.4, 0.9, 1.0))
    ctx.a.orbit(35.0, 10.0)
    ctx.note("final_color", _color(mat))
    ctx.note("stats_final", _render_stats(ctx))


def _bl15_05_check(ctx):
    blue = ctx.evidence.get("stats_blue") or {}
    dark = ctx.evidence.get("stats_dark_blue") or {}
    final = ctx.evidence.get("stats_final") or {}
    return [
        ("ベースカラーを青にした",
         blue.get("mean_b", 0) > blue.get("mean_r", 0)
         and blue.get("mean_b", 0) > blue.get("mean_g", 0), ""),
        ("明度を下げると暗くなった",
         dark.get("mean", 9) < blue.get("mean", 0), ""),
        ("好みの色に確定し、視点を回しても青い物に見えた",
         ctx.evidence.get("final_color") == (0.2, 0.4, 0.9, 1.0)
         and final.get("mean_b", 0) > final.get("mean_r", 0), ""),
    ]


# BL-15-06 Roughness ------------------------------------------------------------

def _bl15_06_solve(ctx):
    cube = _cube(ctx)
    mat = cube.data.materials[0]
    ctx.a.set_shading("MATERIAL")
    ctx.a.set_bsdf(mat, roughness=0.0)
    ctx.note("stats_rough0", _render_stats(ctx))
    ctx.a.set_bsdf(mat, roughness=1.0)
    ctx.note("stats_rough1", _render_stats(ctx))
    ctx.a.set_bsdf(mat, roughness=0.4)
    ctx.note("final_roughness", _value(mat, "Roughness"))
    ctx.note("stats_final", _render_stats(ctx))


def _bl15_06_check(ctx):
    rough0 = ctx.evidence.get("stats_rough0") or {}
    rough1 = ctx.evidence.get("stats_rough1") or {}
    final = ctx.evidence.get("stats_final") or {}
    return [
        ("粗さ0では映り込みがくっきりした",
         rough0.get("max", 0) > rough1.get("max", 0), ""),
        ("粗さ1ではマットになった",
         rough1.get("max", 9) < rough0.get("max", 0), ""),
        ("中間の粗さ0.4に設定した",
         ctx.evidence.get("final_roughness") == 0.4
         and rough1.get("max", 0) < final.get("max", 0)
         < rough0.get("max", 0), ""),
    ]


# BL-15-07 Metallic -------------------------------------------------------------

def _bl15_07_solve(ctx):
    cube = _cube(ctx)
    mat = cube.data.materials[0]
    ctx.a.set_shading("MATERIAL")
    ctx.a.set_base_color(mat, (0.8, 0.6, 0.2, 1.0))
    ctx.a.set_bsdf(mat, metallic=1.0, roughness=0.3)
    ctx.note("stats_metal_smooth", _render_stats(ctx))
    ctx.a.set_bsdf(mat, metallic=0.0)
    ctx.note("stats_nonmetal", _render_stats(ctx))
    ctx.a.set_bsdf(mat, metallic=1.0, roughness=0.8)
    ctx.note("stats_metal_rough", _render_stats(ctx))
    ctx.note("final_metallic", _value(mat, "Metallic"))
    ctx.note("final_roughness", _value(mat, "Roughness"))
    ctx.note("final_color", _color(mat))


def _bl15_07_check(ctx):
    metal = ctx.evidence.get("stats_metal_smooth") or {}
    nonmetal = ctx.evidence.get("stats_nonmetal") or {}
    rough_metal = ctx.evidence.get("stats_metal_rough") or {}
    metal_colorfulness = metal.get("mean_r", 0) - metal.get("mean_b", 0)
    nonmetal_colorfulness = nonmetal.get("mean_r", 0) - nonmetal.get("mean_b", 0)
    return [
        ("金色＋メタリック1で色付き反射になった",
         ctx.evidence.get("final_color") == (0.8, 0.6, 0.2, 1.0)
         and metal_colorfulness > nonmetal_colorfulness,
         f"metal={metal_colorfulness:.4f} "
         f"nonmetal={nonmetal_colorfulness:.4f}"),
        ("メタリック0では色付きプラスチック寄りになった",
         metal.get("variance", 0) != nonmetal.get("variance", 0), ""),
        ("粗さで磨かれた金属と曇った金属を比べた",
         ctx.evidence.get("final_metallic") == 1.0
         and ctx.evidence.get("final_roughness") == 0.8
         and rough_metal.get("max", 9) < metal.get("max", 0), ""),
    ]


# BL-15-08 Material Slotと面への割り当て ----------------------------------------

def _bl15_08_solve(ctx):
    cube = _cube(ctx)
    ctx.a.select_only(cube)
    ctx.note("properties_context", ctx.a.properties_context("MATERIAL"))
    slot_index = ctx.a.add_material_slot(cube)
    ctx.note("slot_count_after_add", len(cube.data.materials))
    ctx.note("active_slot_after_add", cube.active_material_index)
    ctx.a.select_material_slot(cube, slot_index)
    blue = ctx.a.new_material(cube, "Practice_Blue", slot_index=slot_index)
    ctx.a.set_base_color(blue, (0.1, 0.3, 1.0, 1.0))
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("FACE")
    top = _top_face(cube)
    ctx.a.select_faces(cube, [top])
    ctx.a.assign_faces_to_slot(cube, slot_index, [top])
    ctx.a.exit_edit()
    ctx.a.set_shading("MATERIAL")
    ctx.note("slot_names", _slot_names(cube))
    ctx.note("object_slot_names",
             [slot.material.name if slot.material else None
              for slot in cube.material_slots])
    ctx.note("top_face", top)
    ctx.note("face_materials", [poly.material_index
                                for poly in cube.data.polygons])


def _bl15_08_check(ctx):
    face_materials = ctx.evidence.get("face_materials") or []
    top = ctx.evidence.get("top_face")
    return [
        ("スロットを追加した",
         ctx.evidence.get("slot_count_after_add") == 2
         and ctx.evidence.get("active_slot_after_add") == 1, ""),
        ("2つ目に青マテリアルを作った",
         ctx.evidence.get("slot_names") == ["Material", "Practice_Blue"]
         and ctx.evidence.get("object_slot_names")
         == ["Material", "Practice_Blue"], ""),
        ("上面だけに割り当てられた",
         top is not None and face_materials[top] == 1
         and face_materials.count(1) == 1
         and face_materials.count(0) == 5, f"{face_materials}"),
    ]


# BL-15-09 Material Previewと保存 -----------------------------------------------

def _bl15_09_solve(ctx):
    cube = _cube(ctx)
    ctx.a.set_shading("MATERIAL")
    space = ctx.a.view_space()
    ctx.note("shading_type", space.shading.type if space else None)
    ctx.note("stats_preview", _render_stats(ctx))
    blue = _material_by_name(ctx, "Practice_Blue")
    ctx.a.set_fake_user(blue, True)
    ctx.note("fake_user_before_save", blue.use_fake_user)
    path = ctx.path("material_preview.blend")
    ctx.a.save_as(path)
    ctx.note("saved", ctx.bpy.data.is_saved)
    ctx.a.open_file(path)
    cube = _cube(ctx)
    blue = _material_by_name(ctx, "Practice_Blue")
    ctx.note("slot_names_after_open", _slot_names(cube))
    ctx.note("fake_user_after_open", blue.use_fake_user)
    ctx.note("face_materials_after_open",
             [poly.material_index for poly in cube.data.polygons])


def _bl15_09_check(ctx):
    face_materials = ctx.evidence.get("face_materials_after_open") or []
    return [
        ("マテリアルプレビューで確認した",
         ctx.evidence.get("shading_type") == "MATERIAL"
         and (ctx.evidence.get("stats_preview") or {}).get("mean", 0) > 0, ""),
        ("偽ユーザーを付けた",
         ctx.evidence.get("fake_user_before_save") is True, ""),
        ("保存して開き直してもマテリアルが残った",
         ctx.evidence.get("saved") is True
         and ctx.evidence.get("slot_names_after_open")
         == ["Material", "Practice_Blue"]
         and ctx.evidence.get("fake_user_after_open") is True
         and face_materials.count(1) == 1, ""),
    ]


# BL-15-SUMMARY -----------------------------------------------------------------

def _bl15_summary_solve(ctx):
    cyl = ctx.a.add_primitive("cylinder")
    body = ctx.a.new_material(cyl, "Body", slot_index=0)
    ctx.a.set_base_color(body, (0.2, 0.7, 0.7, 1.0))
    ctx.a.set_bsdf(body, roughness=0.4, metallic=0.0)
    ctx.a.add_material_slot(cyl)
    metal = ctx.a.new_material(cyl, "Metal", slot_index=1)
    ctx.a.set_base_color(metal, (0.8, 0.6, 0.2, 1.0))
    ctx.a.set_bsdf(metal, roughness=0.3, metallic=1.0)
    ctx.a.add_material_slot(cyl)
    accent = ctx.a.new_material(cyl, "Accent", slot_index=2)
    ctx.a.set_base_color(accent, (1.0, 0.2, 0.2, 1.0))
    ctx.a.set_bsdf(accent, roughness=0.6, metallic=0.0)
    side, top, bottom = _cylinder_face_groups(cyl)
    ctx.a.enter_edit(cyl)
    ctx.a.select_mode("FACE")
    ctx.a.select_faces(cyl, side)
    ctx.a.assign_faces_to_slot(cyl, 0, side)
    ctx.a.select_faces(cyl, top)
    ctx.a.assign_faces_to_slot(cyl, 1, top)
    ctx.a.select_faces(cyl, bottom)
    ctx.a.assign_faces_to_slot(cyl, 2, bottom)
    ctx.a.exit_edit()
    ctx.a.set_shading("MATERIAL")
    ctx.note("slot_names", _slot_names(cyl))
    ctx.note("face_materials", [poly.material_index
                                for poly in cyl.data.polygons])
    ctx.note("side_count", len(side))
    ctx.note("top_count", len(top))
    ctx.note("bottom_count", len(bottom))
    ctx.note("body_values", (_value(body, "Roughness"),
                             _value(body, "Metallic")))
    ctx.note("metal_values", (_value(metal, "Roughness"),
                              _value(metal, "Metallic")))
    ctx.note("accent_color", _color(accent))
    for mat in (body, metal, accent):
        ctx.a.set_fake_user(mat, True)
    ctx.note("fake_users", [mat.use_fake_user for mat in (body, metal, accent)])
    path = ctx.path("material_summary.blend")
    ctx.a.save_as(path)
    ctx.note("saved", ctx.bpy.data.is_saved)


def _bl15_summary_check(ctx):
    face_materials = ctx.evidence.get("face_materials") or []
    return [
        ("3つのマテリアルを作った",
         ctx.evidence.get("slot_names") == ["Body", "Metal", "Accent"], ""),
        ("面グループごとに割り当てた",
         face_materials.count(0) == ctx.evidence.get("side_count")
         and face_materials.count(1) == ctx.evidence.get("top_count")
         and face_materials.count(2) == ctx.evidence.get("bottom_count"),
         f"counts={[face_materials.count(i) for i in range(3)]}"),
        ("質感の違いが設定された",
         ctx.evidence.get("body_values") == (0.4, 0.0)
         and ctx.evidence.get("metal_values") == (0.3, 1.0)
         and ctx.evidence.get("accent_color") == (1.0, 0.2, 0.2, 1.0), ""),
        ("偽ユーザーと保存を終えた",
         ctx.evidence.get("fake_users") == [True, True, True]
         and ctx.evidence.get("saved") is True, ""),
    ]


SOLUTIONS = {
    "BL-15-01": Solution(_bl15_01_solve, check=_bl15_01_check),
    "BL-15-02": Solution(_bl15_02_solve, setup=_setup_material_cube,
                         check=_bl15_02_check),
    "BL-15-03": Solution(_bl15_03_solve, setup=_setup_material_cube,
                         check=_bl15_03_check),
    "BL-15-04": Solution(_bl15_04_solve, setup=_setup_material_cube,
                         check=_bl15_04_check),
    "BL-15-05": Solution(_bl15_05_solve, setup=_setup_material_cube,
                         check=_bl15_05_check),
    "BL-15-06": Solution(_bl15_06_solve, setup=_setup_material_cube,
                         check=_bl15_06_check),
    "BL-15-07": Solution(_bl15_07_solve, setup=_setup_material_cube,
                         check=_bl15_07_check),
    "BL-15-08": Solution(_bl15_08_solve, setup=_setup_material_cube,
                         check=_bl15_08_check),
    "BL-15-09": Solution(_bl15_09_solve, setup=_setup_two_material_cube,
                         check=_bl15_09_check),
    "BL-15-SUMMARY": Solution(_bl15_summary_solve,
                              check=_bl15_summary_check),
}
